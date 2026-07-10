"""
Skill Loops API views.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from localswap.db import get_collection


def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable dict."""
    if doc and '_id' in doc:
        doc['_id'] = str(doc['_id'])
    return doc


class SkillLoopListView(APIView):
    """GET /api/skillloops/ - List all skill loops."""

    def get(self, request):
        collection = get_collection('skillloops')
        loops = list(collection.find())
        return Response([serialize_doc(l) for l in loops])


class LoopStatsView(APIView):
    """GET /api/skillloops/stats/ - Get user's loop statistics."""

    def get(self, request):
        collection = get_collection('loop_stats')
        stats = collection.find_one({'user_id': 'current_user'})
        if not stats:
            # Return default stats
            stats = {
                'loops_completed': 4,
                'hours_exchanged': 12.5,
                'people_helped': 7,
            }
        return Response(serialize_doc(stats))
