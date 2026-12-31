"""MongoDB repository for loop_exchanges and loop_disputes collections."""
from pymongo import ASCENDING, DESCENDING
from localswap.db import get_collection

EXCHANGES_COLLECTION = 'loop_exchanges'
DISPUTES_COLLECTION = 'loop_disputes'
_indexes_ensured = False


def _ensure_indexes():
    global _indexes_ensured
    if _indexes_ensured:
        return
    exchanges = get_collection(EXCHANGES_COLLECTION)
    exchanges.create_index([('exchange_id', ASCENDING)], unique=True, name='uniq_loop_exchange_id')
    exchanges.create_index([('proposal_id', ASCENDING)], unique=True, name='uniq_loop_exchange_proposal_id')
    exchanges.create_index([('participant_ids', ASCENDING)], name='idx_loop_exchange_participants')
    exchanges.create_index([('status', ASCENDING)], name='idx_loop_exchange_status')
    exchanges.create_index([('created_at', DESCENDING)], name='idx_loop_exchange_created')

    disputes = get_collection(DISPUTES_COLLECTION)
    disputes.create_index([('dispute_id', ASCENDING)], unique=True, name='uniq_loop_dispute_id')
    disputes.create_index([('exchange_id', ASCENDING)], name='idx_loop_dispute_exchange_id')
    _indexes_ensured = True


def get_exchanges_collection():
    _ensure_indexes()
    return get_collection(EXCHANGES_COLLECTION)


def get_disputes_collection():
    _ensure_indexes()
    return get_collection(DISPUTES_COLLECTION)


def get_by_exchange_id(exchange_id):
    return get_exchanges_collection().find_one({'exchange_id': str(exchange_id)})


def get_by_proposal_id(proposal_id):
    return get_exchanges_collection().find_one({'proposal_id': str(proposal_id)})


def list_for_user(user_id, statuses=None):
    query = {'participant_ids': str(user_id)}
    if statuses:
        query['status'] = {'$in': list(statuses)}
    return list(get_exchanges_collection().find(query).sort('created_at', -1))


def list_disputes_for_exchange(exchange_id):
    return list(get_disputes_collection().find({'exchange_id': str(exchange_id)}).sort('created_at', -1))
