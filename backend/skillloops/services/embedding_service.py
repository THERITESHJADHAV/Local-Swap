"""Reusable sentence-embedding and MongoDB caching service for Skill Loops."""
import logging
import math
import threading
from datetime import datetime, timezone

from ..config import (
    EMBEDDING_MODEL_NAME,
    EMBEDDING_MODEL_VERSION,
    EMBEDDING_DIMENSIONS,
    EMBEDDING_DEVICE,
)
from ..repositories import embedding_repository
from .normalization import normalize_skill_tag
from .skill_rules import resolve_canonical_skill

logger = logging.getLogger(__name__)

_model_instance = None
_model_lock = threading.Lock()


class EmbeddingError(Exception):
    """Raised when embedding generation or model initialization fails."""


def get_embedding_model():
    """Lazily load and cache the SentenceTransformer model once per process."""
    global _model_instance
    if _model_instance is not None:
        return _model_instance

    with _model_lock:
        if _model_instance is not None:
            return _model_instance
        try:
            from sentence_transformers import SentenceTransformer
            _model_instance = SentenceTransformer(
                EMBEDDING_MODEL_NAME,
                device=EMBEDDING_DEVICE,
            )
            return _model_instance
        except Exception as exc:
            logger.exception('Failed to load embedding model %s', EMBEDDING_MODEL_NAME)
            raise EmbeddingError('Embedding model is currently unavailable.') from exc


def is_valid_embedding(vector, expected_dim=EMBEDDING_DIMENSIONS):
    """Validate that vector is a non-zero finite list of expected dimensions."""
    if not isinstance(vector, list) or len(vector) != expected_dim:
        return False
    norm_sq = 0.0
    for val in vector:
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
            return False
        norm_sq += float(val) * float(val)
    return norm_sq > 0.0


def generate_embedding(text):
    """Generate a single embedding vector for normalized skill text."""
    normalized = normalize_skill_tag(text)
    if not normalized:
        raise EmbeddingError('Skill text cannot be empty.')
    vectors = generate_batch_embeddings([normalized])
    return vectors[0]


def generate_batch_embeddings(texts):
    """Generate embedding vectors in batch on CPU for a list of skill strings."""
    normalized_texts = [normalize_skill_tag(t) for t in texts]
    if any(not t for t in normalized_texts):
        raise EmbeddingError('Batch contains empty or invalid skill text.')

    model = get_embedding_model()
    try:
        raw_vectors = model.encode(
            normalized_texts,
            convert_to_numpy=True,
            normalize_embeddings=False,
        )
        result = []
        for vec in raw_vectors:
            as_list = [float(x) for x in vec.tolist()]
            if not is_valid_embedding(as_list):
                raise EmbeddingError('Generated embedding has invalid dimensions or values.')
            result.append(as_list)
        return result
    except EmbeddingError:
        raise
    except Exception as exc:
        logger.exception('Batch embedding generation failed')
        raise EmbeddingError('Failed to generate skill embeddings.') from exc


def get_or_create_skill_embedding(skill):
    """
    Retrieve cached embedding for a skill label/dict using its canonical skill name,
    or generate & cache it. Returns (vector, cache_hit: bool).
    """
    label = skill.get('label', '') if isinstance(skill, dict) else str(skill or '')
    canonical_tag = resolve_canonical_skill(label)
    if not canonical_tag:
        raise EmbeddingError('Skill label cannot be empty.')

    cached = embedding_repository.get_cached_embedding(
        canonical_tag, EMBEDDING_MODEL_NAME, EMBEDDING_MODEL_VERSION
    )
    if cached and is_valid_embedding(cached.get('embedding')):
        return cached['embedding'], True

    vector = generate_embedding(canonical_tag)
    embedding_repository.upsert_cached_embedding(
        canonical_tag,
        EMBEDDING_MODEL_NAME,
        EMBEDDING_MODEL_VERSION,
        vector,
        EMBEDDING_DIMENSIONS,
    )
    return vector, False


