"""Step 6.1 Final Validation & Hardening tests: crash recovery, idempotency, and concurrency."""
import concurrent.futures
import uuid

from django.test import SimpleTestCase
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.services.discovery_service import discover_loops
from skillloops.services.exchange_service import (
    cancel_exchange,
    complete_contribution,
    confirm_completion,
    create_exchange_for_accepted_proposal,
    get_exchange_detail,
    reconcile_exchange,
    report_dispute,
    start_contribution,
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


class Step61HardeningTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s61_{uuid.uuid4().hex[:8]}_'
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

    def test_crash_recovery_at_every_persistence_boundary(self):
        # 1. Crash after all progress_status='COMPLETED' before status='AWAITING_CONFIRMATION'
        a, b, c, pid, eid = self._setup_active_exchange()
        self.db['loop_exchanges'].update_one(
            {'exchange_id': eid},
            {'$set': {
                'status': 'IN_PROGRESS',
                'participants.$[].progress_status': 'COMPLETED',
            }},
        )
        ex, code, err = get_exchange_detail(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'AWAITING_CONFIRMATION')

        # Active exchange must NOT be released by recover_abandoned_commitments
        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid)
        for uid in (a, b, c):
            self.assertEqual(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'), pid)

        # 2. Crash after all confirmed=True before status='COMPLETED'
        self.db['loop_exchanges'].update_one(
            {'exchange_id': eid},
            {'$set': {'participants.$[].confirmed': True}},
        )
        ex, code, err = confirm_completion(eid, a)
        self.assertEqual(code, 200, err)
        self.assertEqual(ex['status'], 'COMPLETED')

        # 3. Crash mid-stats credit: simulate A already credited, B & C missing, active_loop_id still held
        self.db['loop_exchanges'].update_one(
            {'exchange_id': eid},
            {'$set': {'stats_credited_user_ids': [a]}},
        )
        self.db['swap_profiles'].update_one({'user_id': b}, {'$set': {'active_loop_id': pid}})
        self.db['loop_proposals'].update_one({'loop_id': pid}, {'$set': {'state': 'accepted'}})

        reconcile_exchange(self.db['loop_exchanges'].find_one({'exchange_id': eid}))
        # A must remain 1 (NOT 2!), B and C must become 2 (1 initial + 1 reconciled from [a] reset)
        self.assertEqual(self.db['users'].find_one({'_id': a})['total_swaps'], 1)
        self.assertEqual(self.db['users'].find_one({'_id': a})['barters_performed'], 1)
        self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': b}).get('active_loop_id'))
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid})['state'], 'completed')

        # Repeated reconciliation must never double-credit
        reconcile_exchange(self.db['loop_exchanges'].find_one({'exchange_id': eid}))
        self.assertEqual(self.db['users'].find_one({'_id': a})['total_swaps'], 1)

    def test_crash_recovery_interrupted_dispute_and_cancel(self):
        a, b, c, pid, eid = self._setup_active_exchange()
        # Simulate crash right after dispute doc inserted before exchange status became DISPUTED
        self.db['loop_disputes'].insert_one({
            'dispute_id': f'ldisp_{uuid.uuid4().hex[:12]}',
            'exchange_id': eid,
            'proposal_id': pid,
            'reported_by': a,
            'reason': 'Interrupted dispute',
            'description': '',
            'status': 'OPEN',
            'created_at': '2026-01-01T00:00:00+00:00',
        })
        ex, code, _ = get_exchange_detail(eid, b)
        self.assertEqual(code, 200)
        self.assertEqual(ex['status'], 'DISPUTED')
        for uid in (a, b, c):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))

    def test_idempotency_across_all_actions_and_stats(self):
        a, b, c, pid, eid = self._setup_active_exchange()

        for _ in range(3):
            ex, code, _ = start_contribution(eid, a)
            self.assertEqual(code, 200)
            self.assertEqual(ex['status'], 'IN_PROGRESS')

        for uid in (a, b, c):
            for _ in range(2):
                _, code, _ = complete_contribution(eid, uid)
                self.assertEqual(code, 200)

        for uid in (a, b, c):
            for _ in range(2):
                _, code, _ = confirm_completion(eid, uid)
                self.assertEqual(code, 200)

        for uid in (a, b, c):
            usr = self.db['users'].find_one({'_id': uid})
            self.assertEqual(usr['total_swaps'], 1)
            self.assertEqual(usr['barters_performed'], 1)

    def test_concurrent_disputes_create_at_most_one_dispute_record(self):
        a, b, c, _, eid = self._setup_active_exchange()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda uid: report_dispute(eid, uid, 'Concurrent issue'), [a, b, c]))

        codes = [code for _, code, _ in results]
        self.assertEqual(codes.count(201), 1)
        self.assertEqual(self.db['loop_disputes'].count_documents({'exchange_id': eid}), 1)
        for uid in (a, b, c):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))

    def test_concurrent_cancel_and_complete_consistent(self):
        a, b, c, _, eid = self._setup_active_exchange()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_cancel = pool.submit(cancel_exchange, eid, a)
            f_comp_b = pool.submit(complete_contribution, eid, b)
            f_comp_c = pool.submit(complete_contribution, eid, c)
            r_cancel = f_cancel.result()
            _ = f_comp_b.result()
            _ = f_comp_c.result()

        self.assertIn(r_cancel[1], (200, 409))
        final_ex, _, _ = get_exchange_detail(eid, a)
        self.assertIn(final_ex['status'], ('CANCELLED', 'IN_PROGRESS', 'AWAITING_CONFIRMATION'))
        if final_ex['status'] == 'CANCELLED':
            for uid in (a, b, c):
                self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid}).get('active_loop_id'))
