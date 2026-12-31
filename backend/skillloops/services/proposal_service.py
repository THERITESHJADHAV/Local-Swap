"""Step 5: Proposal acceptance, rejection, expiration, and atomic participant commitment."""
import uuid
from datetime import datetime, timezone
from pymongo import ReturnDocument

from ..repositories import profile_repository, proposal_repository
from ..validators import ALLOWED_PROPOSAL_TRANSITIONS
from . import exchange_service
from .discovery_service import (
    _format_candidate_for_user,
    _is_proposed_candidate_still_valid,
)

ACTIONABLE_STATES = {'proposed', 'pending'}


def _now_utc():
    return datetime.now(timezone.utc)


def _now_iso():
    return _now_utc().isoformat()


def _is_expired(doc, now_dt=None):
    expires_at = doc.get('expires_at')
    if not expires_at:
        return False
    now_dt = now_dt or _now_utc()
    try:
        exp_dt = datetime.fromisoformat(expires_at)
        if exp_dt.tzinfo is None:
            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
        return now_dt >= exp_dt
    except Exception:
        return False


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


def expire_if_needed(doc):
    """Lazily transition an expired proposed/pending proposal to 'expired'."""
    if not doc or doc.get('state') not in ACTIONABLE_STATES:
        return doc, False
    if not _is_expired(doc):
        return doc, False

    col = proposal_repository.get_proposals_collection()
    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {'loop_id': doc['loop_id'], 'state': {'$in': list(ACTIONABLE_STATES)}},
        {'$set': {'state': 'expired', 'updated_at': now_iso}},
        return_document=ReturnDocument.AFTER,
    )
    if updated and updated.get('state') == 'expired':
        _record_event(doc['loop_id'], 'system', 'proposal_expired')
        return updated, True
    return col.find_one({'loop_id': doc['loop_id']}), True


def _validate_proposal_skills_and_profiles(doc):
    """
    Revalidate that all participants still exist, are active, are not committed
    to another loop, and still satisfy every directed skill edge.
    Returns (is_valid: bool, reason: str | None).
    """
    members = doc.get('members') or []
    profiles_by_id = {}
    for m in members:
        uid = str(m.get('user_id'))
        prof = profile_repository.get_profile_by_user_id(uid)
        if not prof:
            return False, 'A participant no longer has an active Skill Loop profile.'
        if prof.get('status') != 'active':
            return False, 'A participant has paused their Skill Loop participation.'
        if prof.get('active_loop_id') and prof.get('active_loop_id') != doc.get('loop_id'):
            return False, 'A participant is already committed to another Skill Loop.'
        profiles_by_id[uid] = prof

    if not _is_proposed_candidate_still_valid(
        {**doc, 'state': 'proposed'}, profiles_by_id
    ):
        return False, 'One or more required skills are no longer compatible or available.'

    return True, None


def _mark_invalidated(loop_id, reason):
    col = proposal_repository.get_proposals_collection()
    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {'loop_id': loop_id, 'state': {'$in': list(ACTIONABLE_STATES)}},
        {'$set': {
            'state': 'invalidated',
            'invalidation_reason': reason,
            'updated_at': now_iso,
        }},
        return_document=ReturnDocument.AFTER,
    )
    if updated:
        _record_event(loop_id, 'system', 'proposal_invalidated', {'reason': reason})
    return updated or col.find_one({'loop_id': loop_id})


def _commit_participants_atomically(loop_id, participant_ids):
    """
    Atomically claim active_loop_id=loop_id for every participant in sorted order.
    Marks commit_in_progress on the proposal so crash recovery can detect and heal
    abandoned partial commitments if the process terminates mid-commit.
    """
    col = proposal_repository.get_proposals_collection()
    profiles_col = profile_repository.get_profiles_collection()
    sorted_pids = sorted(str(pid) for pid in participant_ids)
    committed = []
    now_iso = _now_iso()

    col.update_one(
        {'loop_id': loop_id},
        {'$set': {'commit_in_progress': True, 'commit_started_at': now_iso}},
    )

    for pid in sorted_pids:
        res = profiles_col.find_one_and_update(
            {'user_id': pid, 'status': 'active', 'active_loop_id': None},
            {'$set': {'active_loop_id': loop_id, 'updated_at': now_iso}},
            return_document=ReturnDocument.AFTER,
        )
        if not res:
            if committed:
                profiles_col.update_many(
                    {'user_id': {'$in': committed}, 'active_loop_id': loop_id},
                    {'$set': {'active_loop_id': None, 'updated_at': _now_iso()}},
                )
            col.update_one(
                {'loop_id': loop_id},
                {'$set': {'commit_in_progress': False}},
            )
            return False, f'Participant {pid} is unavailable or already committed to another loop.'
        committed.append(pid)

    return True, None


