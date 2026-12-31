"""Validation utilities for Skill Loops profiles, proposals, and events."""
import re
from zoneinfo import available_timezones
from .services.normalization import clean_skill_label, normalize_skill_tag

VALID_STATUSES = {'active', 'paused'}
VALID_EXCHANGE_MODES = {'remote', 'in_person', 'hybrid'}
VALID_SKILL_LEVELS = {'Beginner', 'Intermediate', 'Advanced'}
VALID_URGENCIES = {'low', 'medium', 'high'}
VALID_DAYS = {
    'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'
}

# Future loop proposal & swap event schemas
VALID_CYCLE_LENGTHS = {2, 3, 4, 5}
VALID_MEMBER_STATUSES = {'pending', 'accepted', 'rejected', 'declined'}
VALID_PROPOSAL_STATES = {
    'proposed',
    'pending',
    'accepted',
    'rejected',
    'expired',
    'invalidated',
    'locked',
    'cancelled',
    'completed',
}
ALLOWED_PROPOSAL_TRANSITIONS = {
    'proposed': {'pending', 'accepted', 'rejected', 'expired', 'invalidated'},
    'pending': {'pending', 'accepted', 'rejected', 'expired', 'invalidated'},
    'accepted': set(),
    'rejected': set(),
    'expired': set(),
    'invalidated': set(),
    'locked': set(),
    'cancelled': set(),
    'completed': set(),
}
VALID_EVENT_TYPES = {
    'proposal_created',
    'proposal_accepted',
    'proposal_rejected',
    'proposal_declined',
    'proposal_expired',
    'proposal_invalidated',
    'exchange_created',
    'exchange_started',
    'exchange_completed',
    'exchange_disputed',
    'exchange_cancelled',
    'loop_locked',
    'loop_completed',
    'loop_cancelled',
}

# Step 6: Skill Loop Exchange lifecycle states
VALID_EXCHANGE_STATES = {
    'ACTIVE',
    'IN_PROGRESS',
    'AWAITING_CONFIRMATION',
    'COMPLETED',
    'DISPUTED',
    'CANCELLED',
}
VALID_CONTRIBUTION_STATUSES = {'NOT_STARTED', 'STARTED', 'COMPLETED'}
ALLOWED_EXCHANGE_TRANSITIONS = {
    'ACTIVE': {'IN_PROGRESS', 'AWAITING_CONFIRMATION', 'DISPUTED', 'CANCELLED'},
    'IN_PROGRESS': {'IN_PROGRESS', 'AWAITING_CONFIRMATION', 'DISPUTED', 'CANCELLED'},
    'AWAITING_CONFIRMATION': {'COMPLETED', 'DISPUTED'},
    'COMPLETED': set(),
    'DISPUTED': set(),
    'CANCELLED': set(),
}

# Internal fields that must never be directly modified by frontend requests
PROTECTED_PROFILE_FIELDS = {
    'user_id',
    'active_loop_id',
    'reliability_score',
    'embedding',
    'embedding_model',
    'embedding_updated_at',
    'wait_started_at',
    'created_at',
    'updated_at',
    '_id',
}

_ALL_TIMEZONES = available_timezones() | {'UTC', 'GMT'}
_TIME_RE = re.compile(r'^([01]\d|2[0-3]):([0-5]\d)$')


class ValidationError(ValueError):
    """Raised when Skill Loops input validation fails."""


def validate_timezone(tz):
    """Validate an IANA timezone string."""
    if not isinstance(tz, str) or not tz.strip():
        raise ValidationError('Timezone is required.')
    cleaned = tz.strip()
    if cleaned not in _ALL_TIMEZONES:
        raise ValidationError(f'Invalid timezone "{cleaned}". Use an IANA timezone like "UTC" or "Asia/Kolkata".')
    return cleaned


