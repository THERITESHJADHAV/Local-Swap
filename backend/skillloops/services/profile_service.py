"""Business logic for Skill Loops profile management and eligibility."""
from datetime import datetime, timezone
from localswap.db import get_collection
from users.auth import id_filter, serialize_doc
from ..config import EMBEDDING_MODEL_NAME
from ..repositories import profile_repository
from .embedding_service import is_valid_embedding, refresh_skill_embeddings
from ..validators import (
    ValidationError,
    validate_teach_skills,
    validate_learn_skills,
    validate_profile_payload,
    validate_availability_slots,
    validate_timezone,
    VALID_STATUSES,
)

DEFAULT_RELIABILITY_SCORE = 0.5


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _parse_location(location_name):
    """Best-effort split of existing location_name into (city, locality)."""
    if not location_name or not isinstance(location_name, str):
        return '', ''
    for sep in ('·', ','):
        if sep in location_name:
            parts = [p.strip() for p in location_name.split(sep, 1)]
            return parts[0], parts[1] if len(parts) > 1 else ''
    return location_name.strip(), ''


def _seed_skills_from_user(user_doc):
    """Convert existing LocalSwap user skills_offering / skills_seeking into Skill Loop format."""
    raw_offer = []
    for s in (user_doc.get('skills_offering') or []):
        if isinstance(s, str) and s.strip():
            raw_offer.append({'label': s.strip(), 'level': 'Intermediate'})
        elif isinstance(s, dict) and s.get('name'):
            raw_offer.append({'label': s['name'], 'level': s.get('level', 'Intermediate')})

    raw_seek = []
    for s in (user_doc.get('skills_seeking') or []):
        if isinstance(s, str) and s.strip():
            raw_seek.append({'label': s.strip(), 'level': 'Beginner', 'urgency': 'medium'})
        elif isinstance(s, dict) and s.get('name'):
            raw_seek.append({
                'label': s['name'],
                'level': s.get('level', 'Beginner'),
                'urgency': s.get('urgency', 'medium'),
            })

    # Safely deduplicate if existing user doc had duplicates
    seen_t = set()
    dedup_offer = []
    for item in raw_offer:
        key = item['label'].lower()
        if key not in seen_t:
            seen_t.add(key)
            dedup_offer.append(item)

    seen_l = set()
    dedup_seek = []
    for item in raw_seek:
        key = item['label'].lower()
        if key not in seen_l:
            seen_l.add(key)
            dedup_seek.append(item)

    return validate_teach_skills(dedup_offer), validate_learn_skills(dedup_seek)


def compute_eligibility(profile):
    """Determine whether a Skill Loop profile is eligible for matching."""
    reasons = []
    if profile.get('status') != 'active':
        reasons.append('Participation is currently paused.')
    if not profile.get('teach_skills'):
        reasons.append('Add at least one teaching skill.')
    if not profile.get('learn_skills'):
        reasons.append('Add at least one learning skill.')
    if profile.get('active_loop_id'):
        reasons.append('Already participating in an active loop.')

    return len(reasons) == 0, reasons


def compute_waiting_hours(wait_started_at):
    """Dynamically calculate waiting hours from wait_started_at timestamp."""
    if not wait_started_at:
        return 0.0
    try:
        started = datetime.fromisoformat(wait_started_at)
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - started
        return round(max(0.0, delta.total_seconds() / 3600.0), 2)
    except Exception:
        return 0.0


def format_profile_response(profile_doc, initialized=True):
    """Serialize profile, strip raw embedding vectors for API responses, and attach eligibility."""
    out = serialize_doc(profile_doc)
    eligible, reasons = compute_eligibility(out)

    def _strip_vectors(skills):
        cleaned = []
        for s in (skills or []):
            item = dict(s)
            vec = item.pop('embedding', [])
            item['has_embedding'] = is_valid_embedding(vec)
            cleaned.append(item)
        return cleaned

    out['teach_skills'] = _strip_vectors(out.get('teach_skills'))
    out['learn_skills'] = _strip_vectors(out.get('learn_skills'))
    out['initialized'] = initialized
    out['eligible'] = eligible
    out['eligibility_reasons'] = reasons
    out['waiting_hours'] = compute_waiting_hours(out.get('wait_started_at')) if eligible else 0.0
    return out


def build_default_profile(user_doc):
    """Build a Skill Loop profile dictionary seeded from the existing LocalSwap user."""
    city, locality = _parse_location(user_doc.get('location_name', ''))
    teach_skills, learn_skills = _seed_skills_from_user(user_doc)
    now = _now_iso()

    profile = {
        'user_id': str(user_doc['_id']),
        'status': 'active',
        'active_loop_id': None,
        'city': city,
        'locality': locality,
        'exchange_mode': 'hybrid',
        'teach_skills': teach_skills,
        'learn_skills': learn_skills,
        'availability_slots': [],
        'timezone': 'UTC',
        'reliability_score': DEFAULT_RELIABILITY_SCORE,
        'wait_started_at': None,
        'created_at': now,
        'updated_at': now,
    }
    eligible, _ = compute_eligibility(profile)
    if eligible:
        profile['wait_started_at'] = now
    return profile


