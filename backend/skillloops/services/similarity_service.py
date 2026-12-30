"""Cosine similarity and compatibility decision pipeline for Skill Loops."""
import numpy as np

from ..config import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL_NAME,
    SKILL_SIMILARITY_THRESHOLD,
)
from .embedding_service import (
    EmbeddingError,
    get_or_create_skill_embedding,
    is_valid_embedding,
)
from .normalization import clean_skill_label, normalize_skill_tag
from .skill_rules import is_blocked_pair, resolve_canonical_skill


class SimilarityError(ValueError):
    """Raised when vector similarity cannot be computed safely."""


def calculate_cosine_similarity(vector_a, vector_b):
    """
    Calculate cosine similarity between two numeric vectors using NumPy.
    Returns a float in [-1.0, 1.0].
    """
    if not isinstance(vector_a, (list, tuple, np.ndarray)) or not isinstance(
        vector_b, (list, tuple, np.ndarray)
    ):
        raise SimilarityError('Both vectors must be sequences of numbers.')

    arr_a = np.asarray(vector_a, dtype=np.float64)
    arr_b = np.asarray(vector_b, dtype=np.float64)

    if arr_a.ndim != 1 or arr_b.ndim != 1:
        raise SimilarityError('Vectors must be 1-dimensional.')
    if arr_a.size == 0 or arr_b.size == 0:
        raise SimilarityError('Vectors cannot be empty.')
    if arr_a.size != arr_b.size:
        raise SimilarityError(
            f'Vector dimensions do not match ({arr_a.size} vs {arr_b.size}).'
        )
    if not np.all(np.isfinite(arr_a)) or not np.all(np.isfinite(arr_b)):
        raise SimilarityError('Vectors contain NaN or infinite values.')

    norm_a = float(np.linalg.norm(arr_a))
    norm_b = float(np.linalg.norm(arr_b))
    if norm_a == 0.0 or norm_b == 0.0:
        raise SimilarityError('Cannot compute cosine similarity for zero-norm vectors.')

    sim = float(np.dot(arr_a, arr_b) / (norm_a * norm_b))
    return max(-1.0, min(1.0, sim))


def _resolve_skill_info(skill):
    """Extract (label, normalized_tag, canonical_tag, embedding_or_none, model_name)."""
    if isinstance(skill, dict):
        label = clean_skill_label(skill.get('label', ''))
        norm_tag = skill.get('normalized_tag') or normalize_skill_tag(label)
        canon_tag = skill.get('canonical_tag') or resolve_canonical_skill(norm_tag or label)
        emb = skill.get('embedding')
        model = skill.get('embedding_model')
        return label, norm_tag, canon_tag, emb, model
    label = clean_skill_label(str(skill or ''))
    norm_tag = normalize_skill_tag(label)
    canon_tag = resolve_canonical_skill(norm_tag)
    return label, norm_tag, canon_tag, None, None


def _build_result(
    teach_label,
    learn_label,
    canon_teach,
    canon_learn,
    similarity,
    is_compatible,
    exact_match,
    matching_method,
    reason,
):
    return {
        'teaching_skill': teach_label,
        'learning_skill': learn_label,
        'canonical_teaching_skill': canon_teach,
        'canonical_learning_skill': canon_learn,
        'similarity_score': similarity,
        'cosine_similarity': similarity,  # backward-compatible alias
        'is_compatible': is_compatible,
        'exact_match': exact_match,
        'matching_method': matching_method,
        'match_type': matching_method,  # backward-compatible alias
        'reason': reason,
    }


