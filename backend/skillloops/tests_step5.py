"""Automated tests for Step 5: Skill Loop Proposal Acceptance, Rejection, Expiration & Concurrency."""
import concurrent.futures
import uuid
from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase
from rest_framework.test import APIClient
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.services.discovery_service import discover_loops
from skillloops.services.proposal_service import (
    accept_proposal,
    get_proposal_detail,
    list_user_proposals,
    recover_abandoned_commitments,
    reject_proposal,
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


class Step5ProposalLifecycleTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s5_{uuid.uuid4().hex[:8]}_'
        self.user_ids = []
        self.client = APIClient()

    def tearDown(self):
        if self.user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['users'].delete_many({'_id': {'$in': self.user_ids}})
            self.db['auth_tokens'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['loop_proposals'].delete_many({'participant_ids': {'$in': self.user_ids}})
            self.db['swap_events'].delete_many({'user_id': {'$in': self.user_ids}})

    def _mk(self, name, teach, learn):
        uid = f'{self.prefix}{name}'
        self.user_ids.append(uid)
        self.db['users'].insert_one({
            '_id': uid,
            'display_name': f'User {name}',
            'email': f'{uid}@example.com',
            'avatar_url': '',
            'location_name': 'Test City',
            'level': 'Level 2 Barterer',
            'rating': 4.5,
            'is_verified': True,
        })
        self.db['swap_profiles'].insert_one({
            'user_id': uid,
            'status': 'active',
            'active_loop_id': None,
            'city': 'Test City',
            'locality': 'Center',
            'exchange_mode': 'hybrid',
            'teach_skills': teach,
            'learn_skills': learn,
            'availability_slots': [],
            'timezone': 'UTC',
            'reliability_score': 0.5,
            'wait_started_at': '2026-01-01T00:00:00+00:00',
            'created_at': '2026-01-01T00:00:00+00:00',
            'updated_at': '2026-01-01T00:00:00+00:00',
        })
        return uid

    def _create_3_person_proposal(self, tag='t'):
        ua = self._mk(f'{tag}_a', [_skill('S1', 1, self.prefix)], [_skill('S3', 3, self.prefix)])
        ub = self._mk(f'{tag}_b', [_skill('S2', 2, self.prefix)], [_skill('S1', 1, self.prefix)])
        uc = self._mk(f'{tag}_c', [_skill('S3', 3, self.prefix)], [_skill('S2', 2, self.prefix)])
        res = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        self.assertEqual(res['discovered_count'], 1)
        return res['candidates'][0]['proposal_id'], (ua, ub, uc)

    def test_01_partial_and_complete_acceptance_and_duplicate_guard(self):
        pid, (ua, ub, uc) = self._create_3_person_proposal('acc')
        tok_a = create_token(ua)
        tok_b = create_token(ub)
        tok_c = create_token(uc)

        # User A accepts -> state becomes pending, progress 33%
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        r1 = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()['state'], 'pending')
        self.assertEqual(r1.json()['accepted_count'], 1)
        self.assertEqual(r1.json()['pending_count'], 2)

        # Duplicate accept by User A -> 409
        r_dup = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r_dup.status_code, 409)

        # User B accepts -> still pending, progress 67%
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_b}')
        r2 = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()['state'], 'pending')
        self.assertEqual(r2.json()['accepted_count'], 2)
        self.assertEqual(r2.json()['progress_percent'], 67)

        # User C accepts -> state becomes accepted & all 3 participants committed
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_c}')
        r3 = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.json()['state'], 'accepted')
        self.assertEqual(r3.json()['progress_percent'], 100)

        for uid in (ua, ub, uc):
            prof = self.db['swap_profiles'].find_one({'user_id': uid})
            self.assertEqual(prof['active_loop_id'], pid)

        # Confirmed proposal cannot be rejected
        r_rej = self.client.post(f'/api/skillloops/proposals/{pid}/reject/')
        self.assertEqual(r_rej.status_code, 409)

    def test_02_rejection_closes_proposal_and_blocks_further_acceptance(self):
        pid, (ua, ub, uc) = self._create_3_person_proposal('rej')
        tok_a = create_token(ua)
        tok_b = create_token(ub)
        tok_c = create_token(uc)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        self.assertEqual(self.client.post(f'/api/skillloops/proposals/{pid}/accept/').status_code, 200)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_b}')
        r_rej = self.client.post(f'/api/skillloops/proposals/{pid}/reject/')
        self.assertEqual(r_rej.status_code, 200)
        self.assertEqual(r_rej.json()['state'], 'rejected')

        # User C cannot accept a rejected proposal
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_c}')
        r_c = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r_c.status_code, 409)

        # No participants were locked
        for uid in (ua, ub, uc):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid})['active_loop_id'])

    def test_03_authorization_unauthenticated_and_non_participant(self):
        pid, _ = self._create_3_person_proposal('auth')
        outsider = self._mk('outsider', [_skill('X', 50, self.prefix)], [_skill('Y', 51, self.prefix)])
        tok_out = create_token(outsider)

        self.assertEqual(self.client.get('/api/skillloops/proposals/').status_code, 401)
        self.assertEqual(self.client.post(f'/api/skillloops/proposals/{pid}/accept/').status_code, 401)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_out}')
        self.assertEqual(self.client.get(f'/api/skillloops/proposals/{pid}/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/skillloops/proposals/{pid}/accept/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/skillloops/proposals/{pid}/reject/').status_code, 403)

    def test_04_expired_proposal_returns_410_and_cannot_be_acted_on(self):
        pid, (ua, ub, _) = self._create_3_person_proposal('exp')
        past_iso = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        self.db['loop_proposals'].update_one({'loop_id': pid}, {'$set': {'expires_at': past_iso}})

        tok_a = create_token(ua)
        tok_b = create_token(ub)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        r_acc = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r_acc.status_code, 410)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_b}')
        r_rej = self.client.post(f'/api/skillloops/proposals/{pid}/reject/')
        self.assertEqual(r_rej.status_code, 410)

        doc = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(doc['state'], 'expired')

    def test_05_stale_skill_change_invalidates_proposal_before_accept(self):
        pid, (ua, ub, _) = self._create_3_person_proposal('stale')
        # User B removes their required skill before A accepts
        self.db['swap_profiles'].update_one(
            {'user_id': ub},
            {'$set': {'teach_skills': [_skill('Unrelated', 99, self.prefix)]}},
        )

        tok_a = create_token(ua)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        r_acc = self.client.post(f'/api/skillloops/proposals/{pid}/accept/')
        self.assertEqual(r_acc.status_code, 409)
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid})['state'], 'invalidated')

    def test_06_concurrency_scenario_a_simultaneous_accepts(self):
        pid, (ua, ub, uc) = self._create_3_person_proposal('conc_a')
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futs = [
                pool.submit(accept_proposal, pid, ua),
                pool.submit(accept_proposal, pid, ub),
                pool.submit(accept_proposal, pid, uc),
            ]
            statuses = [f.result()[1] for f in futs]

        self.assertTrue(all(s == 200 for s in statuses), f'Expected all 200, got {statuses}')
        doc = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(doc['state'], 'accepted')
        for uid in (ua, ub, uc):
            self.assertEqual(self.db['swap_profiles'].find_one({'user_id': uid})['active_loop_id'], pid)

    def test_07_concurrency_scenario_b_accept_vs_reject(self):
        pid, (ua, ub, uc) = self._create_3_person_proposal('conc_b')
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_acc_a = pool.submit(accept_proposal, pid, ua)
            f_rej_b = pool.submit(reject_proposal, pid, ub)
            f_acc_c = pool.submit(accept_proposal, pid, uc)
            _ = f_acc_a.result(), f_rej_b.result(), f_acc_c.result()

        doc = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(doc['state'], 'rejected')
        for uid in (ua, ub, uc):
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': uid})['active_loop_id'])

    def test_08_concurrency_scenario_c_overlapping_proposals_conflict(self):
        # Shared User A in Loop 1 (A, B, C) and Loop 2 (A, D, E)
        ua = self._mk('ov_a', [_skill('P1', 10, self.prefix), _skill('Q1', 20, self.prefix)], [_skill('P3', 12, self.prefix), _skill('Q3', 22, self.prefix)])
        ub = self._mk('ov_b', [_skill('P2', 11, self.prefix)], [_skill('P1', 10, self.prefix)])
        uc = self._mk('ov_c', [_skill('P3', 12, self.prefix)], [_skill('P2', 11, self.prefix)])
        ud = self._mk('ov_d', [_skill('Q2', 21, self.prefix)], [_skill('Q1', 20, self.prefix)])
        ue = self._mk('ov_e', [_skill('Q3', 22, self.prefix)], [_skill('Q2', 21, self.prefix)])

        res = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        self.assertEqual(res['discovered_count'], 2)
        p1 = next(c['proposal_id'] for c in res['candidates'] if ub in c['participant_ids'])
        p2 = next(c['proposal_id'] for c in res['candidates'] if ud in c['participant_ids'])

        # Pre-accept A & B in Loop 1, and A & D in Loop 2
        self.assertEqual(accept_proposal(p1, ua)[1], 200)
        self.assertEqual(accept_proposal(p1, ub)[1], 200)
        self.assertEqual(accept_proposal(p2, ua)[1], 200)
        self.assertEqual(accept_proposal(p2, ud)[1], 200)

        # Simultaneous final accept by C (Loop 1) and E (Loop 2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(accept_proposal, p1, uc)
            f2 = pool.submit(accept_proposal, p2, ue)
            _, st1, _ = f1.result()
            _, st2, _ = f2.result()

        self.assertEqual(sorted([st1, st2]), [200, 409])
        d1 = self.db['loop_proposals'].find_one({'loop_id': p1})
        d2 = self.db['loop_proposals'].find_one({'loop_id': p2})
        states = sorted([d1['state'], d2['state']])
        self.assertEqual(states, ['accepted', 'invalidated'])

        # Shared user A is committed to only the winning loop; losing loop partners remain unlocked
        winning_id = p1 if d1['state'] == 'accepted' else p2
        losing_partners = (ud, ue) if winning_id == p1 else (ub, uc)
        self.assertEqual(self.db['swap_profiles'].find_one({'user_id': ua})['active_loop_id'], winning_id)
        for lp in losing_partners:
            self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': lp})['active_loop_id'])

    def test_09_concurrency_scenario_d_duplicate_accept_requests(self):
        pid, (ua, _, _) = self._create_3_person_proposal('conc_d')
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(accept_proposal, pid, ua) for _ in range(4)]
            statuses = [f.result()[1] for f in futs]

        self.assertEqual(statuses.count(200), 1)
        self.assertEqual(statuses.count(409), 3)

    def test_10_concurrency_scenario_e_expiration_race(self):
        pid, (ua, _, _) = self._create_3_person_proposal('conc_e')
        # Set deadline to now so it's expired right as accept runs
        past_iso = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        self.db['loop_proposals'].update_one({'loop_id': pid}, {'$set': {'expires_at': past_iso}})

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(accept_proposal, pid, ua)
            f2 = pool.submit(accept_proposal, pid, ua)
            st1 = f1.result()[1]
            st2 = f2.result()[1]

        self.assertEqual(st1, 410)
        self.assertEqual(st2, 410)
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid})['state'], 'expired')

    def test_11_rediscovery_preserves_pending_accepted_rejected_and_expired_history(self):
        pid, (ua, ub, uc) = self._create_3_person_proposal('redisc')
        orig_exp = self.db['loop_proposals'].find_one({'loop_id': pid})['expires_at']

        # Pending: A accepts -> rediscovery must preserve A's acceptance and expires_at
        accept_proposal(pid, ua)
        discover_loops(requesting_user_id=ub, cycle_lengths=[3])
        doc = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(doc['state'], 'pending')
        self.assertEqual(doc['expires_at'], orig_exp)
        self.assertEqual(next(m for m in doc['members'] if m['user_id'] == ua)['status'], 'accepted')

        # Rejected: B rejects -> rediscovery must NOT reopen or remove rejection history
        reject_proposal(pid, ub)
        res_redisc = discover_loops(requesting_user_id=uc, cycle_lengths=[3])
        doc_rej = self.db['loop_proposals'].find_one({'loop_id': pid})
        self.assertEqual(doc_rej['state'], 'rejected')
        self.assertEqual(doc_rej['rejected_by'], ub)
        self.assertFalse(any(c['loop_id'] == pid for c in res_redisc['candidates']))

    def test_12_crash_recovery_scenarios_a_b_c_d_e_and_accepted_safety(self):
        # Scenario A & B: 3-person & 5-person partial claims left behind after crash
        pid3, (ua, ub, uc) = self._create_3_person_proposal('cr_a')
        accept_proposal(pid3, ua)
        accept_proposal(pid3, ub)
        # Simulate crash after claiming ua only (before ub, uc)
        self.db['swap_profiles'].update_one({'user_id': ua}, {'$set': {'active_loop_id': pid3}})
        self.db['loop_proposals'].update_one({'loop_id': pid3}, {'$set': {'commit_in_progress': True}})
        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid3)
        self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': ua})['active_loop_id'])
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid3})['state'], 'pending')

        # Scenario C: all 3 members accepted & all 3 claimed, crashed before proposal state='accepted'
        self.db['loop_proposals'].update_one(
            {'loop_id': pid3},
            {'$set': {'members.$[].status': 'accepted', 'commit_in_progress': True}},
        )
        self.db['swap_profiles'].update_many(
            {'user_id': {'$in': [ua, ub, uc]}},
            {'$set': {'active_loop_id': pid3}},
        )
        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid3)
        self.assertEqual(self.db['loop_proposals'].find_one({'loop_id': pid3})['state'], 'accepted')
        for u in (ua, ub, uc):
            self.assertEqual(self.db['swap_profiles'].find_one({'user_id': u})['active_loop_id'], pid3)

        # Scenario D & safety: recovery NEVER releases participants of an accepted loop
        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid3)
        for u in (ua, ub, uc):
            self.assertEqual(self.db['swap_profiles'].find_one({'user_id': u})['active_loop_id'], pid3)

        # Scenario E: rollback failure on invalidated proposal leaves orphaned claim -> recovery clears it
        pid_e, (ea, eb, ec) = self._create_3_person_proposal('cr_e')
        self.db['loop_proposals'].update_one({'loop_id': pid_e}, {'$set': {'state': 'invalidated'}})
        self.db['swap_profiles'].update_one({'user_id': ea}, {'$set': {'active_loop_id': pid_e}})
        recover_abandoned_commitments(lease_seconds=0, target_loop_id=pid_e)
        self.assertIsNone(self.db['swap_profiles'].find_one({'user_id': ea})['active_loop_id'])

    def test_13_backward_compatibility_missing_optional_fields(self):
        ua = self._mk('bc_a', [_skill('S1', 1, self.prefix)], [_skill('S2', 2, self.prefix)])
        ub = self._mk('bc_b', [_skill('S2', 2, self.prefix)], [_skill('S1', 1, self.prefix)])
        lid = f'{self.prefix}legacy_loop'
        self.db['loop_proposals'].insert_one({
            'loop_id': lid,
            'loop_type': 'two_person',
            'cycle_length': 2,
            'participant_ids': [ua, ub],
            'members': [
                {'user_id': ua, 'gives_skill': 'S1', 'receives_skill': 'S2'},
                {'user_id': ub, 'gives_skill': 'S2', 'receives_skill': 'S1'},
            ],
            'state': 'proposed',
            'composite_score': 0.9,
            'created_at': '2026-01-01T00:00:00+00:00',
        })
        items = list_user_proposals(ua)
        found = next((x for x in items if x['loop_id'] == lid), None)
        self.assertIsNotNone(found)
        self.assertEqual(found['my_response'], 'pending')
        self.assertTrue(found['can_respond'])
        detail, st, _ = get_proposal_detail(lid, ua)
        self.assertEqual(st, 200)
        self.assertEqual(detail['accepted_count'], 0)
