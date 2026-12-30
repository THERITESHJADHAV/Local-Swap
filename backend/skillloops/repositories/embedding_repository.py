"""MongoDB repository for cached skill_embeddings."""
from datetime import datetime, timezone
from pymongo import ASCENDING
from localswap.db import get_collection

COLLECTION_NAME = 'skill_embeddings'
_indexes_ensured = False


def get_embeddings_collection():
    """Return the skill_embeddings collection with unique compound index ensured."""
    global _indexes_ensured
    col = get_collection(COLLECTION_NAME)
    if not _indexes_ensured:
        col.create_index(
            [
                ('normalized_tag', ASCENDING),
                ('model_name', ASCENDING),
                ('model_version', ASCENDING),
            ],
            unique=True,
            name='uniq_skill_embedding_cache',
        )
        _indexes_ensured = True
    return col


def get_cached_embedding(normalized_tag, model_name, model_version):
    """Retrieve a single cached embedding document."""
    return get_embeddings_collection().find_one({
        'normalized_tag': normalized_tag,
        'model_name': model_name,
        'model_version': model_version,
    })


def get_cached_embeddings_batch(normalized_tags, model_name, model_version):
    """Batch-retrieve cached embeddings for a list of normalized_tags."""
    if not normalized_tags:
        return {}
    cursor = get_embeddings_collection().find({
        'normalized_tag': {'$in': list(set(normalized_tags))},
        'model_name': model_name,
        'model_version': model_version,
    })
    return {doc['normalized_tag']: doc for doc in cursor}


def upsert_cached_embedding(normalized_tag, model_name, model_version, embedding, dimensions):
    """Atomically insert or update a cached skill embedding without duplicates."""
    now = datetime.now(timezone.utc).isoformat()
    col = get_embeddings_collection()
    col.update_one(
        {
            'normalized_tag': normalized_tag,
            'model_name': model_name,
            'model_version': model_version,
        },
        {
            '$set': {
                'embedding': embedding,
                'dimensions': dimensions,
                'updated_at': now,
            },
            '$setOnInsert': {
                'created_at': now,
            },
        },
        upsert=True,
    )
    return get_cached_embedding(normalized_tag, model_name, model_version)