def _rollback_participants(loop_id, participant_ids):
    profiles_col = profile_repository.get_profiles_collection()
    profiles_col.update_many(
        {'user_id': {'$in': [str(p) for p in participant_ids]}, 'active_loop_id': loop_id},
        {'$set': {'active_loop_id': None, 'updated_at': _now_iso()}},
    )
    proposal_repository.get_proposals_collection().update_one(
        {'loop_id': loop_id},
        {'$set': {'commit_in_progress': False}},
    )


def recover_abandoned_commitments(lease_seconds=30, target_loop_id=None):
    """
    Detect and safely recover any abandoned participant commitments left behind by a
    process crash or rollback failure.
    Never releases participants belonging to an accepted/locked/completed proposal.
    """
    profiles_col = profile_repository.get_profiles_collection()
    proposals_col = proposal_repository.get_proposals_collection()
    now_dt = _now_utc()
    now_iso = now_dt.isoformat()

    query = {'active_loop_id': {'$ne': None}}
    if target_loop_id:
        query = {'active_loop_id': str(target_loop_id)}

    locked_profiles = list(profiles_col.find(query, {'user_id': 1, 'active_loop_id': 1}))
    loop_ids = {p['active_loop_id'] for p in locked_profiles if p.get('active_loop_id')}

    # Also check proposals stuck with commit_in_progress=True
    stuck_query = {'commit_in_progress': True}
    if target_loop_id:
        stuck_query['loop_id'] = str(target_loop_id)
    for stuck in proposals_col.find(stuck_query, {'loop_id': 1}):
        if stuck.get('loop_id'):
            loop_ids.add(stuck['loop_id'])

    recovered_loops = []
    for lid in loop_ids:
        doc = proposals_col.find_one({'loop_id': lid})
        if not doc:
            profiles_col.update_many(
                {'active_loop_id': lid},
                {'$set': {'active_loop_id': None, 'updated_at': now_iso}},
            )
            recovered_loops.append(lid)
            continue

        state = doc.get('state')
        if state in ('accepted', 'locked', 'completed'):
            if doc.get('commit_in_progress'):
                proposals_col.update_one({'loop_id': lid}, {'$set': {'commit_in_progress': False}})
            if state == 'accepted':
                exchange_service.create_exchange_for_accepted_proposal(doc)
            continue

        # Respect active in-flight commit lease unless lease_seconds == 0 (forced recovery)
        if lease_seconds > 0 and doc.get('commit_in_progress') and doc.get('commit_started_at'):
            try:
                started = datetime.fromisoformat(doc['commit_started_at'])
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                if (now_dt - started).total_seconds() < lease_seconds:
                    continue
            except Exception:
                pass

        participant_ids = [str(p) for p in (doc.get('participant_ids') or [])]
        members = doc.get('members') or []
        all_accepted = bool(members) and all(m.get('status') == 'accepted' for m in members)

        if state in ACTIONABLE_STATES and all_accepted and participant_ids:
            # Scenario C check: did all participants already get claimed before crash?
            held_count = profiles_col.count_documents({
                'user_id': {'$in': participant_ids},
                'active_loop_id': lid,
            })
            if held_count == len(participant_ids):
                recovered_doc = proposals_col.find_one_and_update(
                    {'loop_id': lid, 'state': {'$in': list(ACTIONABLE_STATES)}},
                    {'$set': {
                        'state': 'accepted',
                        'accepted_at': now_iso,
                        'commit_in_progress': False,
                        'updated_at': now_iso,
                    }},
                    return_document=ReturnDocument.AFTER,
                )
                if recovered_doc:
                    exchange_service.create_exchange_for_accepted_proposal(recovered_doc)
                _record_event(lid, 'system', 'loop_locked', {'recovered': True})
                recovered_loops.append(lid)
                continue

        # Scenario A, B, or E: release partial/abandoned claims
        profiles_col.update_many(
            {'active_loop_id': lid},
            {'$set': {'active_loop_id': None, 'updated_at': now_iso}},
        )
        update_fields = {'commit_in_progress': False, 'updated_at': now_iso}
        if state in ACTIONABLE_STATES and all_accepted:
            update_fields['state'] = 'invalidated'
            update_fields['invalidation_reason'] = 'Interrupted during final commitment; please rediscover.'
        proposals_col.update_one({'loop_id': lid}, {'$set': update_fields})
        recovered_loops.append(lid)

    return recovered_loops


