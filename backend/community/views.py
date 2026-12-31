"""
Community API views.
Serves posts, comments, likes, events, contributors, and image uploads from MongoDB.
"""
import os
import re
import uuid
from datetime import datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import status
from django.conf import settings
from localswap.db import get_collection
from users.auth import (
    find_by_id,
    serialize_doc,
    get_request_user,
    create_notification,
)


class CommunityPostListView(APIView):
    """GET /api/community/posts/ & POST /api/community/posts/"""

    def get(self, request):
        collection = get_collection('community_posts')
        current_user = get_request_user(request)
        uid = str(current_user['_id']) if current_user else None

        conditions = []
        post_type = request.query_params.get('type')
        if post_type and post_type != 'all':
            conditions.append({'post_type': post_type})

        user_id = request.query_params.get('user_id')
        if user_id:
            conditions.append({'author._id': user_id})

        search_q = (request.query_params.get('q') or '').strip()
        if search_q:
            regex = {'$regex': re.escape(search_q), '$options': 'i'}
            conditions.append({
                '$or': [
                    {'content': regex},
                    {'author.display_name': regex},
                ]
            })

        query = {'$and': conditions} if len(conditions) > 1 else (conditions[0] if conditions else {})
        sort_by = request.query_params.get('sort', 'recent')
        sort_field = ('likes_count', -1) if sort_by == 'popular' else ('created_at', -1)

        posts = list(collection.find(query).sort(*sort_field))
        out = []
        for p in posts:
            item = serialize_doc(p)
            liked_by = [str(x) for x in item.get('liked_by', [])]
            item['is_liked'] = bool(uid and uid in liked_by)
            item['is_owner'] = bool(uid and str(item.get('author', {}).get('_id')) == uid)
            out.append(item)
        return Response(out)

    def post(self, request):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        data = request.data
        content = (data.get('content') or '').strip()
        image_url = (data.get('image_url') or '').strip()
        if not content and not image_url:
            return Response({'error': 'Post content or image is required'}, status=status.HTTP_400_BAD_REQUEST)

        uid = str(current_user['_id'])
        post = {
            'author': {
                '_id': uid,
                'display_name': current_user.get('display_name', 'Anonymous'),
                'avatar_url': current_user.get('avatar_url', ''),
            },
            'post_type': data.get('post_type') or ('showcase' if image_url else 'discussion'),
            'content': content,
            'image_url': image_url,
            'liked_by': [],
            'likes_count': 0,
            'comments_count': 0,
            'time_display': 'Just now',
            'created_at': datetime.utcnow().isoformat(),
        }

        result = get_collection('community_posts').insert_one(post)
        post['_id'] = str(result.inserted_id)
        post['is_liked'] = False
        post['is_owner'] = True
        return Response(post, status=status.HTTP_201_CREATED)


