"""
Community API views.
Serves posts, events, and top contributors from MongoDB.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from bson import ObjectId
from localswap.db import get_collection
from datetime import datetime


def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable dict."""
    if doc and '_id' in doc:
        doc['_id'] = str(doc['_id'])
    return doc


class CommunityPostListView(APIView):
    """GET /api/community/posts/ - List community posts, optionally filtered by type."""

    def get(self, request):
        collection = get_collection('community_posts')
        query = {}

        post_type = request.query_params.get('type')
        if post_type and post_type != 'all':
            query['post_type'] = post_type

        posts = list(collection.find(query).sort('created_at', -1))
        return Response([serialize_doc(p) for p in posts])

    def post(self, request):
        """POST /api/community/posts/ - Create a new community post."""
        collection = get_collection('community_posts')
        data = request.data

        post = {
            'author': {
                'display_name': data.get('author_name', 'Anonymous'),
                'avatar_url': data.get('author_avatar', ''),
            },
            'post_type': data.get('post_type', 'discussion'),
            'content': data.get('content', ''),
            'image_url': data.get('image_url', ''),
            'likes_count': 0,
            'comments_count': 0,
            'time_display': 'Just now',
            'created_at': datetime.utcnow().isoformat(),
        }

        result = collection.insert_one(post)
        post['_id'] = str(result.inserted_id)
        return Response(post, status=status.HTTP_201_CREATED)


class CommunityEventListView(APIView):
    """GET /api/community/events/ - List upcoming community events."""

    def get(self, request):
        collection = get_collection('community_events')
        events = list(collection.find().sort('event_date', 1))
        return Response([serialize_doc(e) for e in events])


class TopContributorsView(APIView):
    """GET /api/community/contributors/ - List top community contributors."""

    def get(self, request):
        collection = get_collection('community_contributors')
        contributors = list(collection.find().sort('rank', 1))
        return Response([serialize_doc(c) for c in contributors])