def compare_skill_pair(
    teaching_skill,
    learning_skill,
    threshold=SKILL_SIMILARITY_THRESHOLD,
):
    """
    Evaluate compatibility between a teaching skill and learning skill:
    1. Normalize both skill names
    2. Resolve both through the alias dictionary
    3. Check exact normalized match -> exact_match (1.0)
    4. Check canonical equality -> alias_match (1.0)
    5. Check known incompatible pairs -> blocked_pair (False)
    6. Compute cosine similarity from cached/generated embeddings
    7. Apply similarity threshold -> semantic_match or below_threshold
    """
    teach_label, norm_teach, canon_teach, teach_emb, teach_model = _resolve_skill_info(teaching_skill)
    learn_label, norm_learn, canon_learn, learn_emb, learn_model = _resolve_skill_info(learning_skill)

    if not norm_teach or not norm_learn:
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            None, False, False, 'embedding_error', 'Empty or invalid skill name.',
        )

    # Step 3: Exact normalized equality
    if norm_teach == norm_learn:
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            1.0, True, True, 'exact_match', 'Exact normalized skill match.',
        )

    # Step 4: Canonical alias equality
    if canon_teach == canon_learn:
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            1.0, True, True, 'alias_match',
            f'Both skills map to canonical skill "{canon_teach}".',
        )

    # Step 5 & 6: Known incompatible pairs (symmetric)
    if is_blocked_pair(canon_teach, canon_learn):
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            None, False, False, 'blocked_pair',
            f'Explicitly blocked pair ({canon_teach} <-> {canon_learn}).',
        )

    # Reject incompatible model versions on pre-attached vectors
    if teach_model and teach_model != EMBEDDING_MODEL_NAME:
        teach_emb = None
    if learn_model and learn_model != EMBEDDING_MODEL_NAME:
        learn_emb = None

    # Step 7 & 8: Semantic cosine similarity against threshold
    try:
        if not is_valid_embedding(teach_emb, EMBEDDING_DIMENSIONS):
            teach_emb, _ = get_or_create_skill_embedding(canon_teach)
        if not is_valid_embedding(learn_emb, EMBEDDING_DIMENSIONS):
            learn_emb, _ = get_or_create_skill_embedding(canon_learn)

        similarity = round(calculate_cosine_similarity(teach_emb, learn_emb), 4)
        if similarity >= threshold:
            return _build_result(
                teach_label, learn_label, canon_teach, canon_learn,
                similarity, True, False, 'semantic_match',
                f'Cosine similarity {similarity:.4f} >= threshold {threshold:.2f}.',
            )
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            similarity, False, False, 'below_threshold',
            f'Cosine similarity {similarity:.4f} < threshold {threshold:.2f}.',
        )
    except (EmbeddingError, SimilarityError) as exc:
        return _build_result(
            teach_label, learn_label, canon_teach, canon_learn,
            None, False, False, 'embedding_error', str(exc),
        )


def compare_teaching_to_learning(
    teacher_profile,
    learner_profile,
    threshold=SKILL_SIMILARITY_THRESHOLD,
):
    """
    Directionally compare teacher_profile.teach_skills against learner_profile.learn_skills.
    Returns the best compatible pair, or has_match=False if none qualifies.
    """
    teach_skills = (teacher_profile or {}).get('teach_skills') or []
    learn_skills = (learner_profile or {}).get('learn_skills') or []

    best = None
    for t_skill in teach_skills:
        for l_skill in learn_skills:
            res = compare_skill_pair(t_skill, l_skill, threshold=threshold)
            if not res['is_compatible']:
                continue
            score = res['similarity_score'] or 0.0
            if best is None or score > (best['skill_similarity'] or 0.0):
                best = {
                    'has_match': True,
                    'teaching_skill': res['teaching_skill'],
                    'learning_skill': res['learning_skill'],
                    'canonical_teaching_skill': res['canonical_teaching_skill'],
                    'canonical_learning_skill': res['canonical_learning_skill'],
                    'skill_similarity': res['similarity_score'],
                    'matching_method': res['matching_method'],
                    'match_type': res['matching_method'],
                    'reason': res['reason'],
                }
                if res['matching_method'] in ('exact_match', 'alias_match'):
                    return best

    if best:
        return best

    return {
        'has_match': False,
        'teaching_skill': None,
        'learning_skill': None,
        'canonical_teaching_skill': None,
        'canonical_learning_skill': None,
        'skill_similarity': None,
        'matching_method': None,
        'match_type': None,
        'reason': 'No compatible skill pairs found.',
    }
