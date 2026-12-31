"""Step 6: Skill Loop Exchange Lifecycle Management Service."""
import uuid
from datetime import datetime, timezone
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from localswap.db import get_collection
from users.auth import id_filter, serialize_doc
from ..repositories import exchange_repository, profile_repository, proposal_repository
from ..validators import ALLOWED_EXCHANGE_TRANSITIONS
from .discovery_service import _batch_fetch_public_users

ACTIVE_EXCHANGE_STATES = {'ACTIVE', 'IN_PROGRESS', 'AWAITING_CONFIRMATION'}
HISTORY_EXCHANGE_STATES = {'COMPLETED', 'CANCELLED', 'DISPUTED'}


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _notify_once(user_id, title, message, notif_type, dedup_key, link='/skill-loops'):
    """Create a notification at most once per dedup_key using the existing notifications collection."""
    if not user_id:
        return
    col = get_collection('notifications')
    if dedup_key and col.find_one({'user_id': str(user_id), 'dedup_key': dedup_key}):
        return
    col.insert_one({
        'user_id': str(user_id),
        'title': title,
        'message': message,
        'type': notif_type,
        'link': link,
        'dedup_key': dedup_key,
        'is_read': False,
        'created_at': _now_iso(),
    })


def _record_event(loop_id, user_id, event_type, metadata=None):
    try:
        proposal_repository.record_swap_event({
            'event_id': f'evt_{uuid.uuid4().hex[:16]}',
            'loop_id': str(loop_id),
            'user_id': str(user_id),
            'event_type': event_type,
            'timestamp': _now_iso(),
            'metadata': metadata or {},
        })
    except Exception:
        pass


def _release_participants(loop_id, participant_ids):
    """Release active_loop_id commitments held for loop_id."""
    profile_repository.get_profiles_collection().update_many(
        {'user_id': {'$in': [str(p) for p in participant_ids]}, 'active_loop_id': str(loop_id)},
        {'$set': {'active_loop_id': None, 'updated_at': _now_iso()}},
    )


def _format_exchange(doc, viewer_user_id, users_map=None, disputes=None):
    out = serialize_doc(doc)
    uid = str(viewer_user_id)
    participants = out.get('participants') or []
    all_ids = [str(p.get('user_id')) for p in participants if p.get('user_id')]
    if users_map is None:
        users_map = _batch_fetch_public_users(all_ids)

    enriched = []
    my_part = None
    for p in participants:
        pid = str(p.get('user_id'))
        pub = users_map.get(pid, {'_id': pid, 'display_name': 'Member', 'avatar_url': ''})
        item = {**pub, **p, 'is_you': pid == uid}
        enriched.append(item)
        if pid == uid:
            my_part = item

    if disputes is None:
        disputes = [serialize_doc(d) for d in exchange_repository.list_disputes_for_exchange(out['exchange_id'])]

    out['participants'] = enriched
    out['my_participant'] = my_part
    out['my_gives_skill'] = my_part.get('gives_skill', '') if my_part else ''
    out['my_receives_skill'] = my_part.get('receives_skill', '') if my_part else ''
    out['my_progress_status'] = my_part.get('progress_status', 'NOT_STARTED') if my_part else 'NOT_STARTED'
    out['my_confirmed'] = bool(my_part.get('confirmed')) if my_part else False
    st = out.get('status')
    out['can_start'] = st in ('ACTIVE', 'IN_PROGRESS') and out['my_progress_status'] == 'NOT_STARTED'
    out['can_complete'] = st in ('ACTIVE', 'IN_PROGRESS') and out['my_progress_status'] in ('NOT_STARTED', 'STARTED')
    out['can_confirm'] = st == 'AWAITING_CONFIRMATION' and not out['my_confirmed']
    out['can_dispute'] = st in ('ACTIVE', 'IN_PROGRESS', 'AWAITING_CONFIRMATION')
    out['can_cancel'] = st in ('ACTIVE', 'IN_PROGRESS')
    out['disputes'] = disputes
    out['confirmed_count'] = sum(1 for p in participants if p.get('confirmed'))
    out['completed_contributions'] = sum(1 for p in participants if p.get('progress_status') == 'COMPLETED')
    out['total_participants'] = len(participants)
    return out


