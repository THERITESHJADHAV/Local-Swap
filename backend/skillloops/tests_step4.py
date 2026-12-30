"""Automated tests for Step 4: Multi-Person (3-5) Skill Loop Discovery."""
import concurrent.futures
import uuid
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.services.cycle_service import (
    canonicalize_cycle,
    find_cycles_in_scc,
    make_multi_person_loop_id,
)
from skillloops.services.discovery_service import (
    discover_loops,
    make_two_person_loop_id,
)
from skillloops.services.embedding_service import EmbeddingError
from skillloops.services.scc_service import (
    filter_multi_person_sccs,
    find_strongly_connected_components,
)
from skillloops.services.scoring_service import compute_multi_person_score
from users.auth import create_token


def _vec(seed):
    v = [0.0] * EMBEDDING_DIMENSIONS
    v[seed % EMBEDDING_DIMENSIONS] = 1.0
    v[(seed + 1) % EMBEDDING_DIMENSIONS] = 0.4
    return v


def _skill(label, norm, canon=None, level='Intermediate', seed=1, custom_vec=None):
    return {
        'label': label,
        'normalized_tag': norm,
        'canonical_tag': canon or norm,
        'level': level,
        'embedding': custom_vec if custom_vec is not None else _vec(seed),
        'embedding_model': EMBEDDING_MODEL_NAME,
        'embedding_updated_at': '2026-01-01T00:00:00+00:00',
    }


class TarjanAndCycleUnitTests(SimpleTestCase):
    def test_01_tarjan_empty_single_disconnected_dag(self):
        self.assertEqual(find_strongly_connected_components({}), [])
        self.assertEqual(find_strongly_connected_components({'A': {}}), [['A']])
        sccs_disc = find_strongly_connected_components({'A': {}, 'B': {}, 'C': {}})
        self.assertEqual(len(sccs_disc), 3)
        self.assertEqual(filter_multi_person_sccs(sccs_disc), [])

        dag = {'A': {'B': {}}, 'B': {'C': {}}, 'C': {}}
        sccs_dag = find_strongly_connected_components(dag)
        self.assertEqual(len(sccs_dag), 3)
        self.assertEqual(filter_multi_person_sccs(sccs_dag), [])

    def test_02_tarjan_single_multiple_and_large_sccs(self):
        single = {'A': {'B': {}}, 'B': {'C': {}}, 'C': {'A': {}}}
        multi_sccs = filter_multi_person_sccs(find_strongly_connected_components(single))
        self.assertEqual(len(multi_sccs), 1)
        self.assertEqual(set(multi_sccs[0]), {'A', 'B', 'C'})

        two_sccs = {
            'A': {'B': {}}, 'B': {'C': {}}, 'C': {'A': {}, 'D': {}},
            'D': {'E': {}}, 'E': {'F': {}}, 'F': {'D': {}},
        }
        res_two = filter_multi_person_sccs(find_strongly_connected_components(two_sccs))
        self.assertEqual(len(res_two), 2)

        # Large SCC of 20 nodes in a ring
        large = {f'U{i}': {f'U{(i + 1) % 20}': {}} for i in range(20)}
        res_large = filter_multi_person_sccs(find_strongly_connected_components(large))
        self.assertEqual(len(res_large), 1)
        self.assertEqual(len(res_large[0]), 20)

    def test_03_rotation_canonicalization_and_distinct_directions(self):
        self.assertEqual(canonicalize_cycle(['B', 'C', 'A']), ('A', 'B', 'C'))
        self.assertEqual(canonicalize_cycle(['C', 'A', 'B']), ('A', 'B', 'C'))
        self.assertEqual(make_multi_person_loop_id(['A', 'B', 'C']), make_multi_person_loop_id(['C', 'A', 'B']))
        self.assertNotEqual(make_multi_person_loop_id(['A', 'B', 'C']), make_multi_person_loop_id(['A', 'C', 'B']))
        self.assertEqual(make_two_person_loop_id('B', 'A'), 'loop2_A_B')

    def test_04_bounded_dfs_rejects_6_person_and_enforces_limits(self):
        # 6-person ring: A->B->C->D->E->F->A (no shorter cycles)
        ring6 = {k: {nxt: {}} for k, nxt in [('A', 'B'), ('B', 'C'), ('C', 'D'), ('D', 'E'), ('E', 'F'), ('F', 'A')]}
        cycles, trunc = find_cycles_in_scc(['A', 'B', 'C', 'D', 'E', 'F'], ring6, start_user_id='A')
        self.assertEqual(cycles, [])
        self.assertFalse(trunc)

        # Dense 6-node graph triggers search budget or candidate limit cleanly
        dense = {u: {v: {} for v in ['A', 'B', 'C', 'D', 'E', 'F'] if v != u} for u in ['A', 'B', 'C', 'D', 'E', 'F']}
        c_lim, trunc_c = find_cycles_in_scc(list(dense.keys()), dense, start_user_id='A', max_cycles=3)
        self.assertEqual(len(c_lim), 3)
        self.assertTrue(trunc_c)

        _, trunc_e = find_cycles_in_scc(list(dense.keys()), dense, start_user_id='A', max_expansions=5)
        self.assertTrue(trunc_e)


class Step4MultiPersonDiscoveryTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s4_{uuid.uuid4().hex[:8]}_'
        self.user_ids = []
        self.client = APIClient()

    def tearDown(self):
        if self.user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['users'].delete_many({'_id': {'$in': self.user_ids}})
            self.db['auth_tokens'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['loop_proposals'].delete_many({'participant_ids': {'$in': self.user_ids}})

    def _mk(self, name, teach, learn, status='active', reliability=0.5):
        uid = f'{self.prefix}{name}'
        self.user_ids.append(uid)
        self.db['users'].insert_one({
            '_id': uid,
            'display_name': f'User {name}',
            'email': f'{uid}@example.com',
            'avatar_url': '',
            'location_name': 'Test City',
            'level': 'Level 2 Barterer',
            'rating': 4.6,
            'is_verified': True,
        })
        self.db['swap_profiles'].insert_one({
            'user_id': uid,
            'status': status,
            'active_loop_id': None,
            'city': 'Test City',
            'locality': 'Center',
            'exchange_mode': 'hybrid',
            'teach_skills': teach,
            'learn_skills': learn,
            'availability_slots': [],
            'timezone': 'UTC',
            'reliability_score': reliability,
            'wait_started_at': '2026-01-01T00:00:00+00:00',
            'created_at': '2026-01-01T00:00:00+00:00',
            'updated_at': '2026-01-01T00:00:00+00:00',
        })
        return uid

    def _s(self, name, seed):
        return _skill(name, f'{self.prefix}{name.lower()}', seed=seed)

    def test_05_valid_3_4_and_5_person_cycles(self):
        # 3-person: A->B->C->A
        ua = self._mk('3a', [self._s('S1', 1)], [self._s('S3', 3)])
        ub = self._mk('3b', [self._s('S2', 2)], [self._s('S1', 1)])
        uc = self._mk('3c', [self._s('S3', 3)], [self._s('S2', 2)])
        res3 = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        c3 = [c for c in res3['candidates'] if c['cycle_length'] == 3]
        self.assertEqual(len(c3), 1)
        self.assertEqual(c3[0]['loop_type'], 'three_person')
        self.assertEqual(c3[0]['state'], 'proposed')

        # 4-person: D->E->F->G->D
        ud = self._mk('4d', [self._s('K1', 11)], [self._s('K4', 14)])
        ue = self._mk('4e', [self._s('K2', 12)], [self._s('K1', 11)])
        uf = self._mk('4f', [self._s('K3', 13)], [self._s('K2', 12)])
        ug = self._mk('4g', [self._s('K4', 14)], [self._s('K3', 13)])
        res4 = discover_loops(requesting_user_id=ud, cycle_lengths=[4])
        c4 = [c for c in res4['candidates'] if c['cycle_length'] == 4]
        self.assertEqual(len(c4), 1)
        self.assertEqual(c4[0]['loop_type'], 'four_person')

        # 5-person: P1->P2->P3->P4->P5->P1
        p1 = self._mk('5_1', [self._s('M1', 21)], [self._s('M5', 25)])
        p2 = self._mk('5_2', [self._s('M2', 22)], [self._s('M1', 21)])
        p3 = self._mk('5_3', [self._s('M3', 23)], [self._s('M2', 22)])
        p4 = self._mk('5_4', [self._s('M4', 24)], [self._s('M3', 23)])
        p5 = self._mk('5_5', [self._s('M5', 25)], [self._s('M4', 24)])
        res5 = discover_loops(requesting_user_id=p1, cycle_lengths=[5])
        c5 = [c for c in res5['candidates'] if c['cycle_length'] == 5]
        self.assertEqual(len(c5), 1)
        self.assertEqual(c5[0]['loop_type'], 'five_person')

    def test_06_alias_semantic_and_blocked_in_3_person(self):
        vec_a = [1.0 if i == 10 else (0.9 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)]
        vec_b = [1.0 if i == 10 else (0.85 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)]

        # A teaches JS -> B learns JavaScript (alias)
        # B teaches Frontend UI -> C learns Frontend Dev (semantic)
        # C teaches Cooking -> A learns Cooking (exact)
        ua = self._mk('al_a', [_skill('JS', 'js', canon='javascript', seed=40)], [self._s('Cooking', 41)])
        ub = self._mk('al_b', [_skill('Frontend UI', f'{self.prefix}fui', custom_vec=vec_a)], [_skill('JavaScript', 'javascript', canon='javascript', seed=40)])
        uc = self._mk('al_c', [self._s('Cooking', 41)], [_skill('Frontend Dev', f'{self.prefix}fdev', custom_vec=vec_b)])

        res = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        self.assertEqual(res['discovered_count'], 1)
        self.assertLess(res['candidates'][0]['bottleneck_score'], 1.0)
        self.assertGreaterEqual(res['candidates'][0]['bottleneck_score'], 0.75)

        # Blocked pair breaks 3-person cycle: Java -> JavaScript
        ba = self._mk('blk_a', [_skill('Java', 'java', seed=5)], [self._s('Z3', 53)])
        bb = self._mk('blk_b', [self._s('Z2', 52)], [_skill('JavaScript', 'javascript', seed=6)])
        bc = self._mk('blk_c', [self._s('Z3', 53)], [self._s('Z2', 52)])
        res_blk = discover_loops(requesting_user_id=ba, cycle_lengths=[3])
        self.assertEqual(res_blk['discovered_count'], 0)

    def test_07_concurrent_and_repeated_discovery_no_duplicates(self):
        ua = self._mk('rep_a', [self._s('R1', 61)], [self._s('R3', 63)])
        ub = self._mk('rep_b', [self._s('R2', 62)], [self._s('R1', 61)])
        uc = self._mk('rep_c', [self._s('R3', 63)], [self._s('R2', 62)])
        expected_id = make_multi_person_loop_id([ua, ub, uc])

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futs = [
                pool.submit(discover_loops, ua, [3]),
                pool.submit(discover_loops, ub, [3]),
                pool.submit(discover_loops, uc, [3]),
            ]
            for f in futs:
                f.result()

        self.assertEqual(self.db['loop_proposals'].count_documents({'loop_id': expected_id}), 1)

    def test_08_scoring_formula_and_edge_rejection(self):
        with self.assertRaises(ValueError):
            compute_multi_person_score(
                [
                    {'similarity': 1.0, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
                    {'similarity': 0.9, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
                    {'similarity': 0.5, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
                ],
                [{'reliability_score': 0.5}, {'reliability_score': 0.5}, {'reliability_score': 0.5}],
            )
        sc = compute_multi_person_score(
            [
                {'similarity': 1.0, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
                {'similarity': 0.8, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
                {'similarity': 0.9, 'teaching_level': 'Intermediate', 'learning_level': 'Beginner'},
            ],
            [{'reliability_score': None}, {'reliability_score': 0.5}, {'reliability_score': 0.5}],
        )
        self.assertEqual(sc['bottleneck_score'], 0.8)
        self.assertEqual(sc['average_similarity'], 0.9)
        self.assertGreater(sc['composite_score'], 0.75)

    def test_09_stale_multi_person_on_pause_skill_change_and_delete(self):
        ua = self._mk('st_a', [self._s('T1', 71)], [self._s('T3', 73)])
        ub = self._mk('st_b', [self._s('T2', 72)], [self._s('T1', 71)])
        uc = self._mk('st_c', [self._s('T3', 73)], [self._s('T2', 72)])
        lid = make_multi_person_loop_id([ua, ub, uc])

        res = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        self.assertEqual(res['discovered_count'], 1)

        tok_a = create_token(ua)
        tok_b = create_token(ub)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')

        # Paused participant invalidates GET /api/skillloops/
        self.db['swap_profiles'].update_one({'user_id': uc}, {'$set': {'status': 'paused'}})
        self.assertEqual(self.client.get('/api/skillloops/?cycle_lengths=3').json(), [])

        # Reactivate, then break skill on B
        self.db['swap_profiles'].update_one({'user_id': uc}, {'$set': {'status': 'active'}})
        self.assertEqual(len(self.client.get('/api/skillloops/?cycle_lengths=3').json()), 1)

        self.db['swap_profiles'].update_one({'user_id': ub}, {'$set': {'teach_skills': [self._s('Other', 99)]}})
        self.assertEqual(self.client.get('/api/skillloops/?cycle_lengths=3').json(), [])

        # Re-discover cleans up stale proposed doc from DB
        res2 = discover_loops(requesting_user_id=ua, cycle_lengths=[3])
        self.assertEqual(res2['discovered_count'], 0)
        self.assertEqual(self.db['loop_proposals'].count_documents({'loop_id': lid}), 0)

        # Deleted participant profile handled safely
        self.db['swap_profiles'].delete_one({'user_id': uc})
        self.assertEqual(discover_loops(requesting_user_id=ua, cycle_lengths=[3])['discovered_count'], 0)

        # Non-participant authorization check
        ud = self._mk('non_part', [self._s('X1', 120)], [self._s('X2', 121)])
        tok_d = create_token(ud)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_d}')
        self.assertEqual(self.client.post('/api/skillloops/discover/', {'cycle_lengths': [99]}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/skillloops/discover/', {'cycle_lengths': [3]}, format='json').json()['discovered_count'], 0)

        # Missing embedding graceful handling
        ue = self._mk('miss_e', [{'label': '__miss_s4__', 'normalized_tag': f'{self.prefix}ms4', 'canonical_tag': f'{self.prefix}ms4', 'embedding': []}], [self._s('X1', 120)])
        with patch('skillloops.services.embedding_service.get_embedding_model', side_effect=EmbeddingError('offline')):
            self.assertEqual(discover_loops(requesting_user_id=ue, cycle_lengths=[3])['discovered_count'], 0)