def list_user_proposals(user_id, cycle_lengths=None):
    """List proposals for user_id with crash-recovery, lazy expiration, and stale-check."""
    recover_abandoned_commitments(lease_seconds=30)
    uid = str(user_id)
    docs = proposal_repository.list_proposals_for_user(uid, cycle_lengths=cycle_lengths)
    if not docs:
        return []

    refreshed = []
    for doc in docs:
        doc, _ = expire_if_needed(doc)
        if doc.get('state') in ACTIONABLE_STATES:
            valid, reason = _validate_proposal_skills_and_profiles(doc)
            if not valid:
                doc = _mark_invalidated(doc['loop_id'], reason)
        refreshed.append(_format_candidate_for_user(doc, uid))
    return refreshed


def get_proposal_detail(proposal_id, requesting_user_id):
    """Retrieve a single proposal by loop_id with participant authorization."""
    doc = proposal_repository.get_proposal_by_loop_id(proposal_id)
    if not doc:
        return None, 404, 'Proposal not found.'

    uid = str(requesting_user_id)
    participant_ids = [str(p) for p in (doc.get('participant_ids') or [])]
    if uid not in participant_ids:
        return None, 403, 'You are not a participant in this proposal.'

    doc, _ = expire_if_needed(doc)
    if doc.get('state') in ACTIONABLE_STATES:
        valid, reason = _validate_proposal_skills_and_profiles(doc)
        if not valid:
            doc = _mark_invalidated(doc['loop_id'], reason)

    return _format_candidate_for_user(doc, uid), 200, None