class CommunityPostDetailView(APIView):
    """PATCH/DELETE /api/community/posts/<id>/"""

    def patch(self, request, post_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('community_posts')
        post = find_by_id(col, post_id)
        if not post:
            return Response({'error': 'Post not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        if str(post.get('author', {}).get('_id')) != uid:
            return Response({'error': 'You can only edit your own posts'}, status=status.HTTP_403_FORBIDDEN)

        content = (request.data.get('content') or '').strip()
        if not content:
            return Response({'error': 'Post content cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)

        updates = {'content': content, 'edited': True}
        if 'post_type' in request.data:
            updates['post_type'] = request.data['post_type']

        col.update_one({'_id': post['_id']}, {'$set': updates})
        updated = serialize_doc(col.find_one({'_id': post['_id']}))
        updated['is_owner'] = True
        updated['is_liked'] = uid in [str(x) for x in updated.get('liked_by', [])]
        return Response(updated)

    def delete(self, request, post_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('community_posts')
        post = find_by_id(col, post_id)
        if not post:
            return Response({'error': 'Post not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        if str(post.get('author', {}).get('_id')) != uid:
            return Response({'error': 'You can only delete your own posts'}, status=status.HTTP_403_FORBIDDEN)

        col.delete_one({'_id': post['_id']})
        get_collection('community_comments').delete_many({'post_id': str(post['_id'])})
        return Response({'status': 'deleted'})


class CommunityPostLikeView(APIView):
    """POST /api/community/posts/<id>/like/ - Toggle like on a post."""

    def post(self, request, post_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('community_posts')
        post = find_by_id(col, post_id)
        if not post:
            return Response({'error': 'Post not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        liked_by = [str(x) for x in post.get('liked_by', [])]
        base_likes = int(post.get('likes_count', 0))

        if uid in liked_by:
            liked_by.remove(uid)
            likes_count = max(0, base_likes - 1)
            is_liked = False
        else:
            liked_by.append(uid)
            likes_count = base_likes + 1
            is_liked = True
            author_id = str(post.get('author', {}).get('_id', ''))
            if author_id and author_id != uid:
                create_notification(
                    author_id,
                    'Post Liked',
                    f"{current_user.get('display_name')} liked your community post.",
                    notif_type='post_like',
                    link='/community',
                )

        col.update_one(
            {'_id': post['_id']},
            {'$set': {'liked_by': liked_by, 'likes_count': likes_count}},
        )
        return Response({'is_liked': is_liked, 'likes_count': likes_count})


class CommunityCommentListView(APIView):
    """GET/POST /api/community/posts/<id>/comments/"""

    def get(self, request, post_id):
        post = find_by_id(get_collection('community_posts'), post_id)
        if not post:
            return Response({'error': 'Post not found'}, status=status.HTTP_404_NOT_FOUND)

        current_user = get_request_user(request)
        uid = str(current_user['_id']) if current_user else None

        comments = list(
            get_collection('community_comments')
            .find({'post_id': str(post['_id'])})
            .sort('created_at', 1)
        )
        out = []
        for c in comments:
            item = serialize_doc(c)
            item['is_owner'] = bool(uid and str(item.get('author', {}).get('_id')) == uid)
            out.append(item)
        return Response(out)

    def post(self, request, post_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        posts_col = get_collection('community_posts')
        post = find_by_id(posts_col, post_id)
        if not post:
            return Response({'error': 'Post not found'}, status=status.HTTP_404_NOT_FOUND)

        content = (request.data.get('content') or '').strip()
        if not content:
            return Response({'error': 'Comment cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)

        uid = str(current_user['_id'])
        comment = {
            'post_id': str(post['_id']),
            'author': {
                '_id': uid,
                'display_name': current_user.get('display_name', 'Anonymous'),
                'avatar_url': current_user.get('avatar_url', ''),
            },
            'content': content,
            'created_at': datetime.utcnow().isoformat(),
        }
        res = get_collection('community_comments').insert_one(comment)
        comment['_id'] = str(res.inserted_id)
        comment['is_owner'] = True

        posts_col.update_one({'_id': post['_id']}, {'$inc': {'comments_count': 1}})

        author_id = str(post.get('author', {}).get('_id', ''))
        if author_id and author_id != uid:
            create_notification(
                author_id,
                'New Comment',
                f"{current_user.get('display_name')} commented on your post.",
                notif_type='post_comment',
                link='/community',
            )

        return Response(comment, status=status.HTTP_201_CREATED)


class CommunityCommentDetailView(APIView):
    """DELETE /api/community/comments/<comment_id>/"""

    def delete(self, request, comment_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('community_comments')
        comment = find_by_id(col, comment_id)
        if not comment:
            return Response({'error': 'Comment not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        if str(comment.get('author', {}).get('_id')) != uid:
            return Response({'error': 'You can only delete your own comments'}, status=status.HTTP_403_FORBIDDEN)

        deleted = col.delete_one({'_id': comment['_id']})
        if deleted.deleted_count == 1:
            post = find_by_id(get_collection('community_posts'), comment.get('post_id'))
            if post:
                get_collection('community_posts').update_one(
                    {'_id': post['_id'], 'comments_count': {'$gt': 0}},
                    {'$inc': {'comments_count': -1}},
                )
        return Response({'status': 'deleted'})


class CommunityEventListView(APIView):
    """GET /api/community/events/ - List upcoming community events."""

    def get(self, request):
        current_user = get_request_user(request)
        uid = str(current_user['_id']) if current_user else None
        collection = get_collection('community_events')
        events = list(collection.find().sort('event_date', 1))
        out = []
        for e in events:
            item = serialize_doc(e)
            attendees = [str(a) for a in item.get('attendees', [])]
            item['is_attending'] = bool(uid and uid in attendees)
            item['attendees_count'] = len(attendees)
            out.append(item)
        return Response(out)


class CommunityEventRsvpView(APIView):
    """POST /api/community/events/<id>/rsvp/ - Toggle RSVP on an event."""

    def post(self, request, event_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('community_events')
        event = find_by_id(col, event_id)
        if not event:
            return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        attendees = [str(a) for a in event.get('attendees', [])]
        if uid in attendees:
            attendees.remove(uid)
            is_attending = False
        else:
            attendees.append(uid)
            is_attending = True

        col.update_one({'_id': event['_id']}, {'$set': {'attendees': attendees}})
        return Response({'is_attending': is_attending, 'attendees_count': len(attendees)})


class TopContributorsView(APIView):
    """GET /api/community/contributors/ - List top community contributors."""

    def get(self, request):
        collection = get_collection('community_contributors')
        contributors = list(collection.find().sort('rank', 1))
        return Response([serialize_doc(c) for c in contributors])


class ImageUploadView(APIView):
    """POST /api/community/upload/ - Upload an image and return its URL."""
    parser_classes = [MultiPartParser, FormParser]
    ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

    def post(self, request):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        file = request.FILES.get('image')
        if not file:
            return Response({'error': 'No image provided'}, status=status.HTTP_400_BAD_REQUEST)

        if getattr(file, 'size', 0) > self.MAX_UPLOAD_BYTES:
            return Response({'error': 'Image must be 5 MB or smaller'}, status=status.HTTP_400_BAD_REQUEST)

        ext = os.path.splitext(file.name or '')[1].lower()
        if ext not in self.ALLOWED_EXTENSIONS:
            return Response(
                {'error': 'Unsupported image format. Allowed: jpg, jpeg, png, gif, webp'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        content_type = (getattr(file, 'content_type', '') or '').lower()
        if content_type and not content_type.startswith('image/'):
            return Response({'error': 'Invalid image content type'}, status=status.HTTP_400_BAD_REQUEST)

        filename = f"{uuid.uuid4().hex}{ext}"

        upload_dir = os.path.join(settings.MEDIA_ROOT, 'community')
        os.makedirs(upload_dir, exist_ok=True)

        filepath = os.path.join(upload_dir, filename)
        with open(filepath, 'wb') as f:
            for chunk in file.chunks():
                f.write(chunk)

        image_url = f"{settings.MEDIA_URL}community/{filename}"
        return Response({'image_url': image_url}, status=status.HTTP_201_CREATED)
