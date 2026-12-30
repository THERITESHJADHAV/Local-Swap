"""MongoDB repository for loop_proposals and swap_events collections."""
from pymongo import ASCENDING, DESCENDING
from localswap.db import get_collection
from ..validators import validate_loop_proposal_schema, validate_swap_event_schema

PROPOSALS_COLLECTION = 'loop_proposals'
EVENTS_COLLECTION = 'swap_events'
_indexes_ensured = False


def _ensure_indexes():
    global _indexes_ensured
    if _indexes_ensured:
        return
    proposals = get_collection(PROPOSALS_COLLECTION)
    proposals.create_index([('loop_id', ASCENDING)], unique=True, sparse=True, name='uniq_proposal_loop_id')
    proposals.create_index([('state', ASCENDING)], name='idx_proposal_state')
    proposals.create_index([('members.user_id', ASCENDING)], name='idx_proposal_member_user_id')
    proposals.create_index([('expires_at', ASCENDING)], name='idx_proposal_expires_at')

    events = get_collection(EVENTS_COLLECTION)
    events.create_index([('event_id', ASCENDING)], unique=True, name='uniq_swap_event_id')
    events.create_index([('loop_id', ASCENDING)], name='idx_swap_event_loop_id')
    events.create_index([('user_id', ASCENDING)], name='idx_swap_event_user_id')
    events.create_index([('timestamp', DESCENDING)], name='idx_swap_event_timestamp')
    _indexes_ensured = True


def get_proposals_collection():
    _ensure_indexes()
    return get_collection(PROPOSALS_COLLECTION)


def get_events_collection():
    _ensure_indexes()
    return get_collection(EVENTS_COLLECTION)


def list_proposals_for_user(user_id, cycle_lengths=None):
    """Return any real loop_proposals where the user is a member."""
    col = get_proposals_collection()
    query = {'members.user_id': str(user_id)}
    if cycle_lengths:
        query['cycle_length'] = {'$in': [int(c) for c in cycle_lengths]}
    return list(col.find(query).sort('composite_score', -1))


def get_proposal_by_loop_id(loop_id):
    """Fetch a single loop proposal by deterministic loop_id."""
    return get_proposals_collection().find_one({'loop_id': str(loop_id)})


def upsert_loop_candidate(candidate_doc):
    """
    Idempotently store or update a loop candidate (2-to-5 person) by loop_id.
    Never overwrites pending, accepted, locked, rejected, expired, or invalidated proposals.
    Preserves created_at and expires_at on existing proposed candidates.
    """
    validate_loop_proposal_schema(candidate_doc)
    col = get_proposals_collection()
    loop_id = candidate_doc['loop_id']
    existing = col.find_one({'loop_id': loop_id})
    if existing and existing.get('state') in (
        'pending', 'accepted', 'locked', 'rejected', 'expired', 'invalidated'
    ):
        return existing

    to_set = {
        k: v for k, v in candidate_doc.items()
        if k not in ('created_at', 'expires_at')
    }
    col.update_one(
        {'loop_id': loop_id},
        {
            '$set': to_set,
            '$setOnInsert': {
                'created_at': candidate_doc['created_at'],
                'expires_at': candidate_doc['expires_at'],
            },
        },
        upsert=True,
    )
    return col.find_one({'loop_id': loop_id})


def upsert_two_person_candidate(candidate_doc):
    """Backward-compatible alias for upsert_loop_candidate."""
    return upsert_loop_candidate(candidate_doc)


def invalidate_stale_candidates(user_id, valid_loop_ids, cycle_lengths=None):
    """Remove stale 'proposed' candidates for user_id not in valid_loop_ids."""
    query = {
        'state': 'proposed',
        'participant_ids': str(user_id),
        'loop_id': {'$nin': list(valid_loop_ids)},
    }
    if cycle_lengths:
        query['cycle_length'] = {'$in': [int(c) for c in cycle_lengths]}
    return get_proposals_collection().delete_many(query).deleted_count


def invalidate_stale_two_person_candidates(user_id, valid_loop_ids):
    """Backward-compatible helper for invalidating stale two-person candidates."""
    return invalidate_stale_candidates(user_id, valid_loop_ids, cycle_lengths=[2])


def insert_proposal(proposal_doc):
    """Validate and insert a loop proposal document."""
    validate_loop_proposal_schema(proposal_doc)
    col = get_proposals_collection()
    res = col.insert_one(proposal_doc)
    proposal_doc['_id'] = res.inserted_id
    return proposal_doc


def record_swap_event(event_doc):
    """Validate and insert a swap event document."""
    validate_swap_event_schema(event_doc)
    col = get_events_collection()
    res = col.insert_one(event_doc)
    event_doc['_id'] = res.inserted_id
    return event_doc
