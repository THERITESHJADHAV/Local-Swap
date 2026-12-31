"""
Authentication, authorization, and user serialization helpers for MongoDB.
"""
import secrets
from datetime import datetime, timedelta
from bson import ObjectId
from localswap.db import get_collection

TOKEN_TTL_DAYS = 7

PRIVATE_USER_FIELDS = {
    'password_hash',
    'email',
    'email_notifications',
    'automatic_rating_reminders',
    'show_exact_location',
    'is_current_user',
    'bookmarks',
}


def find_by_id(collection, doc_id):
    """Find a document by string _id or ObjectId."""
    if not doc_id:
        return None
    doc = collection.find_one({'_id': doc_id})
    if doc:
        return doc
    try:
        return collection.find_one({'_id': ObjectId(doc_id)})
    except Exception:
        return None


def id_filter(doc_id):
    """Build a MongoDB _id filter matching string or ObjectId."""
    try:
        return {'_id': {'$in': [doc_id, ObjectId(doc_id)]}}
    except Exception:
        return {'_id': doc_id}


def serialize_doc(doc):
    """Convert MongoDB document _id to string."""
    if not doc:
        return doc
    out = dict(doc)
    if '_id' in out:
        out['_id'] = str(out['_id'])
    return out


def sanitize_user(doc, include_private=False):
    """Return a JSON-safe user dict without password_hash or private fields."""
    if not doc:
        return None
    user = serialize_doc(doc)
    user.pop('password_hash', None)
    if not include_private:
        for field in PRIVATE_USER_FIELDS:
            user.pop(field, None)
        if doc.get('show_exact_location') is False:
            user.pop('location', None)
            user.pop('location_name', None)
    return user


def create_token(user_id):
    """Create and persist an authentication token for a user."""
    tokens = get_collection('auth_tokens')
    token = secrets.token_urlsafe(32)
    now = datetime.utcnow()
    tokens.insert_one({
        'token': token,
        'user_id': str(user_id),
        'created_at': now.isoformat(),
        'expires_at': (now + timedelta(days=TOKEN_TTL_DAYS)).isoformat(),
    })
    return token


def revoke_token(token):
    """Delete an authentication token."""
    if not token:
        return
    get_collection('auth_tokens').delete_one({'token': token})


def extract_bearer_token(request):
    """Extract Bearer token from Authorization header."""
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if auth_header.startswith('Bearer '):
        return auth_header[7:].strip()
    return None


def get_request_user(request):
    """Return the authenticated user document for the request, or None."""
    token = extract_bearer_token(request)
    if not token:
        return None

    token_doc = get_collection('auth_tokens').find_one({'token': token})
    if not token_doc:
        return None

    expires_at = token_doc.get('expires_at')
    if expires_at:
        try:
            exp_dt = datetime.fromisoformat(expires_at)
            if exp_dt.tzinfo is not None:
                exp_dt = exp_dt.replace(tzinfo=None)
            if exp_dt < datetime.utcnow():
                get_collection('auth_tokens').delete_one({'_id': token_doc['_id']})
                return None
        except Exception:
            return None

    user = find_by_id(get_collection('users'), token_doc.get('user_id'))
    return user


def create_notification(user_id, title, message, notif_type='info', link=''):
    """Insert a notification for a target user."""
    if not user_id:
        return
    get_collection('notifications').insert_one({
        'user_id': str(user_id),
        'title': title,
        'message': message,
        'type': notif_type,
        'link': link,
        'is_read': False,
        'created_at': datetime.utcnow().isoformat(),
    })
