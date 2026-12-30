"""Two-person reciprocal Skill Loop discovery service."""
from datetime import datetime, timedelta, timezone
from localswap.db import get_collection
from users.auth import id_filter, serialize_doc
from ..config import LOOP_PROPOSAL_TTL_DAYS
from ..repositories import profile_repository, proposal_repository
from .graph_service import build_directed_skill_graph
from .scoring_service import compute_two_person_score


def make_two_person_loop_id(user_id_a, user_id_b):
    """Deterministic unique loop ID for an unordered pair of users."""
    a, b = sorted([str(user_id_a), str(user_id_b)])
    return f'loop2_{a}_{b}'


def _batch_fetch_public_users(user_ids):
    """Fetch public display fields for a list of user_ids in one MongoDB query."""
    if not user_ids:
        return {}
    filters = [id_filter(uid)['_id'] for uid in set(user_ids)]
    raw_ids = []
    for f in filters:
        if isinstance(f, dict) and '$in' in f:
            raw_ids.extend(f['$in'])
        else:
            raw_ids.append(f)

    cursor = get_collection('users').find(
        {'_id': {'$in': raw_ids}},
        {'display_name': 1, 'avatar_url': 1, 'location_name': 1, 'level': 1, 'rating': 1, 'is_verified': 1},
    )
    out = {}
    for u in cursor:
        out[str(u['_id'])] = {
            '_id': str(u['_id']),
            'display_name': u.get('display_name', 'Member'),
            'avatar_url': u.get('avatar_url', ''),
            'location_name': u.get('location_name', ''),
            'level': u.get('level', ''),
            'rating': u.get('rating', 0),
            'is_verified': bool(u.get('is_verified', False)),
        }
    return out


def _format_candidate_for_user(doc, viewer_user_id, users_map=None):
    """Format a persisted loop_proposals candidate safely for the requesting user."""
    out = serialize_doc(doc)
    uid = str(viewer_user_id)
    members = out.get('members') or []
    me = next((m for m in members if str(m.get('user_id')) == uid), None)
    partner = next((m for m in members if str(m.get('user_id')) != uid), None)

    partner_id = str(partner.get('user_id')) if partner else ''
    if users_map is None:
        users_map = _batch_fetch_public_users([partner_id] if partner_id else [])

    partner_public = users_map.get(partner_id, {'_id': partner_id, 'display_name': 'Member', 'avatar_url': ''})

    out['you_teach'] = me.get('gives_skill') if me else None
    out['you_receive'] = me.get('receives_skill') if me else None
    out['your_outgoing_score'] = me.get('edge_weight') if me else None
    out['partner_outgoing_score'] = partner.get('edge_weight') if partner else None
    out['partner'] = partner_public
    return out


