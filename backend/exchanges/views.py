"""
Exchanges API views.
Handles full skill-exchange lifecycle, appointments, and reviews in MongoDB.
"""
import re
from datetime import datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from localswap.db import get_collection
from users.auth import (
    find_by_id,
    id_filter,
    serialize_doc,
    get_request_user,
    create_notification,
)

VALID_STATUS_DISPLAY = {
    'pending': 'Pending',
    'in_progress': 'In progress',
    'scheduled': 'Scheduled',
    'completed': 'Completed',
    'rejected': 'Rejected',
    'cancelled': 'Cancelled',
}


def enrich_exchange(ex, current_user_id=None):
    """Attach live other_user info and incoming/outgoing flags."""
    out = serialize_doc(ex)
    users_col = get_collection('users')
    offering_id = str(out.get('offering_user', ''))
    receiving_id = str(out.get('receiving_user', ''))

    if current_user_id:
        uid = str(current_user_id)
        other_id = receiving_id if offering_id == uid else offering_id
        out['is_incoming'] = receiving_id == uid
        out['is_outgoing'] = offering_id == uid
    else:
        other_id = offering_id

    other = find_by_id(users_col, other_id)
    if other:
        out['other_user'] = {
            '_id': str(other['_id']),
            'display_name': other.get('display_name', 'User'),
            'avatar_url': other.get('avatar_url', ''),
            'location_name': other.get('location_name', ''),
        }
    return out


