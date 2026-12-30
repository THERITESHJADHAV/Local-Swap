"""MongoDB repository for swap_profiles collection."""
from pymongo import ASCENDING
from localswap.db import get_collection

COLLECTION_NAME = 'swap_profiles'
_indexes_ensured = False


def get_profiles_collection():
    """Return the swap_profiles collection with indexes ensured."""
    global _indexes_ensured
    col = get_collection(COLLECTION_NAME)
    if not _indexes_ensured:
        col.create_index([('user_id', ASCENDING)], unique=True, name='uniq_swap_profile_user_id')
        col.create_index([('status', ASCENDING)], name='idx_swap_profile_status')
        col.create_index([('teach_skills.normalized_tag', ASCENDING)], name='idx_teach_normalized_tag')
        col.create_index([('learn_skills.normalized_tag', ASCENDING)], name='idx_learn_normalized_tag')
        col.create_index([('city', ASCENDING), ('exchange_mode', ASCENDING)], name='idx_city_exchange_mode')
        _indexes_ensured = True
    return col


def get_profile_by_user_id(user_id):
    """Fetch a single swap_profile by user_id."""
    return get_profiles_collection().find_one({'user_id': str(user_id)})


def create_profile(profile_doc):
    """Insert a new swap_profile document."""
    col = get_profiles_collection()
    result = col.insert_one(profile_doc)
    profile_doc['_id'] = result.inserted_id
    return profile_doc


def update_profile_by_user_id(user_id, updates):
    """Update an existing swap_profile by user_id and return the updated doc."""
    col = get_profiles_collection()
    col.update_one({'user_id': str(user_id)}, {'$set': updates})
    return col.find_one({'user_id': str(user_id)})


def list_eligible_profiles():
    """Fetch all active swap_profiles with no active loop and at least 1 teach & 1 learn skill."""
    return list(get_profiles_collection().find({
        'status': 'active',
        'active_loop_id': None,
        'teach_skills.0': {'$exists': True},
        'learn_skills.0': {'$exists': True},
    }))
