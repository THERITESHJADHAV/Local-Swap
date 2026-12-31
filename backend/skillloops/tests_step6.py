"""Automated tests for Step 6: Skill Loop Exchange Lifecycle Management."""
import concurrent.futures
import uuid

from django.test import SimpleTestCase
from rest_framework.test import APIClient
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.repositories import exchange_repository
from skillloops.services.discovery_service import discover_loops
from skillloops.services.exchange_service import (
    cancel_exchange,
    complete_contribution,
    confirm_completion,
    create_exchange_for_accepted_proposal,
    get_exchange_detail,
    list_user_exchanges,
    report_dispute,
    start_contribution,
)
from skillloops.services.proposal_service import (
    accept_proposal,
    recover_abandoned_commitments,
)
from users.auth import create_token


def _vec(seed):
    v = [0.0] * EMBEDDING_DIMENSIONS
    v[seed % EMBEDDING_DIMENSIONS] = 1.0
    v[(seed + 1) % EMBEDDING_DIMENSIONS] = 0.4
    return v


def _skill(name, seed, prefix):
    return {
        'label': name,
        'normalized_tag': f'{prefix}{name.lower()}',
        'canonical_tag': f'{prefix}{name.lower()}',
        'level': 'Intermediate',
        'embedding': _vec(seed),
        'embedding_model': EMBEDDING_MODEL_NAME,
        'embedding_updated_at': '2026-01-01T00:00:00+00:00',
    }


