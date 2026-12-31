"""
Conversations & Messages API views.
Participant-scoped messaging persisted in MongoDB.
"""
from datetime import datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from localswap.db import get_collection
from users.auth import (
    find_by_id,
    serialize_doc,
    get_request_user,
    create_notification,
)


def _is_participant(conv, user_id):
    """Check if user_id participates in conv (supports legacy seeded convs for user_maria)."""
    participants = conv.get('participants')
    if participants is not None:
        return str(user_id) in [str(p) for p in participants]
    return str(user_id) == 'user_maria'


def _enrich_conversation(conv, current_user_id):
    """Attach live other_user and per-user unread_count."""
    out = serialize_doc(conv)
    uid = str(current_user_id)
    users_col = get_collection('users')

    participants = out.get('participants')
    if participants:
        other_ids = [str(p) for p in participants if str(p) != uid]
        other_id = other_ids[0] if other_ids else uid
        other = find_by_id(users_col, other_id)
        if other:
            out['other_user'] = {
                '_id': str(other['_id']),
                'display_name': other.get('display_name', 'User'),
                'avatar_url': other.get('avatar_url', ''),
            }
    elif out.get('other_user', {}).get('display_name'):
        # Legacy seeded conversation: match user by display_name to populate _id
        matched = users_col.find_one({'display_name': out['other_user']['display_name']})
        if matched:
            out['other_user']['_id'] = str(matched['_id'])

    unread_by = out.get('unread_by')
    if isinstance(unread_by, dict):
        out['unread_count'] = int(unread_by.get(uid, 0))
    return out


