"""
Exchanges API views.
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


class ExchangeListView(APIView):
    """GET /api/exchanges/ - List exchanges with optional status filter."""

    def get(self, request):
        collection = get_collection('exchanges')
        query = {}

        status_filter = request.query_params.get('status')
        if status_filter:
            query['status'] = status_filter

        user_id = request.query_params.get('user_id')
        if user_id:
            query['$or'] = [
                {'offering_user': user_id},
                {'receiving_user': user_id}
            ]

        exchanges = list(collection.find(query))
        return Response([serialize_doc(e) for e in exchanges])

    def post(self, request):
        """POST /api/exchanges/ - Create a new exchange."""
        collection = get_collection('exchanges')
        data = request.data
        result = collection.insert_one(data)
        data['_id'] = str(result.inserted_id)
        return Response(data, status=status.HTTP_201_CREATED)


class ExchangeDetailView(APIView):
    """GET/PATCH /api/exchanges/<id>/"""

    def get(self, request, exchange_id):
        collection = get_collection('exchanges')
        try:
            exchange = collection.find_one({'_id': ObjectId(exchange_id)})
        except Exception:
            exchange = collection.find_one({'_id': exchange_id})

        if not exchange:
            return Response({'error': 'Exchange not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(serialize_doc(exchange))

    def patch(self, request, exchange_id):
        collection = get_collection('exchanges')
        try:
            result = collection.update_one(
                {'_id': ObjectId(exchange_id)},
                {'$set': request.data}
            )
        except Exception:
            result = collection.update_one(
                {'_id': exchange_id},
                {'$set': request.data}
            )

        if result.matched_count == 0:
            return Response({'error': 'Exchange not found'}, status=status.HTTP_404_NOT_FOUND)

        exchange = collection.find_one({'_id': ObjectId(exchange_id)})
        return Response(serialize_doc(exchange))