class Step6ExchangeLifecycleTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s6_{uuid.uuid4().hex[:8]}_'
        self.user_ids = []
        self.exchange_ids = []
        self.client = APIClient()

    def tearDown(self):
        if self.user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['users'].delete_many({'_id': {'$in': self.user_ids}})
            self.db['auth_tokens'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['loop_proposals'].delete_many({'participant_ids': {'$in': self.user_ids}})
            self.db['loop_exchanges'].delete_many({'participant_ids': {'$in': self.user_ids}})
            self.db['loop_disputes'].delete_many({'reported_by': {'$in': self.user_ids}})
            self.db['notifications'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['swap_events'].delete_many({'user_id': {'$in': self.user_ids}})

    def _mk(self, name, teach, learn):
        uid = f'{self.prefix}{name}'
        self.user_ids.append(uid)
        self.db['users'].insert_one({
            '_id': uid,
            'name': f'User {name}',
            'email': f'{uid}@example.com',
            'avatar_url': '',
            'total_swaps': 0,
            'barters_performed': 0,
        })
        self.db['swap_profiles'].insert_one({
            'user_id': uid,
            'status': 'active',
            'initialized': True,
            'active_loop_id': None,
            'teach_skills': [_skill(s, seed, self.prefix) for s, seed in teach],
            'learn_skills': [_skill(s, seed, self.prefix) for s, seed in learn],
            'reliability_score': 0.85,
            'availability_slots': [{'day': 'Monday', 'start_time': '10:00', 'end_time': '12:00'}],
            'exchange_mode': 'hybrid',
        })
        return uid

    def _create_accepted_three_person_loop(self):
        a = self._mk('A', [('Python', 10)], [('Java', 30)])
        b = self._mk('B', [('Guitar', 20)], [('Python', 10)])
        c = self._mk('C', [('Java', 30)], [('Guitar', 20)])
        outsider = self._mk('Outsider', [('Cooking', 40)], [('Yoga', 50)])

        res = discover_loops(a, cycle_lengths=[3])
        self.assertGreaterEqual(len(res['candidates']), 1)
        pid = res['candidates'][0]['proposal_id']

        for uid in (a, b, c):
            prop, code, err = accept_proposal(pid, uid)
            self.assertEqual(code, 200, err)

        exchanges = list_user_exchanges(a, scope='active')
        self.assertEqual(len(exchanges), 1)
        return a, b, c, outsider, pid, exchanges[0]['exchange_id']

    def test_exchange_auto_created_on_final_acceptance_and_idempotent(self):
        a, b, c, _, pid, eid = self._create_accepted_three_person_loop()
        ex, code, err = get_exchange_detail(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'ACTIVE')
        self.assertEqual(ex['proposal_id'], pid)
        self.assertEqual(len(ex['participants']), 3)
        self.assertTrue(all(p['progress_status'] == 'NOT_STARTED' for p in ex['participants']))
        self.assertTrue(all(p['confirmed'] is False for p in ex['participants']))

        # Duplicate activation guard: calling create_exchange_for_accepted_proposal again returns same exchange
        prop_doc = self.db['loop_proposals'].find_one({'loop_id': pid})
        ex2 = create_exchange_for_accepted_proposal(prop_doc)
        self.assertEqual(ex2['exchange_id'], eid)
        self.assertEqual(self.db['loop_exchanges'].count_documents({'proposal_id': pid}), 1)

        # Activation notifications deduplicated (1 per participant)
        for uid in (a, b, c):
            self.assertEqual(
                self.db['notifications'].count_documents({
                    'user_id': uid,
                    'dedup_key': f'lex_activated:{eid}:{uid}',
                }),
                1,
            )

    def test_authorization_and_not_found(self):
        a, b, c, outsider, _, eid = self._create_accepted_three_person_loop()

        # Unauthenticated HTTP
        res = self.client.get(f'/api/skillloops/exchanges/{eid}/')
        self.assertEqual(res.status_code, 401)

        # Non-participant
        _, code, _ = get_exchange_detail(eid, outsider)
        self.assertEqual(code, 403)
        _, code, _ = start_contribution(eid, outsider)
        self.assertEqual(code, 403)
        _, code, _ = complete_contribution(eid, outsider)
        self.assertEqual(code, 403)
        _, code, _ = confirm_completion(eid, outsider)
        self.assertEqual(code, 403)
        _, code, _ = report_dispute(eid, outsider, 'Not a member')
        self.assertEqual(code, 403)
        _, code, _ = cancel_exchange(eid, outsider)
        self.assertEqual(code, 403)

        # Unknown exchange
        _, code, _ = get_exchange_detail('ex_nonexistent', a)
        self.assertEqual(code, 404)

    def test_full_progress_confirmation_completion_and_profile_release(self):
        a, b, c, _, pid, eid = self._create_accepted_three_person_loop()

        # Confirming before AWAITING_CONFIRMATION must fail
        _, code, _ = confirm_completion(eid, a)
        self.assertEqual(code, 409)

        # Participant A starts -> status moves to IN_PROGRESS
        ex, code, err = start_contribution(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'IN_PROGRESS')
        self.assertEqual(ex['my_progress_status'], 'STARTED')

        # Idempotent repeat start returns 200 without duplicating state
        ex_repeat, code, err = start_contribution(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex_repeat['my_progress_status'], 'STARTED')

        # All 3 complete their contributions -> AWAITING_CONFIRMATION
        for uid in (a, b, c):
            ex, code, err = complete_contribution(eid, uid)
            self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'AWAITING_CONFIRMATION')

        # Idempotent repeat complete returns 200
        _, code, err = complete_contribution(eid, a)
        self.assertEqual(code, 200, err)

        # Confirmations 1 and 2 keep status AWAITING_CONFIRMATION
        ex, code, err = confirm_completion(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'AWAITING_CONFIRMATION')
        self.assertTrue(ex['my_confirmed'])

        # Idempotent repeat confirmation by A returns 200 without completing early
        ex_rep_conf, code, err = confirm_completion(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex_rep_conf['status'], 'AWAITING_CONFIRMATION')

        ex, code, err = confirm_completion(eid, b)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'AWAITING_CONFIRMATION')

        # Final confirmation by C -> COMPLETED, active_loop_id released, stats incremented
        ex, code, err = confirm_completion(eid, c)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'COMPLETED')
        self.assertIsNotNone(ex.get('completed_at'))

        for uid in (a, b, c):
            prof = self.db['swap_profiles'].find_one({'user_id': uid})
            self.assertIsNone(prof.get('active_loop_id'))
            usr = self.db['users'].find_one({'_id': uid})
            self.assertEqual(usr.get('total_swaps'), 1)

        prop = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(prop.get('state'), 'completed')

        # History endpoint shows completed exchange, active shows empty
        self.assertEqual(len(list_user_exchanges(a, scope='active')), 0)
        hist = list_user_exchanges(a, scope='history')
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]['status'], 'COMPLETED')

        # Stats API reflects completion
        token_a = create_token(a)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_a}')
        stats_res = self.client.get('/api/skillloops/stats/')
        self.assertEqual(stats_res.status_code, 200)
        self.assertEqual(stats_res.data['loops_completed'], 1)
        self.assertEqual(stats_res.data['people_helped'], 2)

    def test_dispute_creation_and_blocks_further_transitions(self):
        a, b, c, _, pid, eid = self._create_accepted_three_person_loop()

        # Empty reason rejected
        _, code, _ = report_dispute(eid, a, '   ')
        self.assertEqual(code, 400)

        ex, code, err = report_dispute(eid, b, 'Participant unresponsive', 'No reply for 3 days')
        self.assertEqual(code, 201, err)
        self.assertEqual(ex['status'], 'DISPUTED')
        self.assertEqual(len(ex.get('disputes', [])), 1)
        self.assertEqual(ex['disputes'][0]['reason'], 'Participant unresponsive')
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 1)

        # Profiles released
        for uid in (a, b, c):
            prof = self.db['swap_profiles'].find_one({'user_id': uid})
            self.assertIsNone(prof.get('active_loop_id'))

        # Further lifecycle actions blocked
        _, code, _ = start_contribution(eid, a)
        self.assertEqual(code, 409)
        _, code, _ = cancel_exchange(eid, a)
        self.assertEqual(code, 409)
        _, code, _ = report_dispute(eid, c, 'Duplicate dispute')
        self.assertEqual(code, 409)

    def test_cancel_exchange(self):
        a, b, c, _, _, eid = self._create_accepted_three_person_loop()
        ex, code, err = cancel_exchange(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'CANCELLED')
        for uid in (a, b, c):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))
        # Idempotent repeat cancel returns 200
        ex_rep, code, err = cancel_exchange(eid, b)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex_rep['status'], 'CANCELLED')

    def test_concurrent_confirmations_and_duplicate_requests(self):
        a, b, c, _, _, eid = self._create_accepted_three_person_loop()
        for uid in (a, b, c):
            _, code, err = complete_contribution(eid, uid)
            self.assertEqual(code, 200, err)

        # 3 participants confirm simultaneously
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda uid: confirm_completion(eid, uid), [a, b, c]))

        self.assertTrue(all(code == 200 for _, code, _ in results))
        final_ex, code, _ = get_exchange_detail(eid, a)
        self.assertEqual(code, 200)
        self.assertEqual(final_ex['status'], 'COMPLETED')

        # Completion notifications deduplicated (1 per user)
        for uid in (a, b, c):
            self.assertEqual(
                self.db['notifications'].count_documents({
                    'user_id': uid,
                    'dedup_key': f'lex_completed:{eid}:{uid}',
                }),
                1,
            )

    def test_crash_recovery_creates_missing_exchange_without_releasing_active_loop(self):
        a, b, c, _, pid, eid = self._create_accepted_three_person_loop()

        # Simulate crash right after proposal became accepted and before exchange was created
        self.db['loop_exchanges'].delete_one({'exchange_id': eid})
        self.assertEqual(self.db['loop_exchanges'].count_documents({'proposal_id': pid}), 0)

        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid)

        # Exchange must be recreated and participants must remain committed
        self.assertEqual(self.db['loop_exchanges'].count_documents({'proposal_id': pid}), 1)
        for uid in (a, b, c):
            self.assertEqual(
                self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'),
                pid,
            )

    def test_http_api_lifecycle_end_to_end(self):
        a, b, c, _, _, eid = self._create_accepted_three_person_loop()
        token_a = create_token(a)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_a}')

        list_res = self.client.get('/api/skillloops/exchanges/?scope=active')
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.data), 1)
        self.assertEqual(list_res.data[0]['exchange_id'], eid)

        bad_scope = self.client.get('/api/skillloops/exchanges/?scope=invalid')
        self.assertEqual(bad_scope.status_code, 400)

        start_res = self.client.post(f'/api/skillloops/exchanges/{eid}/start/')
        self.assertEqual(start_res.status_code, 200)
        self.assertEqual(start_res.data['status'], 'IN_PROGRESS')

        comp_res = self.client.post(f'/api/skillloops/exchanges/{eid}/complete/')
        self.assertEqual(comp_res.status_code, 200)
        self.assertEqual(comp_res.data['my_progress_status'], 'COMPLETED')