def validate_teach_skills(raw_skills):
    """Validate and normalize teaching skills."""
    if not isinstance(raw_skills, list):
        raise ValidationError('teach_skills must be a list.')

    result = []
    seen_tags = set()
    for idx, item in enumerate(raw_skills):
        if isinstance(item, str):
            raw_label = item
            level = 'Intermediate'
        elif isinstance(item, dict):
            raw_label = item.get('label', '')
            level = item.get('level', 'Intermediate')
        else:
            raise ValidationError(f'Teaching skill at index {idx} must be an object or string.')

        label = clean_skill_label(raw_label)
        if not label:
            raise ValidationError(f'Teaching skill at index {idx} cannot have an empty label.')

        normalized_tag = normalize_skill_tag(label)
        if normalized_tag in seen_tags:
            raise ValidationError(f'Duplicate teaching skill "{label}" is not allowed.')
        seen_tags.add(normalized_tag)

        if level not in VALID_SKILL_LEVELS:
            raise ValidationError(
                f'Invalid level "{level}" for "{label}". Must be one of: {", ".join(sorted(VALID_SKILL_LEVELS))}.'
            )

        result.append({
            'label': label,
            'normalized_tag': normalized_tag,
            'level': level,
            'embedding': [],
            'embedding_model': None,
            'embedding_updated_at': None,
        })

    return result


def validate_learn_skills(raw_skills):
    """Validate and normalize learning skills."""
    if not isinstance(raw_skills, list):
        raise ValidationError('learn_skills must be a list.')

    result = []
    seen_tags = set()
    for idx, item in enumerate(raw_skills):
        if isinstance(item, str):
            raw_label = item
            level = 'Beginner'
            urgency = 'medium'
        elif isinstance(item, dict):
            raw_label = item.get('label', '')
            level = item.get('level', 'Beginner')
            urgency = (item.get('urgency') or 'medium').lower()
        else:
            raise ValidationError(f'Learning skill at index {idx} must be an object or string.')

        label = clean_skill_label(raw_label)
        if not label:
            raise ValidationError(f'Learning skill at index {idx} cannot have an empty label.')

        normalized_tag = normalize_skill_tag(label)
        if normalized_tag in seen_tags:
            raise ValidationError(f'Duplicate learning skill "{label}" is not allowed.')
        seen_tags.add(normalized_tag)

        if level not in VALID_SKILL_LEVELS:
            raise ValidationError(
                f'Invalid level "{level}" for "{label}". Must be one of: {", ".join(sorted(VALID_SKILL_LEVELS))}.'
            )

        if urgency not in VALID_URGENCIES:
            raise ValidationError(
                f'Invalid urgency "{urgency}" for "{label}". Must be one of: {", ".join(sorted(VALID_URGENCIES))}.'
            )

        result.append({
            'label': label,
            'normalized_tag': normalized_tag,
            'level': level,
            'urgency': urgency,
            'embedding': [],
            'embedding_model': None,
            'embedding_updated_at': None,
        })

    return result


def validate_availability_slots(raw_slots, default_timezone='UTC'):
    """Validate structured weekly availability slots."""
    if not isinstance(raw_slots, list):
        raise ValidationError('availability_slots must be a list.')

    validated = []
    for idx, slot in enumerate(raw_slots):
        if not isinstance(slot, dict):
            raise ValidationError(f'Availability slot at index {idx} must be an object.')

        day = (slot.get('day') or '').strip()
        if day not in VALID_DAYS:
            raise ValidationError(f'Invalid day "{day}" at slot {idx}.')

        start_time = (slot.get('start_time') or '').strip()
        end_time = (slot.get('end_time') or '').strip()
        if not _TIME_RE.match(start_time) or not _TIME_RE.match(end_time):
            raise ValidationError(f'Slot {idx} must use 24h HH:MM format for start_time and end_time.')

        if start_time >= end_time:
            raise ValidationError(f'Slot {idx} start_time ({start_time}) must be before end_time ({end_time}).')

        tz = validate_timezone(slot.get('timezone') or default_timezone)
        validated.append({
            'day': day,
            'start_time': start_time,
            'end_time': end_time,
            'timezone': tz,
        })

    return validated