def create_exchange_for_accepted_proposal(proposal_doc):
    """
    Idempotently create a Skill Loop exchange when a proposal reaches 'accepted'.
    Guaranteed at most one exchange per proposal_id via MongoDB unique index.
    """
    proposal_id = str(proposal_doc.get('loop_id') or proposal_doc.get('proposal_id'))
    existing = exchange_repository.get_by_proposal_id(proposal_id)
    if existing:
        return reconcile_exchange(existing)

    now_iso = _now_iso()
    members = proposal_doc.get('members') or []
    participant_ids = [str(m['user_id']) for m in members]
    exchange_id = f'lex_{uuid.uuid4().hex[:16]}'

    exchange_doc = {
        'exchange_id': exchange_id,
        'proposal_id': proposal_id,
        'loop_id': proposal_id,
        'loop_type': proposal_doc.get('loop_type', 'two_person'),
        'cycle_length': proposal_doc.get('cycle_length', len(members)),
        'status': 'ACTIVE',
        'participant_ids': participant_ids,
        'participants': [
            {
                'user_id': str(m['user_id']),
                'gives_skill': m.get('gives_skill', ''),
                'receives_skill': m.get('receives_skill', ''),
                'progress_status': 'NOT_STARTED',
                'started_at': None,
                'completed_at': None,
                'confirmed': False,
                'confirmed_at': None,
            }
            for m in members
        ],
        'created_at': now_iso,
        'activated_at': now_iso,
        'awaiting_confirmation_at': None,
        'completed_at': None,
        'cancelled_at': None,
        'cancelled_by': None,
        'disputed_at': None,
        'stats_credited_user_ids': [],
        'updated_at': now_iso,
    }

    col = exchange_repository.get_exchanges_collection()
    try:
        res = col.insert_one(exchange_doc)
        exchange_doc['_id'] = res.inserted_id
    except DuplicateKeyError:
        existing = exchange_repository.get_by_proposal_id(proposal_id)
        return reconcile_exchange(existing) if existing else None

    _record_event(proposal_id, 'system', 'exchange_created', {'exchange_id': exchange_id})
    _send_activation_notifications(exchange_doc)
    return exchange_doc


def _send_activation_notifications(exchange_doc):
    exchange_id = exchange_doc['exchange_id']
    cycle_len = exchange_doc.get('cycle_length', len(exchange_doc.get('participants') or []))
    for pid in (exchange_doc.get('participant_ids') or []):
        _notify_once(
            pid,
            'Skill Loop Exchange Activated',
            f'Your {cycle_len}-person Skill Loop exchange is now active!',
            'skillloop_exchange_activated',
            dedup_key=f'lex_activated:{exchange_id}:{pid}',
        )


def _credit_exchange_stats_once(col, exchange_doc):
    """
    Atomically increment total_swaps and barters_performed exactly once per participant
    per completed exchange using a single-document atomic guard on users.credited_exchange_ids.
    """
    exchange_id = str(exchange_doc['exchange_id'])
    users_col = get_collection('users')
    for pid in (exchange_doc.get('participant_ids') or []):
        uid = str(pid)
        user_filter = id_filter(uid)
        user_filter['credited_exchange_ids'] = {'$ne': exchange_id}
        credited_user = users_col.find_one_and_update(
            user_filter,
            {
                '$inc': {'total_swaps': 1, 'barters_performed': 1},
                '$addToSet': {'credited_exchange_ids': exchange_id},
            },
            return_document=ReturnDocument.AFTER,
        )
        if credited_user is not None:
            col.update_one(
                {'exchange_id': exchange_id},
                {'$addToSet': {'stats_credited_user_ids': uid}},
            )


def _send_cancellation_notifications(doc):
    eid = doc['exchange_id']
    for pid in (doc.get('participant_ids') or []):
        _notify_once(
            pid,
            'Skill Loop Exchange Cancelled',
            'Your Skill Loop exchange was cancelled by a participant.',
            'skillloop_cancelled',
            dedup_key=f'lex_cancelled:{eid}:{pid}',
        )