class ExchangeListView(APIView):
    """GET /api/exchanges/ & POST /api/exchanges/"""

    def get(self, request):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        collection = get_collection('exchanges')
        uid = str(current_user['_id'])
        query = {
            '$or': [
                {'offering_user': uid},
                {'receiving_user': uid},
            ]
        }

        status_filter = request.query_params.get('status')
        if status_filter and status_filter != 'all':
            query['status'] = status_filter

        exchanges = list(collection.find(query).sort('created_at', -1))
        return Response([enrich_exchange(e, uid) for e in exchanges])

    def post(self, request):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        data = request.data
        uid = str(current_user['_id'])
        receiving_user_id = str(data.get('receiving_user') or '').strip()
        offering_skill = (data.get('offering_skill') or '').strip()
        receiving_skill = (data.get('receiving_skill') or '').strip()

        if not receiving_user_id:
            return Response({'error': 'Recipient user is required'}, status=status.HTTP_400_BAD_REQUEST)
        if receiving_user_id == uid:
            return Response({'error': 'You cannot propose an exchange with yourself'}, status=status.HTTP_400_BAD_REQUEST)
        if not offering_skill or not receiving_skill:
            return Response({'error': 'Both offered and requested skills are required'}, status=status.HTTP_400_BAD_REQUEST)

        recipient = find_by_id(get_collection('users'), receiving_user_id)
        if not recipient:
            return Response({'error': 'Recipient user not found'}, status=status.HTTP_404_NOT_FOUND)

        try:
            exchange_count = int(data.get('exchange_count') or 1)
        except (TypeError, ValueError):
            return Response({'error': 'Invalid exchange_count'}, status=status.HTTP_400_BAD_REQUEST)
        if exchange_count < 1:
            return Response({'error': 'exchange_count must be at least 1'}, status=status.HTTP_400_BAD_REQUEST)

        exchanges = get_collection('exchanges')
        # Prevent duplicate active/pending exchange between same users with same skills
        duplicate = exchanges.find_one({
            '$or': [
                {'offering_user': uid, 'receiving_user': receiving_user_id},
                {'offering_user': receiving_user_id, 'receiving_user': uid},
            ],
            'status': {'$in': ['pending', 'in_progress', 'scheduled']},
            'offering_skill': {'$regex': f'^{re.escape(offering_skill)}$', '$options': 'i'},
            'receiving_skill': {'$regex': f'^{re.escape(receiving_skill)}$', '$options': 'i'},
        })
        if duplicate:
            return Response(
                {'error': 'An active or pending exchange with these skills already exists between you'},
                status=status.HTTP_409_CONFLICT,
            )

        # Find or create conversation between the two users
        conv_col = get_collection('conversations')
        participants = sorted([uid, receiving_user_id])
        conv = conv_col.find_one({'participants': participants})
        now_iso = datetime.utcnow().isoformat()

        if not conv:
            conv_doc = {
                'participants': participants,
                'exchange_summary': f"Trading {offering_skill} for {receiving_skill}",
                'last_message': f"Proposed swap: {offering_skill} for {receiving_skill}",
                'last_message_time': now_iso,
                'last_message_time_display': 'Just now',
                'unread_by': {receiving_user_id: 1, uid: 0},
            }
            conv_res = conv_col.insert_one(conv_doc)
            conv_id = str(conv_res.inserted_id)
        else:
            conv_id = str(conv['_id'])
            conv_col.update_one(
                {'_id': conv['_id']},
                {
                    '$set': {
                        'last_message': f"Proposed swap: {offering_skill} for {receiving_skill}",
                        'last_message_time': now_iso,
                        'last_message_time_display': 'Just now',
                    },
                    '$inc': {f'unread_by.{receiving_user_id}': 1},
                },
            )

        exchange_doc = {
            'status': 'pending',
            'status_display': 'Pending',
            'status_class': 'awaiting',
            'status_label': f'Pending response from {recipient.get("display_name", "user")}',
            'offering_user': uid,
            'offering_user_name': current_user.get('display_name', 'User'),
            'offering_skill': offering_skill,
            'offering_detail': (data.get('offering_detail') or offering_skill).strip(),
            'receiving_user': receiving_user_id,
            'receiving_user_name': recipient.get('display_name', 'User'),
            'receiving_skill': receiving_skill,
            'exchange_count': exchange_count,
            'estimated_value': (data.get('estimated_value') or '1 hour').strip(),
            'skill_level': (data.get('skill_level') or 'Intermediate').strip(),
            'notes': (data.get('notes') or '').strip(),
            'conversation_id': conv_id,
            'time_display': 'Just now',
            'appointments': [],
            'shared_files': [],
            'reviews': [],
            'created_at': now_iso,
        }

        result = exchanges.insert_one(exchange_doc)
        exchange_doc['_id'] = result.inserted_id

        # Send initial message into the conversation
        get_collection('messages').insert_one({
            'conversation_id': conv_id,
            'sender_id': uid,
            'content': (
                f"Hi {recipient.get('display_name', '')}! I'd love to swap {offering_skill} "
                f"for {receiving_skill}." + (f" Note: {exchange_doc['notes']}" if exchange_doc['notes'] else '')
            ),
            'timestamp': now_iso,
            'is_read': False,
        })

        create_notification(
            receiving_user_id,
            'New Exchange Request',
            f"{current_user.get('display_name')} proposed swapping {offering_skill} for {receiving_skill}.",
            notif_type='exchange_request',
            link='/exchanges',
        )

        return Response(enrich_exchange(exchange_doc, uid), status=status.HTTP_201_CREATED)


