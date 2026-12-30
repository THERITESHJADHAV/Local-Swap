"""Automated regression tests for Skill Loops Step 2 & Step 2.2."""
import math
import uuid
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase
from localswap.db import get_db

from skillloops.config import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL_NAME,
    SKILL_SIMILARITY_THRESHOLD,
)
from skillloops.services.embedding_service import (
    EmbeddingError,
    get_or_create_skill_embedding,
    is_valid_embedding,
    refresh_skill_embeddings,
)
from skillloops.services.normalization import normalize_skill_tag
from skillloops.services.similarity_service import (
    SimilarityError,
    calculate_cosine_similarity,
    compare_skill_pair,
    compare_teaching_to_learning,
)
from skillloops.services.skill_rules import resolve_canonical_skill


def _make_unit_vec(seed_idx, dim=EMBEDDING_DIMENSIONS):
    vec = [0.0] * dim
    vec[seed_idx % dim] = 1.0
    vec[(seed_idx + 1) % dim] = 0.5
    return vec


def _fake_batch_encode(texts):
    mapping = {
        'python': _make_unit_vec(1),
        'java': _make_unit_vec(50),
        'react': [1.0 if i == 10 else (0.9 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)],
        'react development': [1.0 if i == 10 else (0.85 if i == 11 else 0.0) for i in range(EMBEDDING_DIMENSIONS)],
        'graphic design': _make_unit_vec(200),
    }
    out = []
    for t in texts:
        key = normalize_skill_tag(t)
        if key in mapping:
            out.append(mapping[key])
        else:
            out.append(_make_unit_vec(sum(ord(c) for c in key)))
    return out


