"""Step 6.2 Targeted Final Validation: failure-injected boundary-interruption & concurrency tests."""
import concurrent.futures
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from django.test import SimpleTestCase
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.repositories import exchange_repository
from skillloops.services.discovery_service import discover_loops
from skillloops.services.exchange_service import (
    cancel_exchange,
    complete_contribution,
    confirm_completion,
    get_exchange_detail,
    reconcile_exchange,
    report_dispute,
)
from skillloops.services.proposal_service import (
    accept_proposal,
    recover_abandoned_commitments,
)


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


class Step62TargetedValidationTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s62_{uuid.uuid4().hex[:8]}_'
        self.user_ids = []

    def tearDown(self):
        if self.user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['users'].delete_many({'_id': {'$in': self.user_ids}})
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

    def _setup_active_exchange(self):
        a = self._mk('A', [('Python', 10)], [('Java', 30)])
        b = self._mk('B', [('Guitar', 20)], [('Python', 10)])
        c = self._mk('C', [('Java', 30)], [('Guitar', 20)])
        res = discover_loops(a, cycle_lengths=[3])
        pid = res['candidates'][0]['proposal_id']
        last_ex_id = None
        for uid in (a, b, c):
            prop, code, err = accept_proposal(pid, uid)
            self.assertEqual(code, 200, err)
            if prop.get('exchange_id'):
                last_ex_id = prop['exchange_id']
        return a, b, c, pid, last_ex_id

    def test_exactly_once_stats_when_crash_splits_users_and_exchange_updates(self):
        a, b, c, pid, eid = self._setup_active_exchange()
        for uid in (a, b, c):
            _, code, _ = complete_contribution(eid, uid)
            self.assertEqual(code, 200)
        for uid in (a, b):
            _, code, _ = confirm_completion(eid, uid)
            self.assertEqual(code, 200)

        # Simulate crash right after users.update for `a` but before stats_credited_user_ids or `b`/`c`
        with patch('skillloops.services.exchange_service._notify_once', side_effect=RuntimeError('crash mid-finalize')):
            with self.assertRaises(RuntimeError):
                confirm_completion(eid, c)

        # Even if stats_credited_user_ids was out of sync (or pre-marked without users update),
        # reconcile_exchange uses users.credited_exchange_ids atomically
        self.db['loop_exchanges'].update_one(
            {'exchange_id': eid},
            {'$set': {'stats_credited_user_ids': [a, b, c]}},
        )
        reconcile_exchange(self.db['loop_exchanges'].find_one({'exchange_id': eid}))
        reconcile_exchange(self.db['loop_exchanges'].find_one({'exchange_id': eid}))

        for uid in (a, b, c):
            usr = self.db['users'].find_one({'_id': uid})
            self.assertEqual(usr['total_swaps'], 1)
            self.assertEqual(usr['barters_performed'], 1)
            self.assertEqual(usr.get('credited_exchange_ids'), [eid])
            self.assertEqual(
                self.db['notifications'].count_documents({
                    'user_id': uid,
                    'dedup_key': f'lex_completed:{eid}:{uid}',
                }),
                1,
            )

    def test_interrupted_dispute_creation_boundary(self):
        a, b, c, pid, eid = self._setup_active_exchange()

        # Simulate crash immediately after loop_exchanges transitions to DISPUTED,
        # before loop_disputes insert runs
        with patch(
            'skillloops.services.exchange_service._ensure_dispute_record_and_effects',
            side_effect=RuntimeError('crash before dispute insert'),
        ):
            with self.assertRaises(RuntimeError):
                report_dispute(eid, b, 'No response from partner', 'Left waiting')

        ex_raw = self.db['loop_exchanges'].find_one({'exchange_id': eid})
        self.assertEqual(ex_raw['status'], 'DISPUTED')
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 0)

        # Recovery runs via get_exchange_detail / reconcile_exchange
        ex, code, err = get_exchange_detail(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'DISPUTED')
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 1)
        disp = self.db['loop_disputes'].find_one({'exchange_id': eid})
        self.assertEqual(disp['reported_by'], b)
        self.assertEqual(disp['reason'], 'No response from partner')
        self.assertEqual(disp['description'], 'Left waiting')

        # Commitments released & notifications sent once
        for uid in (a, b, c):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))
            self.assertEqual(
                self.db['notifications'].count_documents({
                    'user_id': uid,
                    'type': 'skillloop_disputed',
                }),
                1,
            )

        # Re-reconciling must not duplicate dispute or notifications
        reconcile_exchange(self.db['loop_exchanges'].find_one({'exchange_id': eid}))
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 1)

    def test_interrupted_cancellation_boundary(self):
        a, b, c, pid, eid = self._setup_active_exchange()

        with patch(
            'skillloops.services.exchange_service._release_participants',
            side_effect=RuntimeError('crash after CANCELLED'),
        ):
            with self.assertRaises(RuntimeError):
                cancel_exchange(eid, a)

        self.assertEqual(self.db['loop_exchanges'].find_one({'exchange_id': eid})['status'], 'CANCELLED')
        # Simulate proposal & notifications not yet updated
        self.db['loop_proposals'].update_one({'loop_id': pid}, {'$set': {'state': 'accepted'}})

        ex, code, _ = get_exchange_detail(eid, b)
        self.assertEqual(code, 200)
        self.assertEqual(ex['status'], 'CANCELLED')
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid})['state'], 'cancelled')
        for uid in (a, b, c):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))
            self.assertEqual(
                self.db['notifications'].count_documents({
                    'user_id': uid,
                    'dedup_key': f'lex_cancelled:{eid}:{uid}',
                }),
                1,
            )

    def test_recovery_never_interferes_with_active_lease_or_concurrent_ops(self):
        a, b, c, pid, eid = self._setup_active_exchange()

        # Simulate active in-flight commit lease on a proposal
        self.db['loop_proposals'].update_one(
            {'loop_id': pid},
            {'$set': {'commit_in_progress': True, 'commit_started_at': datetime.now(timezone.utc).isoformat()}},
        )
        recover_abandoned_commitments(lease_seconds=30, target_loop_id=pid)
        for uid in (a, b, c):
            self.assertEqual(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'), pid)

        # Concurrent recovery + dispute/cancel
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_rec = pool.submit(recover_abandoned_commitments, 0, pid)
            f_disp = pool.submit(report_dispute, eid, a, 'Concurrent check')
            f_rec.result()
            r_disp = f_disp.result()

        self.assertIn(r_disp[1], (200, 201))
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 1)