def get_profile(user_doc):
    """Return existing swap_profile or an uninitialized preview seeded from user_doc."""
    uid = str(user_doc['_id'])
    existing = profile_repository.get_profile_by_user_id(uid)
    if existing:
        return format_profile_response(existing, initialized=True)
    preview = build_default_profile(user_doc)
    return format_profile_response(preview, initialized=False)


def initialize_profile(user_doc, overrides=None):
    """Create a Skill Loop profile in MongoDB if one does not already exist."""
    uid = str(user_doc['_id'])
    existing = profile_repository.get_profile_by_user_id(uid)
    if existing:
        if overrides:
            return update_profile(user_doc, overrides)
        return format_profile_response(existing, initialized=True), False

    profile = build_default_profile(user_doc)
    if overrides:
        cleaned = validate_profile_payload(overrides)
        profile.update(cleaned)

    eligible, _ = compute_eligibility(profile)
    profile['wait_started_at'] = _now_iso() if eligible else None

    if profile.get('teach_skills') or profile.get('learn_skills'):
        refresh_skill_embeddings(profile, previous_profile=None)

    created = profile_repository.create_profile(profile)
    _sync_skills_to_user_collection(uid, created)
    return format_profile_response(created, initialized=True), True


def _sync_skills_to_user_collection(user_id, profile):
    """Keep users.skills_offering and users.skills_seeking aligned with swap_profiles labels."""
    teach_labels = [s['label'] for s in profile.get('teach_skills', [])]
    learn_labels = [s['label'] for s in profile.get('learn_skills', [])]
    get_collection('users').update_one(
        id_filter(user_id),
        {'$set': {
            'skills_offering': teach_labels,
            'skills_seeking': learn_labels,
        }}
    )


def update_profile(user_doc, payload):
    """Update the authenticated user's Skill Loop profile (initializing if needed)."""
    uid = str(user_doc['_id'])
    cleaned = validate_profile_payload(payload)

    existing = profile_repository.get_profile_by_user_id(uid)
    if not existing:
        profile = build_default_profile(user_doc)
        profile.update(cleaned)
        eligible, _ = compute_eligibility(profile)
        profile['wait_started_at'] = _now_iso() if eligible else None
        if profile.get('teach_skills') or profile.get('learn_skills'):
            refresh_skill_embeddings(profile, previous_profile=None)
        created = profile_repository.create_profile(profile)
        _sync_skills_to_user_collection(uid, created)
        return format_profile_response(created, initialized=True)

    merged = {**existing, **cleaned, 'updated_at': _now_iso()}
    if 'teach_skills' in cleaned or 'learn_skills' in cleaned:
        refresh_skill_embeddings(merged, previous_profile=existing)
        if 'teach_skills' in cleaned:
            cleaned['teach_skills'] = merged['teach_skills']
        if 'learn_skills' in cleaned:
            cleaned['learn_skills'] = merged['learn_skills']

    was_eligible, _ = compute_eligibility(existing)
    now_eligible, _ = compute_eligibility(merged)

    if now_eligible and not was_eligible:
        cleaned['wait_started_at'] = _now_iso()
    elif not now_eligible:
        cleaned['wait_started_at'] = None

    cleaned['updated_at'] = merged['updated_at']
    updated = profile_repository.update_profile_by_user_id(uid, cleaned)
    if 'teach_skills' in cleaned or 'learn_skills' in cleaned:
        _sync_skills_to_user_collection(uid, updated)
    return format_profile_response(updated, initialized=True)


def update_teach_skills(user_doc, raw_skills):
    """Validate and update only teaching skills."""
    validated = validate_teach_skills(raw_skills)
    return update_profile(user_doc, {'teach_skills': validated})


def update_learn_skills(user_doc, raw_skills):
    """Validate and update only learning skills."""
    validated = validate_learn_skills(raw_skills)
    return update_profile(user_doc, {'learn_skills': validated})


def update_availability(user_doc, raw_slots, tz=None):
    """Validate and update availability slots and optional timezone."""
    payload = {}
    if tz is not None:
        payload['timezone'] = validate_timezone(tz)
    tz_for_slots = payload.get('timezone') or (
        (profile_repository.get_profile_by_user_id(str(user_doc['_id'])) or {}).get('timezone', 'UTC')
    )
    payload['availability_slots'] = validate_availability_slots(raw_slots, default_timezone=tz_for_slots)
    return update_profile(user_doc, payload)


def update_status(user_doc, new_status):
    """Pause or activate Skill Loop participation."""
    st = (new_status or '').strip().lower()
    if st not in VALID_STATUSES:
        raise ValidationError(f'Invalid status "{st}". Must be active or paused.')
    return update_profile(user_doc, {'status': st})
