"""
Users & Authentication API views.
All data is stored/retrieved from MongoDB via PyMongo.
"""
import re
from datetime import datetime
from django.contrib.auth.hashers import make_password, check_password
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from localswap.db import get_collection
from .auth import (
    find_by_id,
    serialize_doc,
    sanitize_user,
    create_token,
    revoke_token,
    extract_bearer_token,
    get_request_user,
)


def compute_user_stats(user_id):
    """Compute real-time exchange statistics for a user from MongoDB."""
    exchanges = get_collection('exchanges')
    uid = str(user_id)
    user_filter = {'$or': [{'offering_user': uid}, {'receiving_user': uid}]}

    total_exchanges = exchanges.count_documents(user_filter)
    active_exchanges = exchanges.count_documents({
        **user_filter,
        'status': {'$in': ['in_progress', 'scheduled']},
    })
    pending_exchanges = exchanges.count_documents({
        **user_filter,
        'status': 'pending',
    })
    completed_exchanges = exchanges.count_documents({
        **user_filter,
        'status': 'completed',
    })
    return {
        'total_exchanges': total_exchanges,
        'active_exchanges': active_exchanges,
        'pending_exchanges': pending_exchanges,
        'completed_exchanges': completed_exchanges,
    }


class RegisterView(APIView):
    """POST /api/auth/register/ - Register a new user account."""

    def post(self, request):
        data = request.data
        email = (data.get('email') or '').strip().lower()
        password = data.get('password') or ''
        first_name = (data.get('first_name') or '').strip()
        last_name = (data.get('last_name') or '').strip()
        display_name = (data.get('display_name') or f"{first_name} {last_name}").strip()

        if not display_name:
            return Response({'error': 'Name is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not email or not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
            return Response({'error': 'Valid email is required'}, status=status.HTTP_400_BAD_REQUEST)
        if len(password) < 6:
            return Response({'error': 'Password must be at least 6 characters'}, status=status.HTTP_400_BAD_REQUEST)

        users = get_collection('users')
        if users.find_one({'email': {'$regex': f'^{re.escape(email)}$', '$options': 'i'}}):
            return Response({'error': 'An account with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)

        skills_offering = data.get('skills_offering') or []
        skills_seeking = data.get('skills_seeking') or []
        if isinstance(skills_offering, str):
            skills_offering = [s.strip() for s in skills_offering.split(',') if s.strip()]
        if isinstance(skills_seeking, str):
            skills_seeking = [s.strip() for s in skills_seeking.split(',') if s.strip()]

        user_doc = {
            'display_name': display_name,
            'first_name': first_name or display_name.split(' ')[0],
            'last_name': last_name or ' '.join(display_name.split(' ')[1:]),
            'email': email,
            'password_hash': make_password(password),
            'avatar_url': data.get('avatar_url') or f'https://api.dicebear.com/7.x/avataaars/svg?seed={display_name.replace(" ", "")}',
            'level': 'Level 1 Barterer',
            'headline': 'Level 1 Barterer',
            'rating': 0,
            'total_swaps': 0,
            'barters_performed': 0,
            'followers': 0,
            'following': 0,
            'is_verified': False,
            'distance': 0,
            'skills_offering': skills_offering,
            'skills_seeking': skills_seeking,
            'bio': (data.get('bio') or '').strip(),
            'location_name': (data.get('location_name') or 'Local Community').strip(),
            'barter_radius': '10 km',
            'preferred_times': 'Weekends & Evenings',
            'show_exact_location': True,
            'email_notifications': True,
            'automatic_rating_reminders': True,
            'category_ids': data.get('category_ids') or [],
            'bookmarks': [],
            'created_at': datetime.utcnow().isoformat(),
        }

        result = users.insert_one(user_doc)
        user_doc['_id'] = result.inserted_id
        token = create_token(result.inserted_id)

        out = sanitize_user(user_doc, include_private=True)
        out.update(compute_user_stats(result.inserted_id))
        return Response({'token': token, 'user': out}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """POST /api/auth/login/ - Authenticate with email & password."""

    def post(self, request):
        email = (request.data.get('email') or '').strip().lower()
        password = request.data.get('password') or ''

        if not email or not password:
            return Response({'error': 'Email and password are required'}, status=status.HTTP_400_BAD_REQUEST)

        users = get_collection('users')
        user = users.find_one({'email': {'$regex': f'^{re.escape(email)}$', '$options': 'i'}})
        if not user or not user.get('password_hash') or not check_password(password, user['password_hash']):
            return Response({'error': 'Invalid email or password'}, status=status.HTTP_401_UNAUTHORIZED)

        token = create_token(user['_id'])
        out = sanitize_user(user, include_private=True)
        out.update(compute_user_stats(user['_id']))
        return Response({'token': token, 'user': out})


class LogoutView(APIView):
    """POST /api/auth/logout/ - Revoke current auth token."""

    def post(self, request):
        token = extract_bearer_token(request)
        revoke_token(token)
        return Response({'status': 'logged_out'})


class UserListView(APIView):
    """GET /api/users/ - List users with search, category, skill, level, location, and sort."""

    def get(self, request):
        collection = get_collection('users')
        current_user = get_request_user(request)
        current_bookmarks = set(current_user.get('bookmarks', [])) if current_user else set()

        query = {}
        conditions = []

        category = request.query_params.get('category')
        if category:
            conditions.append({'category_ids': category})

        search_q = (request.query_params.get('q') or '').strip()
        if search_q:
            regex = {'$regex': re.escape(search_q), '$options': 'i'}
            conditions.append({
                '$or': [
                    {'display_name': regex},
                    {'skills_offering': regex},
                    {'skills_seeking': regex},
                    {'bio': regex},
                    {'location_name': regex},
                ]
            })

        skill = (request.query_params.get('skill') or '').strip()
        if skill:
            skill_regex = {'$regex': re.escape(skill), '$options': 'i'}
            conditions.append({
                '$or': [
                    {'skills_offering': skill_regex},
                    {'skills_seeking': skill_regex},
                ]
            })

        level = (request.query_params.get('level') or '').strip()
        if level:
            conditions.append({'level': {'$regex': re.escape(level), '$options': 'i'}})

        location = (request.query_params.get('location') or '').strip()
        if location:
            conditions.append({'location_name': {'$regex': re.escape(location), '$options': 'i'}})

        bookmarked_only = request.query_params.get('bookmarked')
        if bookmarked_only == 'true' and current_user:
            from bson import ObjectId
            bookmark_ids = []
            for bid in current_bookmarks:
                bookmark_ids.append(bid)
                if ObjectId.is_valid(bid):
                    bookmark_ids.append(ObjectId(bid))
            conditions.append({'_id': {'$in': bookmark_ids}})

        if conditions:
            query = {'$and': conditions} if len(conditions) > 1 else conditions[0]

        sort_param = request.query_params.get('sort', '')
        cursor = collection.find(query)
        if sort_param == 'rating':
            cursor = cursor.sort('rating', -1)
        elif sort_param == 'distance':
            cursor = cursor.sort('distance', 1)
        elif sort_param == 'swaps':
            cursor = cursor.sort('total_swaps', -1)
        elif sort_param == 'name':
            cursor = cursor.sort('display_name', 1)

        users = []
        for u in cursor:
            sanitized = sanitize_user(u, include_private=False)
            sanitized['is_bookmarked'] = str(u['_id']) in current_bookmarks
            sanitized['is_self'] = bool(current_user and str(u['_id']) == str(current_user['_id']))
            users.append(sanitized)

        return Response(users)


class UserDetailView(APIView):
    """GET /api/users/<id>/ - Get single user public profile."""

    def get(self, request, user_id):
        collection = get_collection('users')
        current_user = get_request_user(request)

        if user_id == 'me':
            if not current_user:
                return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
            out = sanitize_user(current_user, include_private=True)
            out.update(compute_user_stats(current_user['_id']))
            out['is_self'] = True
            return Response(out)

        user = find_by_id(collection, user_id)
        if not user:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

        is_self = bool(current_user and str(user['_id']) == str(current_user['_id']))
        out = sanitize_user(user, include_private=is_self)
        out.update(compute_user_stats(user['_id']))
        out['is_self'] = is_self
        out['is_bookmarked'] = bool(
            current_user and str(user['_id']) in set(current_user.get('bookmarks', []))
        )

        reviews = list(
            get_collection('reviews')
            .find({'reviewed_user_id': str(user['_id'])})
            .sort('created_at', -1)
        )
        out['reviews'] = [serialize_doc(r) for r in reviews]
        return Response(out)


class UserBookmarkView(APIView):
    """POST /api/users/<id>/bookmark/ - Toggle bookmark on a user."""

    def post(self, request, user_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        target = find_by_id(get_collection('users'), user_id)
        if not target:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

        target_id = str(target['_id'])
        if target_id == str(current_user['_id']):
            return Response({'error': 'Cannot bookmark yourself'}, status=status.HTTP_400_BAD_REQUEST)

        bookmarks = list(current_user.get('bookmarks', []))
        if target_id in bookmarks:
            get_collection('users').update_one(
                {'_id': current_user['_id']},
                {'$pull': {'bookmarks': target_id}},
            )
            bookmarked = False
        else:
            get_collection('users').update_one(
                {'_id': current_user['_id']},
                {'$addToSet': {'bookmarks': target_id}},
            )
            bookmarked = True

        updated_user = get_collection('users').find_one({'_id': current_user['_id']}, {'bookmarks': 1})
        return Response({'is_bookmarked': bookmarked, 'bookmarks': (updated_user or {}).get('bookmarks', [])})


class CurrentUserView(APIView):
    """GET/PATCH /api/users/me/ - Get or update the authenticated user."""

    ALLOWED_UPDATE_FIELDS = {
        'first_name', 'last_name', 'display_name', 'headline', 'bio',
        'location_name', 'barter_radius', 'preferred_times', 'portfolio_link',
        'skills_offering', 'skills_seeking', 'show_exact_location',
        'email_notifications', 'automatic_rating_reminders', 'avatar_url',
        'category_ids',
    }

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        out = sanitize_user(user, include_private=True)
        out.update(compute_user_stats(user['_id']))
        return Response(out)

    def patch(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        update_data = {}
        for key, value in request.data.items():
            if key in self.ALLOWED_UPDATE_FIELDS:
                update_data[key] = value

        if 'first_name' in update_data and not str(update_data['first_name']).strip():
            return Response({'error': 'First name cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)
        if 'display_name' in update_data and not str(update_data['display_name']).strip():
            return Response({'error': 'Display name cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)

        if update_data:
            get_collection('users').update_one({'_id': user['_id']}, {'$set': update_data})
            user = get_collection('users').find_one({'_id': user['_id']})

        out = sanitize_user(user, include_private=True)
        out.update(compute_user_stats(user['_id']))
        return Response(out)


class CategoryListView(APIView):
    """GET /api/categories/ - List all skill categories."""

    def get(self, request):
        collection = get_collection('categories')
        categories = list(collection.find())
        return Response([serialize_doc(c) for c in categories])