class ConversationListView(APIView):
    """GET /api/conversations/ & POST /api/conversations/"""

    def get(self, request):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        uid = str(current_user['_id'])
        col = get_collection('conversations')

        # Match conversations where user is in participants, or legacy seeded convs for user_maria
        if uid == 'user_maria':
            query = {'$or': [{'participants': uid}, {'participants': {'$exists': False}}]}
        else:
            query = {'participants': uid}

        convs = list(col.find(query).sort('last_message_time', -1))
        return Response([_enrich_conversation(c, uid) for c in convs])

    def post(self, request):
        """Start or retrieve an existing 1-on-1 conversation with recipient_id."""
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        uid = str(current_user['_id'])
        recipient_id = str(request.data.get('recipient_id') or '').strip()
        if not recipient_id:
            return Response({'error': 'recipient_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        if recipient_id == uid:
            return Response({'error': 'Cannot start a conversation with yourself'}, status=status.HTTP_400_BAD_REQUEST)

        recipient = find_by_id(get_collection('users'), recipient_id)
        if not recipient:
            return Response({'error': 'Recipient not found'}, status=status.HTTP_404_NOT_FOUND)

        col = get_collection('conversations')
        participants = sorted([uid, recipient_id])
        existing = col.find_one({'participants': participants})
        if existing:
            return Response(_enrich_conversation(existing, uid))

        now_iso = datetime.utcnow().isoformat()
        conv_doc = {
            'participants': participants,
            'exchange_summary': (request.data.get('exchange_summary') or 'Direct conversation').strip(),
            'last_message': '',
            'last_message_time': now_iso,
            'last_message_time_display': 'Just now',
            'unread_by': {uid: 0, recipient_id: 0},
        }
        res = col.insert_one(conv_doc)
        conv_doc['_id'] = res.inserted_id
        return Response(_enrich_conversation(conv_doc, uid), status=status.HTTP_201_CREATED)


class MessageListView(APIView):
    """
    GET  /api/conversations/<id>/messages/ - List messages & mark as read
    POST /api/conversations/<id>/messages/ - Send a new message
    """

    def get(self, request, conversation_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        uid = str(current_user['_id'])
        conv_col = get_collection('conversations')
        conv = find_by_id(conv_col, conversation_id)
        if not conv:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_participant(conv, uid):
            return Response({'error': 'Not authorized to access this conversation'}, status=status.HTTP_403_FORBIDDEN)

        msg_col = get_collection('messages')
        messages = list(msg_col.find({'conversation_id': str(conv['_id'])}).sort('timestamp', 1))

        # Mark incoming messages as read & reset unread counter
        msg_col.update_many(
            {'conversation_id': str(conv['_id']), 'sender_id': {'$ne': uid}, 'is_read': False},
            {'$set': {'is_read': True}},
        )
        conv_col.update_one(
            {'_id': conv['_id']},
            {'$set': {f'unread_by.{uid}': 0, 'unread_count': 0}},
        )

        out = []
        for m in messages:
            item = serialize_doc(m)
            sender = item.get('sender_id')
            item['is_mine'] = (sender == uid) or (uid == 'user_maria' and sender == 'current_user')
            out.append(item)
        return Response(out)

    def post(self, request, conversation_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        uid = str(current_user['_id'])
        conv_col = get_collection('conversations')
        conv = find_by_id(conv_col, conversation_id)
        if not conv:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        if not _is_participant(conv, uid):
            return Response({'error': 'Not authorized to send messages here'}, status=status.HTTP_403_FORBIDDEN)

        content = (request.data.get('content') or '').strip()
        attachment_url = (request.data.get('attachment_url') or '').strip()
        attachment_name = (request.data.get('attachment_name') or '').strip()

        if not content and not attachment_url:
            return Response({'error': 'Message content cannot be empty'}, status=status.HTTP_400_BAD_REQUEST)

        now_iso = datetime.utcnow().isoformat()
        msg_doc = {
            'conversation_id': str(conv['_id']),
            'sender_id': uid,
            'content': content,
            'attachment_url': attachment_url,
            'attachment_name': attachment_name,
            'timestamp': now_iso,
            'is_read': False,
        }
        res = get_collection('messages').insert_one(msg_doc)
        msg_doc['_id'] = str(res.inserted_id)
        msg_doc['is_mine'] = True

        preview = content or f"📎 {attachment_name or 'Attachment'}"
        update_fields = {
            'last_message': preview,
            'last_message_time': now_iso,
            'last_message_time_display': 'Just now',
        }
        inc_fields = {}
        participants = conv.get('participants') or []
        for p in participants:
            if str(p) != uid:
                inc_fields[f'unread_by.{p}'] = 1
                create_notification(
                    str(p),
                    'New Message',
                    f"{current_user.get('display_name')}: {preview[:60]}",
                    notif_type='message',
                    link='/messages',
                )

        update_op = {'$set': update_fields}
        if inc_fields:
            update_op['$inc'] = inc_fields
        conv_col.update_one({'_id': conv['_id']}, update_op)

        return Response(msg_doc, status=status.HTTP_201_CREATED)


class MessageDetailView(APIView):
    """DELETE /api/conversations/<conv_id>/messages/<msg_id>/ - Delete own message."""

    def delete(self, request, conversation_id, msg_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        uid = str(current_user['_id'])
        msg_col = get_collection('messages')
        msg = find_by_id(msg_col, msg_id)
        if not msg or str(msg.get('conversation_id')) != str(conversation_id):
            return Response({'error': 'Message not found'}, status=status.HTTP_404_NOT_FOUND)

        sender = msg.get('sender_id')
        if sender != uid and not (uid == 'user_maria' and sender == 'current_user'):
            return Response({'error': 'You can only delete your own messages'}, status=status.HTTP_403_FORBIDDEN)

        msg_col.delete_one({'_id': msg['_id']})
        latest = msg_col.find_one(
            {'conversation_id': str(conversation_id)},
            sort=[('created_at', -1)],
        )
        conv_col = get_collection('conversations')
        if latest:
            conv_col.update_one(
                {'_id': msg.get('conversation_id')} if not isinstance(msg.get('conversation_id'), str) else {'_id': find_by_id(conv_col, str(conversation_id))['_id']},
                {'$set': {
                    'last_message': latest.get('text') or ('Sent an attachment' if latest.get('file_url') else ''),
                    'last_message_time': latest.get('created_at', ''),
                    'last_message_time_display': latest.get('time_display', 'Just now'),
                }},
            ) if find_by_id(conv_col, str(conversation_id)) else None
        else:
            conv = find_by_id(conv_col, str(conversation_id))
            if conv:
                conv_col.update_one(
                    {'_id': conv['_id']},
                    {'$set': {'last_message': '', 'last_message_time': '', 'last_message_time_display': ''}},
                )
        return Response({'status': 'deleted'})
