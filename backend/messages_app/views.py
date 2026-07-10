"""
Conversations & Messages API views.
"""
from datetime import datetime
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


class ConversationListView(APIView):
    """GET /api/conversations/ - List all conversations."""

    def get(self, request):
        collection = get_collection('conversations')
        conversations = list(collection.find().sort('last_message_time', -1))
        return Response([serialize_doc(c) for c in conversations])


class MessageListView(APIView):
    """
    GET  /api/conversations/<id>/messages/ - List messages
    POST /api/conversations/<id>/messages/ - Send a new message
    """

    def get(self, request, conversation_id):
        collection = get_collection('messages')
        messages = list(
            collection.find({'conversation_id': conversation_id}).sort('timestamp', 1)
        )
        return Response([serialize_doc(m) for m in messages])

    def post(self, request, conversation_id):
        collection = get_collection('messages')
        conv_collection = get_collection('conversations')

        data = {
            'conversation_id': conversation_id,
            'sender_id': 'current_user',
            'content': request.data.get('content', ''),
            'timestamp': datetime.utcnow().isoformat(),
            'is_mine': True,
            'is_read': False,
        }

        result = collection.insert_one(data)
        data['_id'] = str(result.inserted_id)

        # Update conversation's last message
        conv_collection.update_one(
            {'_id': conversation_id},
            {'$set': {
                'last_message': data['content'],
                'last_message_time': data['timestamp'],
            }}
        )

        return Response(serialize_doc(data), status=status.HTTP_201_CREATED)