class ExchangeDetailView(APIView):
    """GET/PATCH /api/exchanges/<id>/"""

    def get(self, request, exchange_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange = find_by_id(get_collection('exchanges'), exchange_id)
        if not exchange:
            return Response({'error': 'Exchange not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        if uid not in {str(exchange.get('offering_user')), str(exchange.get('receiving_user'))}:
            return Response({'error': 'Not authorized to view this exchange'}, status=status.HTTP_403_FORBIDDEN)

        return Response(enrich_exchange(exchange, uid))

    def patch(self, request, exchange_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('exchanges')
        exchange = find_by_id(col, exchange_id)
        if not exchange:
            return Response({'error': 'Exchange not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        offering_id = str(exchange.get('offering_user'))
        receiving_id = str(exchange.get('receiving_user'))
        if uid not in {offering_id, receiving_id}:
            return Response({'error': 'Not authorized to modify this exchange'}, status=status.HTTP_403_FORBIDDEN)

        other_id = receiving_id if uid == offering_id else offering_id
        current_status = exchange.get('status', 'pending')
        action = request.data.get('action')
        updates = {}

        if action == 'accept':
            if uid != receiving_id:
                return Response({'error': 'Only the recipient can accept a request'}, status=status.HTTP_403_FORBIDDEN)
            if current_status != 'pending':
                return Response({'error': 'Only pending requests can be accepted'}, status=status.HTTP_400_BAD_REQUEST)
            updates = {
                'status': 'in_progress',
                'status_display': 'In progress',
                'status_class': 'scheduling',
                'status_label': 'Active · Ready to schedule',
            }
            create_notification(
                other_id,
                'Exchange Accepted',
                f"{current_user.get('display_name')} accepted your swap ({exchange.get('offering_skill')} ⇄ {exchange.get('receiving_skill')}).",
                notif_type='exchange_accepted',
                link='/exchanges',
            )

        elif action == 'reject':
            if uid != receiving_id:
                return Response({'error': 'Only the recipient can reject a request'}, status=status.HTTP_403_FORBIDDEN)
            if current_status != 'pending':
                return Response({'error': 'Only pending requests can be rejected'}, status=status.HTTP_400_BAD_REQUEST)
            updates = {
                'status': 'rejected',
                'status_display': 'Rejected',
                'status_class': 'awaiting',
                'status_label': 'Request declined',
            }
            create_notification(
                other_id,
                'Exchange Declined',
                f"{current_user.get('display_name')} declined your swap request.",
                notif_type='exchange_rejected',
                link='/exchanges',
            )

        elif action == 'cancel':
            if current_status not in {'pending', 'in_progress', 'scheduled'}:
                return Response({'error': 'This exchange cannot be cancelled'}, status=status.HTTP_400_BAD_REQUEST)
            updates = {
                'status': 'cancelled',
                'status_display': 'Cancelled',
                'status_class': 'awaiting',
                'status_label': 'Exchange cancelled',
            }
            create_notification(
                other_id,
                'Exchange Cancelled',
                f"{current_user.get('display_name')} cancelled the swap ({exchange.get('offering_skill')} ⇄ {exchange.get('receiving_skill')}).",
                notif_type='exchange_cancelled',
                link='/exchanges',
            )

        elif action == 'complete':
            if current_status not in {'in_progress', 'scheduled'}:
                return Response({'error': 'Only active or scheduled exchanges can be completed'}, status=status.HTTP_400_BAD_REQUEST)
            updates = {
                'status': 'completed',
                'status_display': 'Completed',
                'status_class': 'completed',
                'status_label': 'Completed',
                'completed_at': datetime.utcnow().isoformat(),
            }
            res = col.update_one({'_id': exchange['_id'], 'status': current_status}, {'$set': updates})
            if res.modified_count != 1:
                return Response({'error': 'Exchange state changed concurrently'}, status=status.HTTP_409_CONFLICT)
            users_col = get_collection('users')
            for pid in (offering_id, receiving_id):
                users_col.update_one(
                    id_filter(pid),
                    {'$inc': {'total_swaps': 1, 'barters_performed': 1}},
                )
            create_notification(
                other_id,
                'Exchange Completed',
                f"{current_user.get('display_name')} marked your swap as completed. Leave a review!",
                notif_type='exchange_completed',
                link='/exchanges',
            )
            updated = col.find_one({'_id': exchange['_id']})
            return Response(enrich_exchange(updated, uid))

        elif action == 'schedule':
            if current_status not in {'in_progress', 'scheduled'}:
                return Response({'error': 'Cannot schedule an inactive exchange'}, status=status.HTTP_400_BAD_REQUEST)
            apt = {
                'date': (request.data.get('date') or '').strip(),
                'time': (request.data.get('time') or '').strip(),
                'description': (request.data.get('description') or 'Skill swap session').strip(),
                'confirmed_by': [uid],
            }
            if not apt['date'] or not apt['time']:
                return Response({'error': 'Date and time are required'}, status=status.HTTP_400_BAD_REQUEST)
            appointments = list(exchange.get('appointments', []))
            appointments.append(apt)
            updates = {
                'appointments': appointments,
                'status': 'scheduled',
                'status_display': 'Scheduled',
                'status_class': 'next-session',
                'status_label': f"Next session {apt['date']} · {apt['time']}",
            }
            create_notification(
                other_id,
                'Session Scheduled',
                f"{current_user.get('display_name')} scheduled a session for {apt['date']} at {apt['time']}.",
                notif_type='exchange_scheduled',
                link='/exchanges',
            )

        elif action == 'confirm_appointment':
            if current_status not in {'in_progress', 'scheduled'}:
                return Response({'error': 'Cannot confirm appointment on an inactive exchange'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                idx = int(request.data.get('appointment_index', 0))
            except (TypeError, ValueError):
                return Response({'error': 'Invalid appointment_index'}, status=status.HTTP_400_BAD_REQUEST)
            appointments = list(exchange.get('appointments', []))
            if idx < 0 or idx >= len(appointments):
                return Response({'error': 'Appointment not found'}, status=status.HTTP_404_NOT_FOUND)
            confirmed_by = list(appointments[idx].get('confirmed_by', []))
            if uid not in confirmed_by:
                confirmed_by.append(uid)
            appointments[idx]['confirmed_by'] = confirmed_by
            updates = {'appointments': appointments}

        else:
            return Response({'error': 'Invalid action'}, status=status.HTTP_400_BAD_REQUEST)

        res = col.update_one({'_id': exchange['_id'], 'status': current_status}, {'$set': updates})
        if res.modified_count != 1:
            return Response({'error': 'Exchange state changed concurrently'}, status=status.HTTP_409_CONFLICT)
        updated = col.find_one({'_id': exchange['_id']})
        return Response(enrich_exchange(updated, uid))


class ExchangeReviewView(APIView):
    """POST /api/exchanges/<id>/review/ - Submit a rating and review for a completed exchange."""

    def post(self, request, exchange_id):
        current_user = get_request_user(request)
        if not current_user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        col = get_collection('exchanges')
        exchange = find_by_id(col, exchange_id)
        if not exchange:
            return Response({'error': 'Exchange not found'}, status=status.HTTP_404_NOT_FOUND)

        uid = str(current_user['_id'])
        offering_id = str(exchange.get('offering_user'))
        receiving_id = str(exchange.get('receiving_user'))
        if uid not in {offering_id, receiving_id}:
            return Response({'error': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)

        if exchange.get('status') != 'completed':
            return Response({'error': 'You can only review completed exchanges'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            rating = int(request.data.get('rating', 0))
        except (TypeError, ValueError):
            rating = 0
        comment = (request.data.get('comment') or '').strip()

        if rating < 1 or rating > 5:
            return Response({'error': 'Rating must be between 1 and 5'}, status=status.HTTP_400_BAD_REQUEST)

        reviews_col = get_collection('reviews')
        if reviews_col.find_one({'exchange_id': str(exchange['_id']), 'reviewer_id': uid}):
            return Response({'error': 'You have already reviewed this exchange'}, status=status.HTTP_409_CONFLICT)

        reviewed_user_id = receiving_id if uid == offering_id else offering_id
        review_doc = {
            'exchange_id': str(exchange['_id']),
            'reviewer_id': uid,
            'reviewer_name': current_user.get('display_name', 'User'),
            'reviewer_avatar': current_user.get('avatar_url', ''),
            'reviewed_user_id': reviewed_user_id,
            'rating': rating,
            'comment': comment,
            'created_at': datetime.utcnow().isoformat(),
        }
        res = reviews_col.insert_one(review_doc)
        review_doc['_id'] = str(res.inserted_id)

        # Recalculate average rating for reviewed user
        all_reviews = list(reviews_col.find({'reviewed_user_id': reviewed_user_id}))
        avg = round(sum(r['rating'] for r in all_reviews) / len(all_reviews), 1)
        get_collection('users').update_one(id_filter(reviewed_user_id), {'$set': {'rating': avg}})

        ex_reviews = list(exchange.get('reviews', []))
        ex_reviews.append(review_doc)
        col.update_one({'_id': exchange['_id']}, {'$set': {'reviews': ex_reviews}})

        create_notification(
            reviewed_user_id,
            'New Review Received',
            f"{current_user.get('display_name')} rated your swap {rating}/5 stars.",
            notif_type='review',
            link=f'/user/{reviewed_user_id}',
        )

        return Response(review_doc, status=status.HTTP_201_CREATED)