def accept_proposal(proposal_id, requesting_user_id):
    """
    Record acceptance for requesting_user_id.
    If all participants have accepted, atomically commit all participants and confirm the loop.
    Returns (formatted_proposal_or_none, http_status, error_message_or_none).
    """
    col = proposal_repository.get_proposals_collection()
    doc = col.find_one({'loop_id': str(proposal_id)})
    if not doc:
        return None, 404, 'Proposal not found.'

    uid = str(requesting_user_id)
    participant_ids = [str(p) for p in (doc.get('participant_ids') or [])]
    if uid not in participant_ids:
        return None, 403, 'You are not a participant in this proposal.'

    doc, did_expire = expire_if_needed(doc)
    if did_expire or doc.get('state') == 'expired':
        return _format_candidate_for_user(doc, uid), 410, 'This proposal has expired.'

    state = doc.get('state')
    if state == 'accepted':
        exchange_service.create_exchange_for_accepted_proposal(doc)
        return _format_candidate_for_user(doc, uid), 409, 'This proposal is already confirmed.'
    if state == 'rejected':
        return _format_candidate_for_user(doc, uid), 409, 'This proposal has been rejected.'
    if state == 'invalidated':
        return (
            _format_candidate_for_user(doc, uid),
            409,
            doc.get('invalidation_reason') or 'This proposal is no longer available.',
        )
    if state not in ALLOWED_PROPOSAL_TRANSITIONS or 'accepted' not in ALLOWED_PROPOSAL_TRANSITIONS[state]:
        return _format_candidate_for_user(doc, uid), 400, f'Cannot accept proposal in state "{state}".'

    me = next((m for m in doc.get('members', []) if str(m.get('user_id')) == uid), None)
    if not me:
        return None, 403, 'You are not a participant in this proposal.'
    if me.get('status') == 'accepted':
        return _format_candidate_for_user(doc, uid), 409, 'You have already accepted this proposal.'
    if me.get('status') in ('rejected', 'declined'):
        return _format_candidate_for_user(doc, uid), 409, 'You have already rejected this proposal.'

    # Revalidate participants & skills before recording acceptance
    valid, reason = _validate_proposal_skills_and_profiles(doc)
    if not valid:
        inv_doc = _mark_invalidated(doc['loop_id'], reason)
        return _format_candidate_for_user(inv_doc, uid), 409, reason

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {
            'loop_id': doc['loop_id'],
            'state': {'$in': list(ACTIONABLE_STATES)},
            'members': {'$elemMatch': {'user_id': uid, 'status': 'pending'}},
        },
        {
            '$set': {
                'members.$.status': 'accepted',
                'members.$.responded_at': now_iso,
                'updated_at': now_iso,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if not updated:
        latest = col.find_one({'loop_id': doc['loop_id']})
        return _format_candidate_for_user(latest, uid), 409, 'Proposal state changed concurrently; please refresh.'

    _record_event(doc['loop_id'], uid, 'proposal_accepted')

    # Check if all participants have now accepted
    all_accepted = all(m.get('status') == 'accepted' for m in (updated.get('members') or []))
    if not all_accepted:
        if updated.get('state') == 'proposed':
            updated = col.find_one_and_update(
                {'loop_id': doc['loop_id'], 'state': 'proposed'},
                {'$set': {'state': 'pending', 'updated_at': _now_iso()}},
                return_document=ReturnDocument.AFTER,
            ) or col.find_one({'loop_id': doc['loop_id']})
        return _format_candidate_for_user(updated, uid), 200, None

    # Final acceptance: atomically commit all participants, then mark proposal accepted
    ok, commit_err = _commit_participants_atomically(doc['loop_id'], participant_ids)
    if not ok:
        inv_doc = _mark_invalidated(doc['loop_id'], commit_err)
        return _format_candidate_for_user(inv_doc, uid), 409, commit_err

    final_doc = col.find_one_and_update(
        {'loop_id': doc['loop_id'], 'state': {'$in': list(ACTIONABLE_STATES)}},
        {'$set': {
            'state': 'accepted',
            'accepted_at': _now_iso(),
            'commit_in_progress': False,
            'updated_at': _now_iso(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    if not final_doc:
        _rollback_participants(doc['loop_id'], participant_ids)
        latest = col.find_one({'loop_id': doc['loop_id']})
        return _format_candidate_for_user(latest, uid), 409, 'Proposal could not be confirmed due to a concurrent update.'

    _record_event(doc['loop_id'], uid, 'loop_locked', {'participant_ids': participant_ids})
    exchange = exchange_service.create_exchange_for_accepted_proposal(final_doc)
    formatted = _format_candidate_for_user(final_doc, uid)
    formatted['exchange_id'] = exchange.get('exchange_id')
    return formatted, 200, None


def reject_proposal(proposal_id, requesting_user_id):
    """
    Record rejection for requesting_user_id and immediately close the proposal as 'rejected'.
    """
    col = proposal_repository.get_proposals_collection()
    doc = col.find_one({'loop_id': str(proposal_id)})
    if not doc:
        return None, 404, 'Proposal not found.'

    uid = str(requesting_user_id)
    participant_ids = [str(p) for p in (doc.get('participant_ids') or [])]
    if uid not in participant_ids:
        return None, 403, 'You are not a participant in this proposal.'

    doc, did_expire = expire_if_needed(doc)
    if did_expire or doc.get('state') == 'expired':
        return _format_candidate_for_user(doc, uid), 410, 'This proposal has expired.'

    state = doc.get('state')
    if state == 'accepted':
        return _format_candidate_for_user(doc, uid), 409, 'Confirmed proposals cannot be rejected.'
    if state == 'rejected':
        return _format_candidate_for_user(doc, uid), 409, 'This proposal has already been rejected.'
    if state == 'invalidated':
        return _format_candidate_for_user(doc, uid), 409, 'This proposal is no longer available.'
    if state not in ACTIONABLE_STATES:
        return _format_candidate_for_user(doc, uid), 400, f'Cannot reject proposal in state "{state}".'

    now_iso = _now_iso()
    updated = col.find_one_and_update(
        {
            'loop_id': doc['loop_id'],
            'state': {'$in': list(ACTIONABLE_STATES)},
            'members': {'$elemMatch': {'user_id': uid, 'status': 'pending'}},
        },
        {
            '$set': {
                'members.$.status': 'rejected',
                'members.$.responded_at': now_iso,
                'state': 'rejected',
                'rejected_by': uid,
                'updated_at': now_iso,
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if not updated:
        latest = col.find_one({'loop_id': doc['loop_id']})
        return _format_candidate_for_user(latest, uid), 409, 'You have already responded or the proposal state changed.'

    _record_event(doc['loop_id'], uid, 'proposal_rejected')
    return _format_candidate_for_user(updated, uid), 200, None
