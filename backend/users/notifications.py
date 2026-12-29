"""
Notifications API views.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from localswap.db import get_collection
from .auth import get_request_user, serialize_doc, id_filter


class NotificationListView(APIView):
    """GET /api/notifications/ - List current user's notifications."""

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        user_id = str(user['_id'])
        col = get_collection('notifications')
        items = list(col.find({'user_id': user_id}).sort('created_at', -1).limit(30))
        unread_count = col.count_documents({'user_id': user_id, 'is_read': False})

        return Response({
            'notifications': [serialize_doc(n) for n in items],
            'unread_count': unread_count,
        })


class NotificationReadView(APIView):
    """PATCH /api/notifications/<id>/read/ - Mark a notification as read."""

    def patch(self, request, notification_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        user_id = str(user['_id'])
        col = get_collection('notifications')
        filt = id_filter(notification_id)
        filt['user_id'] = user_id
        result = col.update_one(filt, {'$set': {'is_read': True}})
        if result.matched_count == 0:
            return Response({'error': 'Notification not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'status': 'ok'})


class NotificationReadAllView(APIView):
    """POST /api/notifications/read-all/ - Mark all notifications as read."""

    def post(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        user_id = str(user['_id'])
        get_collection('notifications').update_many(
            {'user_id': user_id, 'is_read': False},
            {'$set': {'is_read': True}}
        )
        return Response({'status': 'ok'})