def _ensure_dispute_record_and_effects(doc):
    """Idempotently persist pending_dispute to loop_disputes, release commitments, and notify."""
    pending = doc.get('pending_dispute')
    if pending and pending.get('dispute_id'):
        exchange_repository.get_disputes_collection().update_one(
            {'dispute_id': pending['dispute_id']},
            {'$setOnInsert': pending},
            upsert=True,
        )
        did = pending['dispute_id']
        reason_clean = pending.get('reason', 'Dispute reported')
        for pid in (doc.get('participant_ids') or []):
            _notify_once(
                pid,
                'Skill Loop Exchange Disputed',
                f'A dispute was reported on your Skill Loop exchange: {reason_clean}',
                'skillloop_disputed',
                dedup_key=f'lex_disputed:{doc["exchange_id"]}:{did}:{pid}',
            )
    _release_participants(doc['loop_id'], doc.get('participant_ids') or [])


def _finalize_completed_exchange(col, doc, actor_uid='system', record_event=False):
    """Idempotently release commitments, mark proposal completed, credit stats, and notify."""
    now_iso = doc.get('completed_at') or _now_iso()
    _release_participants(doc['loop_id'], doc['participant_ids'])
    proposal_repository.get_proposals_collection().update_one(
        {'loop_id': doc['proposal_id'], 'state': {'$ne': 'completed'}},
        {'$set': {'state': 'completed', 'updated_at': now_iso}},
    )
    _credit_exchange_stats_once(col, doc)
    for pid in (doc.get('participant_ids') or []):
        _notify_once(
            pid,
            'Skill Loop Exchange Completed',
            'Every participant confirmed! Your Skill Loop exchange is now completed.',
            'skillloop_completed',
            dedup_key=f'lex_completed:{doc["exchange_id"]}:{pid}',
        )
    if record_event:
        _record_event(doc['loop_id'], actor_uid, 'exchange_completed', {'exchange_id': doc['exchange_id']})


def reconcile_exchange(doc):
    """
    Crash-recovery reconciler for a single loop_exchanges document.
    Safely advances or finishes any operation interrupted mid-way without ever
    releasing commitments belonging to an active, non-terminal exchange.
    """
    if not doc:
        return None
    col = exchange_repository.get_exchanges_collection()
    eid = doc['exchange_id']
    now_iso = _now_iso()

    _send_activation_notifications(doc)

    # 1. Interrupted dispute creation: dispute exists in loop_disputes while exchange wasn't transitioned
    st = doc.get('status')
    if st in ('ACTIVE', 'IN_PROGRESS', 'AWAITING_CONFIRMATION'):
        disputes = exchange_repository.list_disputes_for_exchange(eid)
        if disputes:
            doc = col.find_one_and_update(
                {'exchange_id': eid, 'status': {'$in': ['ACTIVE', 'IN_PROGRESS', 'AWAITING_CONFIRMATION']}},
                {'$set': {'status': 'DISPUTED', 'disputed_at': doc.get('disputed_at') or now_iso, 'updated_at': now_iso}},
                return_document=ReturnDocument.AFTER,
            ) or col.find_one({'exchange_id': eid})
            st = doc.get('status')

    # 2. Interrupted transition to AWAITING_CONFIRMATION
    if st in ('ACTIVE', 'IN_PROGRESS'):
        participants = doc.get('participants') or []
        if participants and all(p.get('progress_status') == 'COMPLETED' for p in participants):
            doc = col.find_one_and_update(
                {'exchange_id': eid, 'status': {'$in': ['ACTIVE', 'IN_PROGRESS']}},
                {'$set': {
                    'status': 'AWAITING_CONFIRMATION',
                    'awaiting_confirmation_at': doc.get('awaiting_confirmation_at') or now_iso,
                    'updated_at': now_iso,
                }},
                return_document=ReturnDocument.AFTER,
            ) or col.find_one({'exchange_id': eid})
            st = doc.get('status')
            for pid in (doc.get('participant_ids') or []):
                _notify_once(
                    pid,
                    'Confirm Exchange Completion',
                    'All contributions are complete. Please confirm completion of your Skill Loop exchange.',
                    'skillloop_confirm_request',
                    dedup_key=f'lex_await_conf:{eid}:{pid}',
                )

    # 3. Interrupted transition to COMPLETED
    if st == 'AWAITING_CONFIRMATION':
        participants = doc.get('participants') or []
        if participants and all(p.get('confirmed') for p in participants):
            doc = col.find_one_and_update(
                {'exchange_id': eid, 'status': 'AWAITING_CONFIRMATION'},
                {'$set': {'status': 'COMPLETED', 'completed_at': now_iso, 'updated_at': now_iso}},
                return_document=ReturnDocument.AFTER,
            ) or col.find_one({'exchange_id': eid})
            st = doc.get('status')

    # 4. Terminal state side-effect reconciliation
    if st == 'COMPLETED':
        _finalize_completed_exchange(col, doc, actor_uid='system', record_event=False)
    elif st == 'DISPUTED':
        _ensure_dispute_record_and_effects(doc)
    elif st == 'CANCELLED':
        _release_participants(doc['loop_id'], doc.get('participant_ids') or [])
        proposal_repository.get_proposals_collection().update_one(
            {'loop_id': doc['proposal_id'], 'state': {'$ne': 'cancelled'}},
            {'$set': {'state': 'cancelled', 'updated_at': now_iso}},
        )
        _send_cancellation_notifications(doc)

    return doc