def resolve_embeddings_for_tags(tags):
    """
    Batch-resolve embeddings for multiple tags (canonicalized) using MongoDB cache first,
    running model inference only for uncached or invalid entries.
    Returns (vectors_by_canonical_tag, stats_dict).
    """
    unique_canonical = list(dict.fromkeys(
        resolve_canonical_skill(t) for t in tags if resolve_canonical_skill(t)
    ))
    if not unique_canonical:
        return {}, {'cache_hits': 0, 'generated': 0, 'failed': 0}

    cached_docs = embedding_repository.get_cached_embeddings_batch(
        unique_canonical, EMBEDDING_MODEL_NAME, EMBEDDING_MODEL_VERSION
    )

    vectors = {}
    missing_tags = []
    cache_hits = 0

    for tag in unique_canonical:
        doc = cached_docs.get(tag)
        if doc and is_valid_embedding(doc.get('embedding')):
            vectors[tag] = doc['embedding']
            cache_hits += 1
        else:
            missing_tags.append(tag)

    generated = 0
    failed = 0
    if missing_tags:
        try:
            new_vectors = generate_batch_embeddings(missing_tags)
            for tag, vec in zip(missing_tags, new_vectors):
                embedding_repository.upsert_cached_embedding(
                    tag,
                    EMBEDDING_MODEL_NAME,
                    EMBEDDING_MODEL_VERSION,
                    vec,
                    EMBEDDING_DIMENSIONS,
                )
                vectors[tag] = vec
                generated += 1
        except EmbeddingError:
            failed = len(missing_tags)

    return vectors, {'cache_hits': cache_hits, 'generated': generated, 'failed': failed}


def _skill_needs_refresh(skill, prev_by_tag):
    """Determine if a skill needs cache lookup / embedding generation."""
    tag = skill.get('normalized_tag', '')
    canonical = resolve_canonical_skill(tag or skill.get('label', ''))
    prev = prev_by_tag.get(tag)
    if (
        prev
        and prev.get('embedding_model') == EMBEDDING_MODEL_NAME
        and (prev.get('canonical_tag') or resolve_canonical_skill(prev.get('normalized_tag', ''))) == canonical
        and is_valid_embedding(prev.get('embedding'))
    ):
        return False, prev

    if (
        skill.get('embedding_model') == EMBEDDING_MODEL_NAME
        and (skill.get('canonical_tag') or canonical) == canonical
        and is_valid_embedding(skill.get('embedding'))
    ):
        return False, skill

    return True, None


def refresh_skill_embeddings(profile, previous_profile=None):
    """
    Populate or reuse embeddings on teach_skills and learn_skills in a profile.
    - Unchanged skills (same normalized_tag & canonical_tag, valid vector, same model) keep their vector.
    - New/changed/outdated skills check the shared MongoDB cache by canonical name first.
    - If model inference fails, valid profile fields are preserved with empty embedding.
    """
    prev_teach = {
        s.get('normalized_tag'): s
        for s in (previous_profile or {}).get('teach_skills', [])
        if s.get('normalized_tag')
    }
    prev_learn = {
        s.get('normalized_tag'): s
        for s in (previous_profile or {}).get('learn_skills', [])
        if s.get('normalized_tag')
    }

    canonical_to_resolve = []
    for skill in profile.get('teach_skills', []):
        canonical = resolve_canonical_skill(skill.get('normalized_tag') or skill.get('label', ''))
        skill['canonical_tag'] = canonical
        needs, reused = _skill_needs_refresh(skill, prev_teach)
        if not needs and reused:
            skill['embedding'] = reused['embedding']
            skill['embedding_model'] = reused.get('embedding_model', EMBEDDING_MODEL_NAME)
            skill['embedding_updated_at'] = reused.get('embedding_updated_at')
        else:
            canonical_to_resolve.append(canonical)

    for skill in profile.get('learn_skills', []):
        canonical = resolve_canonical_skill(skill.get('normalized_tag') or skill.get('label', ''))
        skill['canonical_tag'] = canonical
        needs, reused = _skill_needs_refresh(skill, prev_learn)
        if not needs and reused:
            skill['embedding'] = reused['embedding']
            skill['embedding_model'] = reused.get('embedding_model', EMBEDDING_MODEL_NAME)
            skill['embedding_updated_at'] = reused.get('embedding_updated_at')
        else:
            canonical_to_resolve.append(canonical)

    if not canonical_to_resolve:
        return profile, {'cache_hits': 0, 'generated': 0, 'failed': 0}

    vectors_by_canonical, stats = resolve_embeddings_for_tags(canonical_to_resolve)
    now = datetime.now(timezone.utc).isoformat()

    for skill in profile.get('teach_skills', []) + profile.get('learn_skills', []):
        canonical = skill.get('canonical_tag') or resolve_canonical_skill(skill.get('label', ''))
        if canonical in vectors_by_canonical and (
            skill.get('embedding_model') != EMBEDDING_MODEL_NAME
            or not is_valid_embedding(skill.get('embedding'))
        ):
            skill['embedding'] = vectors_by_canonical[canonical]
            skill['embedding_model'] = EMBEDDING_MODEL_NAME
            skill['embedding_updated_at'] = now
        elif not is_valid_embedding(skill.get('embedding')):
            skill['embedding'] = []
            skill['embedding_model'] = EMBEDDING_MODEL_NAME
            skill['embedding_updated_at'] = None

    return profile, stats