def validate_profile_payload(data):
    """Validate incoming Skill Loop profile update payload and reject protected fields."""
    if not isinstance(data, dict):
        raise ValidationError('Invalid request payload.')

    for field in PROTECTED_PROFILE_FIELDS:
        if field in data:
            raise ValidationError(f'Field "{field}" is managed by the backend and cannot be modified directly.')

    cleaned = {}

    if 'status' in data:
        st = (data.get('status') or '').strip().lower()
        if st not in VALID_STATUSES:
            raise ValidationError(f'Invalid status "{st}". Must be active or paused.')
        cleaned['status'] = st

    if 'exchange_mode' in data:
        mode = (data.get('exchange_mode') or '').strip().lower()
        if mode not in VALID_EXCHANGE_MODES:
            raise ValidationError(
                f'Invalid exchange_mode "{mode}". Must be one of: {", ".join(sorted(VALID_EXCHANGE_MODES))}.'
            )
        cleaned['exchange_mode'] = mode

    if 'city' in data:
        cleaned['city'] = clean_skill_label(str(data.get('city') or ''))

    if 'locality' in data:
        cleaned['locality'] = clean_skill_label(str(data.get('locality') or ''))

    if 'timezone' in data:
        cleaned['timezone'] = validate_timezone(data.get('timezone'))

    if 'teach_skills' in data:
        cleaned['teach_skills'] = validate_teach_skills(data.get('teach_skills'))

    if 'learn_skills' in data:
        cleaned['learn_skills'] = validate_learn_skills(data.get('learn_skills'))

    if 'availability_slots' in data:
        tz_fallback = cleaned.get('timezone', 'UTC')
        cleaned['availability_slots'] = validate_availability_slots(
            data.get('availability_slots'), default_timezone=tz_fallback
        )

    return cleaned


def validate_reliability_score(score):
    """Ensure reliability_score is between 0 and 1 inclusive."""
    try:
        val = float(score)
    except (TypeError, ValueError):
        raise ValidationError('reliability_score must be a number.')
    if val < 0.0 or val > 1.0:
        raise ValidationError('reliability_score must be between 0 and 1.')
    return val


def validate_loop_proposal_schema(doc):
    """Validate structure of a future loop_proposals document."""
    if not isinstance(doc, dict):
        raise ValidationError('Proposal must be an object.')

    cycle_length = doc.get('cycle_length')
    if cycle_length not in VALID_CYCLE_LENGTHS:
        raise ValidationError(f'cycle_length must be one of {sorted(VALID_CYCLE_LENGTHS)}.')

    state = doc.get('state')
    if state not in VALID_PROPOSAL_STATES:
        raise ValidationError(f'state must be one of {sorted(VALID_PROPOSAL_STATES)}.')

    members = doc.get('members')
    if not isinstance(members, list) or len(members) != cycle_length:
        raise ValidationError('members must be a list matching cycle_length.')

    for m in members:
        if not m.get('user_id'):
            raise ValidationError('Each proposal member must include user_id.')
        if not m.get('gives_skill') or not m.get('receives_skill'):
            raise ValidationError('Each proposal member must include gives_skill and receives_skill.')
        if m.get('status') not in VALID_MEMBER_STATUSES:
            raise ValidationError(f'Member status must be one of {sorted(VALID_MEMBER_STATUSES)}.')

    return doc


def validate_swap_event_schema(doc):
    """Validate structure of a future swap_events document."""
    if not isinstance(doc, dict):
        raise ValidationError('Event must be an object.')
    if not doc.get('event_id') or not doc.get('loop_id') or not doc.get('user_id'):
        raise ValidationError('event_id, loop_id, and user_id are required.')
    if doc.get('event_type') not in VALID_EVENT_TYPES:
        raise ValidationError(f'event_type must be one of {sorted(VALID_EVENT_TYPES)}.')
    return doc
