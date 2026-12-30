"""Automated tests for Step 3: Two-Person Reciprocal Skill Loop Discovery."""
import uuid
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient
from localswap.db import get_db

from skillloops.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME
from skillloops.services.discovery_service import (
    discover_two_person_loops,
    make_two_person_loop_id,
)
from skillloops.services.embedding_service import EmbeddingError
from skillloops.services.graph_service import build_directed_skill_graph
from skillloops.services.scoring_service import compute_two_person_score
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


class Step3TwoPersonDiscoveryTests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.prefix = f'__s3_{uuid.uuid4().hex[:8]}_'
        self.user_ids = []
        self.loop_ids = []
        self.client = APIClient()

    def tearDown(self):
        if self.user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.user_ids}})
            self.db['users'].delete_many({'_id': {'$in': self.user_ids}})
            self.db['auth_tokens'].delete_many({'user_id': {'$in': self.user_ids}})
        if self.loop_ids:
            self.db['loop_proposals'].delete_many({'loop_id': {'$in': self.loop_ids}})

    def _create_user_and_profile(self, name, teach, learn, status='active', active_loop_id=None, reliability=0.5):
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
            'status': status,
            'active_loop_id': active_loop_id,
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

    def test_01_valid_reciprocal_match(self):
        ua = self._create_user_and_profile(
            'a',
            teach=[_skill('Python', f'{self.prefix}python')],
            learn=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
        )
        ub = self._create_user_and_profile(
            'b',
            teach=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
            learn=[_skill('Python', f'{self.prefix}python')],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        res = discover_two_person_loops(requesting_user_id=ua)
        self.assertEqual(res['discovered_count'], 1)
        cand = res['candidates'][0]
        self.assertEqual(cand['loop_id'], lid)
        self.assertEqual(cand['you_teach'], 'Python')
        self.assertEqual(cand['you_receive'], 'Guitar')
        self.assertEqual(cand['state'], 'proposed')

    def test_02_one_direction_only_rejected(self):
        ua = self._create_user_and_profile(
            'a2',
            teach=[_skill('Python', f'{self.prefix}python')],
            learn=[_skill('Cooking', f'{self.prefix}cooking', seed=30)],
        )
        ub = self._create_user_and_profile(
            'b2',
            teach=[_skill('Pottery', f'{self.prefix}pottery', seed=40)],
            learn=[_skill('Python', f'{self.prefix}python')],
        )
        res = discover_two_person_loops(requesting_user_id=ua)
        partner_ids = [c['partner']['_id'] for c in res['candidates']]
        self.assertNotIn(ub, partner_ids)

    def test_03_self_match_rejected(self):
        ua = self._create_user_and_profile(
            'self',
            teach=[_skill('Python', f'{self.prefix}python')],
            learn=[_skill('Python', f'{self.prefix}python')],
        )
        profiles = list(self.db['swap_profiles'].find({'user_id': ua}))
        graph = build_directed_skill_graph(profiles, focus_user_id=ua)
        self.assertEqual(graph['adjacency_list'][ua], {})

    def test_04_deterministic_id_and_duplicate_prevention(self):
        self.assertEqual(
            make_two_person_loop_id('user_b', 'user_a'),
            make_two_person_loop_id('user_a', 'user_b'),
        )
        ua = self._create_user_and_profile(
            'd1',
            teach=[_skill('Python', f'{self.prefix}python'), _skill('Yoga', f'{self.prefix}yoga', seed=15)],
            learn=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
        )
        ub = self._create_user_and_profile(
            'd2',
            teach=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
            learn=[_skill('Python', f'{self.prefix}python'), _skill('Yoga', f'{self.prefix}yoga', seed=15)],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        res1 = discover_two_person_loops(requesting_user_id=ua)
        res2 = discover_two_person_loops(requesting_user_id=ub)
        self.assertEqual(len([c for c in res1['candidates'] if c['loop_id'] == lid]), 1)
        self.assertEqual(len([c for c in res2['candidates'] if c['loop_id'] == lid]), 1)
        self.assertEqual(self.db['loop_proposals'].count_documents({'loop_id': lid}), 1)

    def test_05_multiple_skills_and_alias_reciprocal_match(self):
        ua = self._create_user_and_profile(
            'm1',
            teach=[_skill('Cooking', f'{self.prefix}cook', seed=80), _skill('JS', 'js', canon='javascript', seed=90)],
            learn=[_skill('ReactJS', 'reactjs', canon='react', seed=100)],
        )
        ub = self._create_user_and_profile(
            'm2',
            teach=[_skill('React.js', 'react.js', canon='react', seed=100)],
            learn=[_skill('JavaScript', 'javascript', canon='javascript', seed=90)],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        res = discover_two_person_loops(requesting_user_id=ua)
        match = next((c for c in res['candidates'] if c['loop_id'] == lid), None)
        self.assertIsNotNone(match)
        self.assertEqual(match['you_teach'], 'JS')
        self.assertEqual(match['you_receive'], 'React.js')
        self.assertEqual(match['your_outgoing_score'], 1.0)
        self.assertEqual(match['partner_outgoing_score'], 1.0)

    def test_06_semantic_reciprocal_match(self):
        vec_a = [1.0 if i == 10 else (0.9 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)]
        vec_b = [1.0 if i == 10 else (0.85 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)]
        ua = self._create_user_and_profile(
            'sem1',
            teach=[_skill('Frontend UI', f'{self.prefix}fe_ui', custom_vec=vec_a)],
            learn=[_skill('Backend API', f'{self.prefix}be_api', custom_vec=vec_b)],
        )
        ub = self._create_user_and_profile(
            'sem2',
            teach=[_skill('Backend Services', f'{self.prefix}be_svc', custom_vec=vec_a)],
            learn=[_skill('Frontend Dev', f'{self.prefix}fe_dev', custom_vec=vec_b)],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        res = discover_two_person_loops(requesting_user_id=ua)
        match = next((c for c in res['candidates'] if c['loop_id'] == lid), None)
        self.assertIsNotNone(match)
        self.assertGreaterEqual(match['bottleneck_score'], 0.75)

    def test_07_blocked_pairs_and_ineligible_or_missing_skills(self):
        # Blocked pair on A->B: A teaches Java, B wants JavaScript (while B->A is Python->Python)
        ua = self._create_user_and_profile(
            'blk1',
            teach=[_skill('Java', 'java', seed=5)],
            learn=[_skill('Python', f'{self.prefix}py', seed=7)],
        )
        ub = self._create_user_and_profile(
            'blk2',
            teach=[_skill('Python', f'{self.prefix}py', seed=7)],
            learn=[_skill('JavaScript', 'javascript', seed=6)],
        )
        # Paused, missing skills, and active_loop_id
        u_paused = self._create_user_and_profile(
            'paused',
            teach=[_skill('Python', f'{self.prefix}py', seed=7)],
            learn=[_skill('Java', 'java', seed=5)],
            status='paused',
        )
        u_missing = self._create_user_and_profile('missing', teach=[], learn=[])
        u_locked = self._create_user_and_profile(
            'locked',
            teach=[_skill('Python', f'{self.prefix}py', seed=7)],
            learn=[_skill('Java', 'java', seed=5)],
            active_loop_id='loop2_other',
        )
        self.loop_ids.append(make_two_person_loop_id(ua, ub))

        res = discover_two_person_loops(requesting_user_id=ua)
        found_partners = {c['partner']['_id'] for c in res['candidates']}
        for bad_id in (ub, u_paused, u_missing, u_locked):
            self.assertNotIn(bad_id, found_partners)

    def test_08_loop_scoring_rejects_below_threshold_reverse(self):
        with self.assertRaises(ValueError):
            compute_two_person_score(
                {'similarity': 1.0, 'teaching_level': 'Advanced', 'learning_level': 'Beginner'},
                {'similarity': 0.50, 'teaching_level': 'Intermediate', 'learning_level': 'Intermediate'},
                {'reliability_score': 0.8},
                {'reliability_score': 0.8},
            )
        scores = compute_two_person_score(
            {'similarity': 1.0, 'teaching_level': 'Advanced', 'learning_level': 'Beginner'},
            {'similarity': 0.80, 'teaching_level': 'Intermediate', 'learning_level': 'Intermediate'},
            {'reliability_score': 0.6},
            {'reliability_score': 0.8},
        )
        self.assertEqual(scores['bottleneck_score'], 0.8)
        self.assertGreater(scores['composite_score'], 0.75)

    def test_09_api_auth_authorization_and_empty_results(self):
        # Unauthenticated -> 401
        self.assertEqual(self.client.post('/api/skillloops/discover/').status_code, 401)
        self.assertEqual(self.client.get('/api/skillloops/').status_code, 401)

        ua = self._create_user_and_profile(
            'api_a',
            teach=[_skill('UniqueSkillA', f'{self.prefix}uniq_a', seed=111)],
            learn=[_skill('UniqueSkillB', f'{self.prefix}uniq_b', seed=112)],
        )
        ub = self._create_user_and_profile(
            'api_b',
            teach=[_skill('UniqueSkillB', f'{self.prefix}uniq_b', seed=112)],
            learn=[_skill('UniqueSkillA', f'{self.prefix}uniq_a', seed=111)],
        )
        uc = self._create_user_and_profile(
            'api_c',
            teach=[_skill('UniqueSkillC', f'{self.prefix}uniq_c', seed=113)],
            learn=[_skill('UniqueSkillD', f'{self.prefix}uniq_d', seed=114)],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        tok_a = create_token(ua)
        tok_c = create_token(uc)

        # Empty discovery for C
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_c}')
        res_c = self.client.post('/api/skillloops/discover/')
        self.assertEqual(res_c.status_code, 200)
        self.assertEqual(res_c.json()['discovered_count'], 0)

        # Successful discovery for A
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        res_a = self.client.post('/api/skillloops/discover/')
        self.assertEqual(res_a.status_code, 200)
        self.assertEqual(res_a.json()['discovered_count'], 1)

        # A can view candidate detail; C gets 403
        self.assertEqual(self.client.get(f'/api/skillloops/candidates/{lid}/').status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_c}')
        self.assertEqual(self.client.get(f'/api/skillloops/candidates/{lid}/').status_code, 403)

    def test_10_embedding_service_failure_handled_gracefully(self):
        ua = self._create_user_and_profile(
            'fail_a',
            teach=[{'label': '__uncached_x__', 'normalized_tag': f'{self.prefix}x', 'canonical_tag': f'{self.prefix}x', 'embedding': []}],
            learn=[{'label': '__uncached_y__', 'normalized_tag': f'{self.prefix}y', 'canonical_tag': f'{self.prefix}y', 'embedding': []}],
        )
        ub = self._create_user_and_profile(
            'fail_b',
            teach=[{'label': '__uncached_y__', 'normalized_tag': f'{self.prefix}y', 'canonical_tag': f'{self.prefix}y', 'embedding': []}],
            learn=[{'label': '__uncached_z__', 'normalized_tag': f'{self.prefix}z', 'canonical_tag': f'{self.prefix}z', 'embedding': []}],
        )
        with patch('skillloops.services.embedding_service.get_embedding_model', side_effect=EmbeddingError('offline')):
            res = discover_two_person_loops(requesting_user_id=ua)
            self.assertEqual(res['discovered_count'], 0)
            self.assertEqual(res['candidates'], [])

    def test_11_stale_candidate_removed_when_partner_pauses_or_changes_skills(self):
        ua = self._create_user_and_profile(
            'st_a',
            teach=[_skill('Python', f'{self.prefix}python')],
            learn=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
        )
        ub = self._create_user_and_profile(
            'st_b',
            teach=[_skill('Guitar', f'{self.prefix}guitar', seed=20)],
            learn=[_skill('Python', f'{self.prefix}python')],
        )
        lid = make_two_person_loop_id(ua, ub)
        self.loop_ids.append(lid)

        res1 = discover_two_person_loops(requesting_user_id=ua)
        self.assertEqual(res1['discovered_count'], 1)

        # Partner pauses profile -> stale candidate must not appear on GET or re-discover
        self.db['swap_profiles'].update_one({'user_id': ub}, {'$set': {'status': 'paused'}})
        tok_a = create_token(ua)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tok_a}')
        self.assertEqual(self.client.get('/api/skillloops/').json(), [])
        res2 = discover_two_person_loops(requesting_user_id=ua)
        self.assertEqual(res2['discovered_count'], 0)
        self.assertEqual(self.db['loop_proposals'].count_documents({'loop_id': lid}), 0)
