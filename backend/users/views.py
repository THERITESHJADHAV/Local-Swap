"""
Users API views.
All data is stored/retrieved from MongoDB via PyMongo.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from bson import ObjectId
from localswap.db import get_collection


def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable dict."""
    if doc and '_id' in doc:
        doc['_id'] = str(doc['_id'])
    return doc


class UserListView(APIView):
    """GET /api/users/ - List users with optional category filter."""

    def get(self, request):
        collection = get_collection('users')
        query = {}

        # Filter by category if provided
        category = request.query_params.get('category')
        if category:
            query['category_ids'] = category

        users = list(collection.find(query))
        return Response([serialize_doc(u) for u in users])


class UserDetailView(APIView):
    """GET /api/users/<id>/ - Get single user profile."""

    def get(self, request, user_id):
        collection = get_collection('users')
        try:
            user = collection.find_one({'_id': ObjectId(user_id)})
        except Exception:
            user = collection.find_one({'_id': user_id})

        if not user:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(serialize_doc(user))


class CurrentUserView(APIView):
    """GET /api/users/me/ - Get the current logged-in user (demo: Maria Garcia)."""

    def get(self, request):
        collection = get_collection('users')
        # In demo mode, return the first user marked as current
        user = collection.find_one({'is_current_user': True})
        if not user:
            # Fallback: return first user
            user = collection.find_one()
        if not user:
            return Response({'error': 'No users found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(serialize_doc(user))


class CategoryListView(APIView):
    """GET /api/categories/ - List all skill categories."""

    def get(self, request):
        collection = get_collection('categories')
        categories = list(collection.find())
        return Response([serialize_doc(c) for c in categories])