class SkillLoopsStep2And22Tests(SimpleTestCase):
    def setUp(self):
        self.db = get_db()
        self.test_prefix = f'__test_{uuid.uuid4().hex[:8]}_'
        self.created_tags = []
        self.created_user_ids = []

    def tearDown(self):
        if self.created_tags:
            self.db['skill_embeddings'].delete_many({'normalized_tag': {'$in': self.created_tags}})
        if self.created_user_ids:
            self.db['swap_profiles'].delete_many({'user_id': {'$in': self.created_user_ids}})

    def test_01_threshold_configured_to_075(self):
        self.assertEqual(SKILL_SIMILARITY_THRESHOLD, 0.75)

    def test_02_exact_matches(self):
        for a, b in [
            ('Python', 'Python'),
            ('Yoga', 'yoga'),
            ('Photography', '  Photography  '),
            ('Guitar Lessons', 'guitar lessons'),
        ]:
            res = compare_skill_pair(a, b)
            self.assertTrue(res['is_compatible'], f'{a} <-> {b} should match')
            self.assertEqual(res['similarity_score'], 1.0)
            self.assertEqual(res['matching_method'], 'exact_match')

    @patch('skillloops.services.embedding_service.generate_batch_embeddings')
    def test_03_alias_matches_bidirectional_without_inference(self, mock_encode):
        alias_pairs = [
            ('React.js', 'ReactJS'),
            ('Node.js', 'NodeJS'),
            ('C++', 'C Plus Plus'),
            ('JavaScript', 'JS'),
            ('ML', 'Machine Learning'),
            ('SQL', 'Structured Query Language'),
            ('SEO', 'Search Engine Optimization'),
            ('Watercolor Painting', 'Watercolour Painting'),
            ('Python', 'Python programming'),
            ('TS', 'TypeScript'),
            ('AI', 'Artificial Intelligence'),
            ('DL', 'Deep Learning'),
            ('HTML5', 'HTML'),
            ('CSS3', 'CSS'),
        ]
        for a, b in alias_pairs:
            r1 = compare_skill_pair(a, b)
            r2 = compare_skill_pair(b, a)
            for res in (r1, r2):
                self.assertTrue(res['is_compatible'], f'{a} <-> {b} should match via alias')
                self.assertEqual(res['similarity_score'], 1.0)
                self.assertEqual(res['matching_method'], 'alias_match')
        self.assertEqual(mock_encode.call_count, 0)

    def test_04_ui_design_and_ux_design_remain_distinct(self):
        self.assertEqual(resolve_canonical_skill('UI Design'), 'user interface design')
        self.assertEqual(resolve_canonical_skill('UX Design'), 'user experience design')
        self.assertNotEqual(
            resolve_canonical_skill('UI Design'),
            resolve_canonical_skill('UX Design'),
        )

    @patch('skillloops.services.embedding_service.generate_batch_embeddings')
    def test_05_blocked_false_positive_pairs_symmetric(self, mock_encode):
        blocked_pairs = [
            ('Acoustic Guitar', 'Electric Guitar'),
            ('Java', 'JavaScript'),
            ('Java', 'JS'),
            ('Machine Learning', 'Deep Learning'),
            ('ML', 'DL'),
            ('Graphic Design', 'UI/UX Design'),
            ('Programming', 'Python'),
            ('Web Development', 'Frontend Development'),
            ('Photography', 'Portrait Photography'),
            ('Cooking', 'Italian Baking'),
        ]
        for a, b in blocked_pairs:
            r1 = compare_skill_pair(a, b)
            r2 = compare_skill_pair(b, a)
            for res in (r1, r2):
                self.assertFalse(res['is_compatible'], f'{a} <-> {b} must be blocked')
                self.assertEqual(res['matching_method'], 'blocked_pair')
        self.assertEqual(mock_encode.call_count, 0)

    @patch('skillloops.services.embedding_service.generate_batch_embeddings', side_effect=_fake_batch_encode)
    def test_06_semantic_match_with_mocked_vectors(self, _mock_encode):
        res = compare_skill_pair(
            {'label': 'React.js', 'normalized_tag': 'react.js', 'canonical_tag': 'react', 'embedding': _fake_batch_encode(['react'])[0], 'embedding_model': EMBEDDING_MODEL_NAME},
            {'label': 'React development', 'normalized_tag': 'react development', 'canonical_tag': 'react development', 'embedding': _fake_batch_encode(['react development'])[0], 'embedding_model': EMBEDDING_MODEL_NAME},
        )
        self.assertTrue(res['is_compatible'])
        self.assertEqual(res['matching_method'], 'semantic_match')
        self.assertGreaterEqual(res['similarity_score'], 0.75)

    def test_07_unrelated_skills_below_threshold(self):
        res = compare_skill_pair(
            {'label': 'Graphic Design', 'normalized_tag': 'graphic design', 'canonical_tag': 'graphic design', 'embedding': _fake_batch_encode(['graphic design'])[0], 'embedding_model': EMBEDDING_MODEL_NAME},
            {'label': 'Python', 'normalized_tag': 'python', 'canonical_tag': 'python', 'embedding': _fake_batch_encode(['python'])[0], 'embedding_model': EMBEDDING_MODEL_NAME},
        )
        self.assertFalse(res['is_compatible'])
        self.assertEqual(res['matching_method'], 'below_threshold')

    @patch('skillloops.services.embedding_service.generate_batch_embeddings', side_effect=_fake_batch_encode)
    def test_08_canonical_cache_reuse(self, mock_encode):
        tag = f'{self.test_prefix}python'
        self.created_tags.append(tag)
        vec1, hit1 = get_or_create_skill_embedding(tag)
        self.assertFalse(hit1)
        vec2, hit2 = get_or_create_skill_embedding(f'  {tag.upper()}  ')
        self.assertTrue(hit2)
        self.assertEqual(vec1, vec2)
        self.assertEqual(mock_encode.call_count, 1)

    @patch('skillloops.services.embedding_service.generate_batch_embeddings', side_effect=_fake_batch_encode)
    def test_09_non_text_changes_skip_embedding_generation(self, mock_encode):
        tag = f'{self.test_prefix}python'
        vec = _fake_batch_encode(['python'])[0]
        prev = {
            'teach_skills': [{
                'label': 'Python',
                'normalized_tag': tag,
                'canonical_tag': tag,
                'level': 'Beginner',
                'embedding': vec,
                'embedding_model': EMBEDDING_MODEL_NAME,
                'embedding_updated_at': '2026-01-01T00:00:00+00:00',
            }],
            'learn_skills': [],
        }
        next_prof = {
            'teach_skills': [{
                'label': 'Python',
                'normalized_tag': tag,
                'level': 'Advanced',
                'embedding': [],
                'embedding_model': None,
                'embedding_updated_at': None,
            }],
            'learn_skills': [],
        }
        refreshed, stats = refresh_skill_embeddings(next_prof, previous_profile=prev)
        self.assertEqual(mock_encode.call_count, 0)
        self.assertEqual(stats['generated'], 0)
        self.assertEqual(refreshed['teach_skills'][0]['embedding'], vec)

    def test_10_invalid_vectors_and_model_failure(self):
        with self.assertRaises(SimilarityError):
            calculate_cosine_similarity([], [])
        with self.assertRaises(SimilarityError):
            calculate_cosine_similarity([0.0] * EMBEDDING_DIMENSIONS, [1.0] * EMBEDDING_DIMENSIONS)
        with self.assertRaises(SimilarityError):
            calculate_cosine_similarity([math.nan] + [1.0] * 383, [1.0] * 384)
        self.assertFalse(is_valid_embedding([0.0] * EMBEDDING_DIMENSIONS))

        with patch('skillloops.services.embedding_service.get_embedding_model', side_effect=EmbeddingError('offline')):
            prof = {
                'teach_skills': [{
                    'label': '__offline_skill_22__',
                    'normalized_tag': '__offline_skill_22__',
                    'level': 'Beginner',
                    'embedding': [],
                    'embedding_model': None,
                    'embedding_updated_at': None,
                }],
                'learn_skills': [],
            }
            out, st = refresh_skill_embeddings(prof)
            self.assertEqual(st['failed'], 1)
            self.assertEqual(out['teach_skills'][0]['embedding'], [])

    @patch('skillloops.services.embedding_service.generate_batch_embeddings', side_effect=_fake_batch_encode)
    def test_11_backfill_command_idempotent(self, mock_encode):
        uid = f'{self.test_prefix}user'
        tag = f'{self.test_prefix}python'
        self.created_user_ids.append(uid)
        self.created_tags.append(tag)

        self.db['swap_profiles'].insert_one({
            'user_id': uid,
            'status': 'active',
            'teach_skills': [{
                'label': 'Python',
                'normalized_tag': tag,
                'level': 'Intermediate',
                'embedding': [],
                'embedding_model': None,
                'embedding_updated_at': None,
            }],
            'learn_skills': [],
        })
        call_command('backfill_skill_embeddings')
        calls = mock_encode.call_count
        self.assertGreaterEqual(calls, 1)

        call_command('backfill_skill_embeddings')
        self.assertEqual(mock_encode.call_count, calls)

    def test_12_directional_comparison_with_alias(self):
        user_a = {
            'teach_skills': [{'label': 'JS', 'normalized_tag': 'js'}],
            'learn_skills': [{'label': 'Guitar', 'normalized_tag': 'guitar'}],
        }
        user_b = {
            'teach_skills': [{'label': 'Pottery', 'normalized_tag': 'pottery'}],
            'learn_skills': [{'label': 'JavaScript', 'normalized_tag': 'javascript'}],
        }
        a_to_b = compare_teaching_to_learning(user_a, user_b)
        b_to_a = compare_teaching_to_learning(user_b, user_a)
        self.assertTrue(a_to_b['has_match'])
        self.assertEqual(a_to_b['matching_method'], 'alias_match')
        self.assertFalse(b_to_a['has_match'])