def discover_two_person_loops(requesting_user_id=None):
    """
    Discover valid reciprocal two-person Skill Loops across eligible profiles,
    score them, and idempotently persist candidates in loop_proposals.
    """
    focus_uid = str(requesting_user_id) if requesting_user_id else None
    eligible_profiles = profile_repository.list_eligible_profiles()
    graph = build_directed_skill_graph(eligible_profiles, focus_user_id=focus_uid)

    nodes = graph['nodes']
    adj = graph['adjacency_list']

    if focus_uid and focus_uid not in nodes:
        proposal_repository.invalidate_stale_two_person_candidates(focus_uid, set())
        return {'discovered_count': 0, 'candidates': []}

    seen_loop_ids = set()
    persisted = []
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_iso = (now + timedelta(days=LOOP_PROPOSAL_TTL_DAYS)).isoformat()

    for uid_a, edges_from_a in adj.items():
        for uid_b, edge_ab in edges_from_a.items():
            # Require reciprocal edge B -> A
            edge_ba = adj.get(uid_b, {}).get(uid_a)
            if not edge_ba:
                continue

            if focus_uid and focus_uid not in (uid_a, uid_b):
                continue

            loop_id = make_two_person_loop_id(uid_a, uid_b)
            if loop_id in seen_loop_ids:
                continue
            seen_loop_ids.add(loop_id)

            # Canonicalize member ordering by sorted user_id for deterministic storage
            if str(uid_a) < str(uid_b):
                first_id, second_id = uid_a, uid_b
                edge_12, edge_21 = edge_ab, edge_ba
            else:
                first_id, second_id = uid_b, uid_a
                edge_12, edge_21 = edge_ba, edge_ab

            scores = compute_two_person_score(
                edge_12, edge_21, nodes[first_id], nodes[second_id]
            )

            explanation = (
                f"{edge_12['teaching_skill']} ↔ {edge_21['teaching_skill']} "
                f"({edge_12['matching_method']} {round(scores['score_a_to_b'] * 100)}%, "
                f"{edge_21['matching_method']} {round(scores['score_b_to_a'] * 100)}%)"
            )

            candidate_doc = {
                'loop_id': loop_id,
                'loop_type': 'two_person',
                'cycle_length': 2,
                'participant_ids': [first_id, second_id],
                'members': [
                    {
                        'user_id': first_id,
                        'gives_skill': edge_12['teaching_skill'],
                        'receives_skill': edge_21['teaching_skill'],
                        'canonical_gives': edge_12['canonical_teaching_skill'],
                        'canonical_receives': edge_21['canonical_teaching_skill'],
                        'edge_weight': scores['score_a_to_b'],
                        'matching_method': edge_12['matching_method'],
                        'status': 'pending',
                        'responded_at': None,
                    },
                    {
                        'user_id': second_id,
                        'gives_skill': edge_21['teaching_skill'],
                        'receives_skill': edge_12['teaching_skill'],
                        'canonical_gives': edge_21['canonical_teaching_skill'],
                        'canonical_receives': edge_12['canonical_teaching_skill'],
                        'edge_weight': scores['score_b_to_a'],
                        'matching_method': edge_21['matching_method'],
                        'status': 'pending',
                        'responded_at': None,
                    },
                ],
                'directional_scores': {
                    f'{first_id}_to_{second_id}': scores['score_a_to_b'],
                    f'{second_id}_to_{first_id}': scores['score_b_to_a'],
                },
                'bottleneck_score': scores['bottleneck_score'],
                'composite_score': scores['composite_score'],
                'score_breakdown': scores['breakdown'],
                'match_explanation': explanation,
                'state': 'proposed',
                'expires_at': expires_iso,
                'created_at': now_iso,
                'updated_at': now_iso,
            }

            saved = proposal_repository.upsert_two_person_candidate(candidate_doc)
            persisted.append(saved)

    persisted.sort(key=lambda d: d.get('composite_score', 0), reverse=True)

    if focus_uid:
        proposal_repository.invalidate_stale_two_person_candidates(focus_uid, seen_loop_ids)
        partner_ids = [
            pid
            for d in persisted
            for pid in d.get('participant_ids', [])
            if pid != focus_uid
        ]
        users_map = _batch_fetch_public_users(partner_ids)
        formatted = [_format_candidate_for_user(d, focus_uid, users_map) for d in persisted]
        return {'discovered_count': len(formatted), 'candidates': formatted}

    return {'discovered_count': len(persisted), 'candidates': [serialize_doc(d) for d in persisted]}


def get_user_candidates(user_id):
    """Retrieve persisted loop candidates for the authenticated user, filtering stale ones."""
    uid = str(user_id)
    docs = proposal_repository.list_proposals_for_user(uid)
    if not docs:
        return []

    eligible_ids = {
        str(p['user_id'])
        for p in profile_repository.list_eligible_profiles()
    }
    active_docs = [
        d for d in docs
        if d.get('state') != 'proposed'
        or all(str(pid) in eligible_ids for pid in (d.get('participant_ids') or []))
    ]

    partner_ids = [
        pid
        for d in active_docs
        for pid in (d.get('participant_ids') or [])
        if str(pid) != uid
    ]
    users_map = _batch_fetch_public_users(partner_ids)
    return [_format_candidate_for_user(d, uid, users_map) for d in active_docs]


def get_candidate_detail(loop_id, requesting_user_id):
    """Retrieve detailed candidate info, enforcing participant-only access."""
    doc = proposal_repository.get_proposal_by_loop_id(loop_id)
    if not doc:
        return None, 'not_found'
    uid = str(requesting_user_id)
    participant_ids = [str(p) for p in (doc.get('participant_ids') or [])]
    if uid not in participant_ids:
        return None, 'forbidden'
    return _format_candidate_for_user(doc, uid), 'ok'