def _ensure_exchanges_for_accepted_proposals(user_id):
    """Recovery helper: ensure any accepted proposal for user_id has an exchange record."""
    accepted = list(proposal_repository.get_proposals_collection().find({
        'participant_ids': str(user_id),
        'state': 'accepted',
    }))
    for prop in accepted:
        create_exchange_for_accepted_proposal(prop)


def list_user_exchanges(user_id, scope='all'):
    """List Skill Loop exchanges for user_id ('all', 'active', or 'history')."""
    uid = str(user_id)
    _ensure_exchanges_for_accepted_proposals(uid)

    statuses = None
    if scope == 'active':
        statuses = ACTIVE_EXCHANGE_STATES
    elif scope == 'history':
        statuses = HISTORY_EXCHANGE_STATES

    docs = exchange_repository.list_for_user(uid, statuses=statuses)
    if not docs:
        return []

    all_ids = [pid for d in docs for pid in (d.get('participant_ids') or [])]
    users_map = _batch_fetch_public_users(all_ids)
    return [_format_exchange(reconcile_exchange(d), uid, users_map=users_map) for d in docs]


def get_exchange_detail(exchange_id, requesting_user_id):
    doc = exchange_repository.get_by_exchange_id(exchange_id)
    if not doc:
        return None, 404, 'Exchange not found.'
    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'
    doc = reconcile_exchange(doc)
    return _format_exchange(doc, uid), 200, None


