"""
Skill Loops API views.
Step 1: Profile preparation, normalization, validation, and real proposal/event reads.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from users.auth import get_request_user, serialize_doc
from .repositories import exchange_repository, proposal_repository
from .services import discovery_service, exchange_service, profile_service, proposal_service
from .validators import ValidationError


class SkillLoopListView(APIView):
    """GET /api/skillloops/ - List persisted loop candidates for the authenticated user."""

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        raw_lengths = request.query_params.get('cycle_lengths') or request.query_params.get('cycle_length')
        cycle_lengths = None
        if raw_lengths:
            try:
                parsed = [int(x.strip()) for x in raw_lengths.split(',') if x.strip()]
                discovery_service._validate_cycle_lengths(parsed)
                cycle_lengths = parsed
            except (ValueError, TypeError) as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        candidates = discovery_service.get_user_candidates(str(user['_id']), cycle_lengths=cycle_lengths)
        return Response(candidates)


class DiscoverTwoPersonLoopsView(APIView):
    """POST /api/skillloops/discover/ - Discover 2-to-5-person Skill Loops."""

    def post(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        profile = profile_service.get_profile(user)
        if not profile.get('initialized'):
            return Response(
                {'error': 'Please initialize and save your Skill Loop profile before discovering loops.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not profile.get('eligible'):
            reasons = '; '.join(profile.get('eligibility_reasons') or ['Profile is not eligible.'])
            return Response({'error': reasons}, status=status.HTTP_400_BAD_REQUEST)

        cycle_lengths = None
        if isinstance(request.data, dict) and 'cycle_lengths' in request.data:
            cycle_lengths = request.data.get('cycle_lengths')

        try:
            result = discovery_service.discover_loops(
                requesting_user_id=str(user['_id']),
                cycle_lengths=cycle_lengths,
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(result, status=status.HTTP_200_OK)


class SkillLoopCandidateDetailView(APIView):
    """GET /api/skillloops/candidates/<loop_id>/ - Get details of a specific candidate."""

    def get(self, request, loop_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        candidate, err = discovery_service.get_candidate_detail(loop_id, str(user['_id']))
        if err == 'not_found':
            return Response({'error': 'Loop candidate not found'}, status=status.HTTP_404_NOT_FOUND)
        if err == 'forbidden':
            return Response({'error': 'Not authorized to view this loop candidate'}, status=status.HTTP_403_FORBIDDEN)
        return Response(candidate)


class ProposalListView(APIView):
    """GET /api/skillloops/proposals/ - List Skill Loop proposals for the authenticated user."""

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        raw_lengths = request.query_params.get('cycle_lengths') or request.query_params.get('cycle_length')
        cycle_lengths = None
        if raw_lengths:
            try:
                parsed = [int(x.strip()) for x in raw_lengths.split(',') if x.strip()]
                discovery_service._validate_cycle_lengths(parsed)
                cycle_lengths = parsed
            except (ValueError, TypeError) as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        proposals = proposal_service.list_user_proposals(str(user['_id']), cycle_lengths=cycle_lengths)
        return Response(proposals)


class ProposalDetailView(APIView):
    """GET /api/skillloops/proposals/<proposal_id>/ - Retrieve proposal details."""

    def get(self, request, proposal_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        proposal, http_status, err = proposal_service.get_proposal_detail(proposal_id, str(user['_id']))
        if err:
            return Response({'error': err}, status=http_status)
        return Response(proposal, status=status.HTTP_200_OK)


class ProposalAcceptView(APIView):
    """POST /api/skillloops/proposals/<proposal_id>/accept/ - Accept a Skill Loop proposal."""

    def post(self, request, proposal_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        proposal, http_status, err = proposal_service.accept_proposal(proposal_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if proposal is not None:
                payload['proposal'] = proposal
            return Response(payload, status=http_status)
        return Response(proposal, status=status.HTTP_200_OK)


class ProposalRejectView(APIView):
    """POST /api/skillloops/proposals/<proposal_id>/reject/ - Reject a Skill Loop proposal."""

    def post(self, request, proposal_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        proposal, http_status, err = proposal_service.reject_proposal(proposal_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if proposal is not None:
                payload['proposal'] = proposal
            return Response(payload, status=http_status)
        return Response(proposal, status=status.HTTP_200_OK)


class LoopStatsView(APIView):
    """GET /api/skillloops/stats/ - Get real loop statistics for the authenticated user."""

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'loops_completed': 0, 'hours_exchanged': 0, 'people_helped': 0})

        uid = str(user['_id'])
        completed = exchange_repository.list_for_user(uid, statuses=['COMPLETED'])
        people_helped = sum(max(0, len(ex.get('participants', [])) - 1) for ex in completed)
        return Response({
            'loops_completed': len(completed),
            'hours_exchanged': len(completed) * 2.0,
            'people_helped': people_helped,
        })


class LoopExchangeListView(APIView):
    """GET /api/skillloops/exchanges/ - List active or historical Skill Loop exchanges."""

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        scope = (request.query_params.get('scope') or 'all').strip().lower()
        if scope not in ('all', 'active', 'history'):
            return Response(
                {'error': 'Invalid scope. Must be one of: all, active, history.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        exchanges = exchange_service.list_user_exchanges(str(user['_id']), scope=scope)
        return Response(exchanges, status=status.HTTP_200_OK)


class LoopExchangeDetailView(APIView):
    """GET /api/skillloops/exchanges/<exchange_id>/ - Retrieve exchange details."""

    def get(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange, http_status, err = exchange_service.get_exchange_detail(exchange_id, str(user['_id']))
        if err:
            return Response({'error': err}, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class LoopExchangeStartView(APIView):
    """POST /api/skillloops/exchanges/<exchange_id>/start/ - Mark participant contribution started."""

    def post(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange, http_status, err = exchange_service.start_contribution(exchange_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if exchange is not None:
                payload['exchange'] = exchange
            return Response(payload, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class LoopExchangeCompleteView(APIView):
    """POST /api/skillloops/exchanges/<exchange_id>/complete/ - Mark participant contribution completed."""

    def post(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange, http_status, err = exchange_service.complete_contribution(exchange_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if exchange is not None:
                payload['exchange'] = exchange
            return Response(payload, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class LoopExchangeConfirmView(APIView):
    """POST /api/skillloops/exchanges/<exchange_id>/confirm/ - Confirm successful exchange completion."""

    def post(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange, http_status, err = exchange_service.confirm_completion(exchange_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if exchange is not None:
                payload['exchange'] = exchange
            return Response(payload, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class LoopExchangeDisputeView(APIView):
    """POST /api/skillloops/exchanges/<exchange_id>/dispute/ - Report an incomplete exchange."""

    def post(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        body = request.data if isinstance(request.data, dict) else {}
        reason = body.get('reason', '')
        description = body.get('description', '')
        exchange, http_status, err = exchange_service.report_dispute(
            exchange_id,
            str(user['_id']),
            reason=reason,
            description=description,
        )
        if err:
            payload = {'error': err}
            if exchange is not None:
                payload['exchange'] = exchange
            return Response(payload, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class LoopExchangeCancelView(APIView):
    """POST /api/skillloops/exchanges/<exchange_id>/cancel/ - Cancel an active exchange."""

    def post(self, request, exchange_id):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)

        exchange, http_status, err = exchange_service.cancel_exchange(exchange_id, str(user['_id']))
        if err:
            payload = {'error': err}
            if exchange is not None:
                payload['exchange'] = exchange
            return Response(payload, status=http_status)
        return Response(exchange, status=status.HTTP_200_OK)


class SkillLoopProfileView(APIView):
    """
    GET   /api/skillloops/profile/ - Retrieve current user's Skill Loop profile
    POST  /api/skillloops/profile/ - Initialize Skill Loop profile
    PATCH /api/skillloops/profile/ - Update Skill Loop profile
    """

    def get(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(profile_service.get_profile(user))

    def post(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            result = profile_service.initialize_profile(user, overrides=request.data or None)
            if isinstance(result, tuple):
                profile_data, created = result
                return Response(
                    profile_data,
                    status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
                )
            return Response(result, status=status.HTTP_200_OK)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            updated = profile_service.update_profile(user, request.data)
            return Response(updated)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class TeachSkillsView(APIView):
    """PUT/PATCH /api/skillloops/profile/teach-skills/"""

    def put(self, request):
        return self._update(request)

    def patch(self, request):
        return self._update(request)

    def _update(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            raw = request.data.get('teach_skills') if isinstance(request.data, dict) else request.data
            if raw is None:
                raise ValidationError('teach_skills is required.')
            updated = profile_service.update_teach_skills(user, raw)
            return Response(updated)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class LearnSkillsView(APIView):
    """PUT/PATCH /api/skillloops/profile/learn-skills/"""

    def put(self, request):
        return self._update(request)

    def patch(self, request):
        return self._update(request)

    def _update(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            raw = request.data.get('learn_skills') if isinstance(request.data, dict) else request.data
            if raw is None:
                raise ValidationError('learn_skills is required.')
            updated = profile_service.update_learn_skills(user, raw)
            return Response(updated)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class AvailabilityView(APIView):
    """PUT/PATCH /api/skillloops/profile/availability/"""

    def put(self, request):
        return self._update(request)

    def patch(self, request):
        return self._update(request)

    def _update(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            slots = request.data.get('availability_slots')
            if slots is None:
                raise ValidationError('availability_slots is required.')
            tz = request.data.get('timezone')
            updated = profile_service.update_availability(user, slots, tz=tz)
            return Response(updated)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class ProfileStatusView(APIView):
    """PATCH /api/skillloops/profile/status/ - Pause or activate participation."""

    def patch(self, request):
        user = get_request_user(request)
        if not user:
            return Response({'error': 'Authentication required'}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            new_status = request.data.get('status')
            updated = profile_service.update_status(user, new_status)
            return Response(updated)
        except ValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