def start_contribution(exchange_id, requesting_user_id):
    """Mark the requesting participant's contribution as STARTED (idempotent)."""
    col = exchange_repository.get_exchanges_collection()
    doc = col.find_one({'exchange_id': str(exchange_id)})
    if not doc:
        return None, 404, 'Exchange not found.'

    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'

    st = doc.get('status')
    if st not in ('ACTIVE', 'IN_PROGRESS'):
        return _format_exchange(doc, uid), 409, f'Cannot start contribution when exchange is {st}.'

    me = next((p for p in doc['participants'] if str(p['user_id']) == uid), None)
    if me and me.get('progress_status') in ('STARTED', 'COMPLETED'):
        return _format_exchange(doc, uid), 200, None

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {
            'exchange_id': doc['exchange_id'],
            'status': {'$in': ['ACTIVE', 'IN_PROGRESS']},
            'participants': {'$elemMatch': {'user_id': uid, 'progress_status': 'NOT_STARTED'}},
        },
        {
            '$set': {
                'status': 'IN_PROGRESS',
                'participants.$.progress_status': 'STARTED',
                'participants.$.started_at': now_iso,
                'updated_at': now_iso,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        latest = col.find_one({'exchange_id': doc['exchange_id']})
        return _format_exchange(latest, uid), 200, None

    _record_event(doc['loop_id'], uid, 'exchange_started', {'exchange_id': doc['exchange_id']})
    for pid in doc['participant_ids']:
        if str(pid) != uid:
            _notify_once(
                pid,
                'Exchange Progress Update',
                'A participant started their skill contribution in your Skill Loop.',
                'skillloop_progress',
                dedup_key=f'lex_start:{doc["exchange_id"]}:{uid}:{pid}',
            )
    return _format_exchange(updated, uid), 200, None


def complete_contribution(exchange_id, requesting_user_id):
    """Mark the requesting participant's contribution as COMPLETED (idempotent)."""
    col = exchange_repository.get_exchanges_collection()
    doc = col.find_one({'exchange_id': str(exchange_id)})
    if not doc:
        return None, 404, 'Exchange not found.'

    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'

    st = doc.get('status')
    if st in ('COMPLETED', 'CANCELLED', 'DISPUTED'):
        return _format_exchange(doc, uid), 409, f'Cannot update contribution when exchange is {st}.'

    me = next((p for p in doc['participants'] if str(p['user_id']) == uid), None)
    if me and me.get('progress_status') == 'COMPLETED':
        return _format_exchange(doc, uid), 200, None

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {
            'exchange_id': doc['exchange_id'],
            'status': {'$in': ['ACTIVE', 'IN_PROGRESS']},
            'participants': {'$elemMatch': {'user_id': uid, 'progress_status': {'$in': ['NOT_STARTED', 'STARTED']}}},
        },
        {
            '$set': {
                'status': 'IN_PROGRESS',
                'participants.$.progress_status': 'COMPLETED',
                'participants.$.started_at': me.get('started_at') or now_iso,
                'participants.$.completed_at': now_iso,
                'updated_at': now_iso,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        latest = col.find_one({'exchange_id': doc['exchange_id']})
        return _format_exchange(latest, uid), 200, None

    all_done = all(p.get('progress_status') == 'COMPLETED' for p in updated['participants'])
    if all_done:
        updated = col.find_one_and_update(
            {'exchange_id': doc['exchange_id'], 'status': {'$in': ['ACTIVE', 'IN_PROGRESS']}},
            {'$set': {
                'status': 'AWAITING_CONFIRMATION',
                'awaiting_confirmation_at': now_iso,
                'updated_at': now_iso,
            }},
            return_document=ReturnDocument.AFTER,
        ) or col.find_one({'exchange_id': doc['exchange_id']})

        for pid in updated['participant_ids']:
            _notify_once(
                pid,
                'Confirm Exchange Completion',
                'All contributions are complete. Please confirm completion of your Skill Loop exchange.',
                'skillloop_confirm_request',
                dedup_key=f'lex_await_conf:{doc["exchange_id"]}:{pid}',
            )
    else:
        for pid in updated['participant_ids']:
            if str(pid) != uid:
                _notify_once(
                    pid,
                    'Exchange Progress Update',
                    'A participant marked their skill contribution as completed.',
                    'skillloop_progress',
                    dedup_key=f'lex_done:{doc["exchange_id"]}:{uid}:{pid}',
                )

    return _format_exchange(updated, uid), 200, None


def confirm_completion(exchange_id, requesting_user_id):
    """Confirm final exchange completion (idempotent; marks COMPLETED when all confirm)."""
    col = exchange_repository.get_exchanges_collection()
    doc = col.find_one({'exchange_id': str(exchange_id)})
    if not doc:
        return None, 404, 'Exchange not found.'

    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'

    st = doc.get('status')
    if st == 'COMPLETED':
        doc = reconcile_exchange(doc)
        return _format_exchange(doc, uid), 200, None
    if st != 'AWAITING_CONFIRMATION':
        return _format_exchange(doc, uid), 409, f'Exchange must be AWAITING_CONFIRMATION to confirm (current: {st}).'

    me = next((p for p in doc['participants'] if str(p['user_id']) == uid), None)
    if me and me.get('confirmed'):
        doc = reconcile_exchange(doc)
        return _format_exchange(doc, uid), 200, None

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {
            'exchange_id': doc['exchange_id'],
            'status': 'AWAITING_CONFIRMATION',
            'participants': {'$elemMatch': {'user_id': uid, 'confirmed': False}},
        },
        {
            '$set': {
                'participants.$.confirmed': True,
                'participants.$.confirmed_at': now_iso,
                'updated_at': now_iso,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        latest = col.find_one({'exchange_id': doc['exchange_id']})
        return _format_exchange(latest, uid), 200, None

    all_confirmed = all(p.get('confirmed') for p in updated['participants'])
    if all_confirmed:
        final_doc = col.find_one_and_update(
            {'exchange_id': doc['exchange_id'], 'status': 'AWAITING_CONFIRMATION'},
            {'$set': {
                'status': 'COMPLETED',
                'completed_at': now_iso,
                'updated_at': now_iso,
            }},
            return_document=ReturnDocument.AFTER,
        )
        if final_doc:
            _finalize_completed_exchange(col, final_doc, actor_uid=uid, record_event=True)
            return _format_exchange(final_doc, uid), 200, None

    latest = col.find_one({'exchange_id': doc['exchange_id']})
    return _format_exchange(latest, uid), 200, None


def report_dispute(exchange_id, requesting_user_id, reason, description=''):
    """Report an incomplete exchange and transition it to DISPUTED."""
    col = exchange_repository.get_exchanges_collection()
    doc = col.find_one({'exchange_id': str(exchange_id)})
    if not doc:
        return None, 404, 'Exchange not found.'

    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'

    reason_clean = (reason or '').strip()
    if not reason_clean:
        return None, 400, 'Dispute reason is required.'

    st = doc.get('status')
    if st == 'DISPUTED':
        _ensure_dispute_record_and_effects(doc)
        existing_disputes = exchange_repository.list_disputes_for_exchange(doc['exchange_id'])
        if existing_disputes and str(existing_disputes[0].get('reported_by')) == uid:
            return _format_exchange(doc, uid), 200, None
        return _format_exchange(doc, uid), 409, 'Exchange is already DISPUTED.'
    if 'DISPUTED' not in ALLOWED_EXCHANGE_TRANSITIONS.get(st, set()):
        return _format_exchange(doc, uid), 409, f'Cannot report dispute when exchange is {st}.'

    now_iso = _now_iso()
    dispute_id = f'ldisp_{uuid.uuid4().hex[:16]}'
    dispute_doc = {
        'dispute_id': dispute_id,
        'exchange_id': doc['exchange_id'],
        'proposal_id': doc['proposal_id'],
        'reported_by': uid,
        'reason': reason_clean,
        'description': (description or '').strip(),
        'status': 'OPEN',
        'created_at': now_iso,
    }
    updated = col.find_one_and_update(
        {'exchange_id': doc['exchange_id'], 'status': {'$in': ['ACTIVE', 'IN_PROGRESS', 'AWAITING_CONFIRMATION']}},
        {'$set': {
            'status': 'DISPUTED',
            'disputed_at': now_iso,
            'pending_dispute': dispute_doc,
            'updated_at': now_iso,
        }},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        latest = col.find_one({'exchange_id': doc['exchange_id']})
        return _format_exchange(latest, uid), 409, 'Exchange state changed concurrently.'

    _ensure_dispute_record_and_effects(updated)
    _record_event(updated['loop_id'], uid, 'exchange_disputed', {'exchange_id': updated['exchange_id'], 'dispute_id': dispute_id})

    return _format_exchange(updated, uid), 201, None


def cancel_exchange(exchange_id, requesting_user_id):
    """Cancel an ACTIVE or IN_PROGRESS Skill Loop exchange."""
    col = exchange_repository.get_exchanges_collection()
    doc = col.find_one({'exchange_id': str(exchange_id)})
    if not doc:
        return None, 404, 'Exchange not found.'

    uid = str(requesting_user_id)
    if uid not in [str(p) for p in (doc.get('participant_ids') or [])]:
        return None, 403, 'You are not a participant in this exchange.'

    st = doc.get('status')
    if st == 'CANCELLED':
        return _format_exchange(doc, uid), 200, None
    if 'CANCELLED' not in ALLOWED_EXCHANGE_TRANSITIONS.get(st, set()):
        return _format_exchange(doc, uid), 409, f'Cannot cancel exchange in state {st}.'

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {'exchange_id': doc['exchange_id'], 'status': {'$in': ['ACTIVE', 'IN_PROGRESS']}},
        {'$set': {
            'status': 'CANCELLED',
            'cancelled_at': now_iso,
            'cancelled_by': uid,
            'updated_at': now_iso,
        }},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        latest = col.find_one({'exchange_id': doc['exchange_id']})
        return _format_exchange(latest, uid), 409, 'Exchange state changed concurrently.'

    _release_participants(updated['loop_id'], updated['participant_ids'])
    proposal_repository.get_proposals_collection().update_one(
        {'loop_id': updated['proposal_id']},
        {'$set': {'state': 'cancelled', 'updated_at': now_iso}},
    )
    _record_event(updated['loop_id'], uid, 'exchange_cancelled', {'exchange_id': updated['exchange_id']})

    for pid in updated['participant_ids']:
        _notify_once(
            pid,
            'Skill Loop Exchange Cancelled',
            'Your Skill Loop exchange was cancelled by a participant.',
            'skillloop_cancelled',
            dedup_key=f'lex_cancelled:{updated["exchange_id"]}:{pid}',
        )

    return _format_exchange(updated, uid), 200, None
