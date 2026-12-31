"""Two-person and multi-person (3–5) Skill Loop discovery service."""
from datetime import datetime, timedelta, timezone
from localswap.db import get_collection
from users.auth import id_filter, serialize_doc
from ..config import (
    LOOP_PROPOSAL_EXPIRATION_HOURS,
    MAX_CANDIDATES_PER_REQUEST,
    MAX_DFS_EXPANSIONS,
    MAX_MULTI_CYCLE_LENGTH,
    MIN_MULTI_CYCLE_LENGTH,
    VALID_DISCOVERY_CYCLE_LENGTHS,
)
from ..repositories import profile_repository, proposal_repository
from .cycle_service import find_cycles_in_scc, make_multi_person_loop_id
from .graph_service import build_directed_skill_graph
from .normalization import normalize_skill_tag
from .scc_service import filter_multi_person_sccs, find_strongly_connected_components
from .scoring_service import compute_multi_person_score, compute_two_person_score
from .similarity_service import compare_skill_pair

LOOP_TYPE_BY_LENGTH = {
    2: 'two_person',
    3: 'three_person',
    4: 'four_person',
    5: 'five_person',
}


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


def _rotate_members_for_viewer(members, viewer_user_id):
    """Rotate ordered cycle members so viewer_user_id is first when present."""
    uid = str(viewer_user_id)
    for i, m in enumerate(members):
        if str(m.get('user_id')) == uid:
            return members[i:] + members[:i]
    return members


def _format_candidate_for_user(doc, viewer_user_id, users_map=None):
    """Format a persisted loop_proposals candidate safely for the requesting user."""
    out = serialize_doc(doc)
    uid = str(viewer_user_id)
    members = _rotate_members_for_viewer(out.get('members') or [], uid)

    all_ids = [str(m.get('user_id')) for m in members if m.get('user_id')]
    if users_map is None:
        users_map = _batch_fetch_public_users(all_ids)

    ordered_sequence = []
    for m in members:
        mid = str(m.get('user_id'))
        pub = users_map.get(mid, {'_id': mid, 'display_name': 'Member', 'avatar_url': ''})
        resp_status = m.get('status', 'pending')
        ordered_sequence.append({
            **pub,
            'user_id': mid,
            'is_you': mid == uid,
            'gives_skill': m.get('gives_skill'),
            'receives_skill': m.get('receives_skill'),
            'edge_weight': m.get('edge_weight'),
            'matching_method': m.get('matching_method'),
            'status': resp_status,
            'response': resp_status,
            'responded_at': m.get('responded_at'),
        })

    me = next((m for m in members if str(m.get('user_id')) == uid), None)
    partner = next((m for m in members if str(m.get('user_id')) != uid), None)
    partner_id = str(partner.get('user_id')) if partner else ''
    partner_public = users_map.get(partner_id, {'_id': partner_id, 'display_name': 'Member', 'avatar_url': ''})

    total_participants = len(members)
    accepted_count = sum(1 for m in members if m.get('status') == 'accepted')
    pending_count = sum(1 for m in members if m.get('status') == 'pending')
    progress_percent = round((accepted_count / total_participants) * 100) if total_participants else 0
    my_response = me.get('status', 'pending') if me else None
    state = out.get('state', 'proposed')
    can_respond = state in ('proposed', 'pending') and my_response == 'pending'

    out['proposal_id'] = out.get('loop_id') or out.get('_id')
    out['ordered_sequence'] = ordered_sequence
    out['total_participants'] = total_participants
    out['accepted_count'] = accepted_count
    out['pending_count'] = pending_count
    out['progress_percent'] = progress_percent
    out['my_response'] = my_response
    out['can_respond'] = can_respond
    out['you_teach'] = me.get('gives_skill') if me else None
    out['you_receive'] = me.get('receives_skill') if me else None
    out['your_outgoing_score'] = me.get('edge_weight') if me else None
    out['partner_outgoing_score'] = partner.get('edge_weight') if partner else None
    out['partner'] = partner_public
    return out


def _validate_cycle_lengths(cycle_lengths):
    """Validate and normalize requested cycle_lengths."""
    if cycle_lengths is None:
        return [2, 3, 4, 5]
    if not isinstance(cycle_lengths, (list, tuple, set)) or len(cycle_lengths) == 0:
        raise ValueError('cycle_lengths must be a non-empty list of integers in [2, 3, 4, 5].')
    cleaned = []
    for val in cycle_lengths:
        if isinstance(val, bool) or not isinstance(val, int) or val not in VALID_DISCOVERY_CYCLE_LENGTHS:
            raise ValueError('Each cycle_length must be an integer in {2, 3, 4, 5}.')
        if val not in cleaned:
            cleaned.append(val)
    return sorted(cleaned)


def _build_two_person_candidate(uid_a, uid_b, edge_ab, edge_ba, nodes, now_iso, expires_iso):
    if str(uid_a) < str(uid_b):
        first_id, second_id = uid_a, uid_b
        edge_12, edge_21 = edge_ab, edge_ba
    else:
        first_id, second_id = uid_b, uid_a
        edge_12, edge_21 = edge_ba, edge_ab

    loop_id = make_two_person_loop_id(first_id, second_id)
    scores = compute_two_person_score(edge_12, edge_21, nodes[first_id], nodes[second_id])
    explanation = (
        f"{edge_12['teaching_skill']} ↔ {edge_21['teaching_skill']} "
        f"({edge_12['matching_method']} {round(scores['score_a_to_b'] * 100)}%, "
        f"{edge_21['matching_method']} {round(scores['score_b_to_a'] * 100)}%)"
    )

    return {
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
        'average_similarity': scores['breakdown']['average_similarity'],
        'bottleneck_score': scores['bottleneck_score'],
        'composite_score': scores['composite_score'],
        'score_breakdown': scores['breakdown'],
        'match_explanation': explanation,
        'state': 'proposed',
        'expires_at': expires_iso,
        'created_at': now_iso,
        'updated_at': now_iso,
    }


def _build_multi_person_candidate(cycle, adj, nodes, now_iso, expires_iso):
    k = len(cycle)
    loop_id = make_multi_person_loop_id(cycle)
    edges = []
    for i in range(k):
        u_from = cycle[i]
        u_to = cycle[(i + 1) % k]
        edges.append(adj[u_from][u_to])

    scores = compute_multi_person_score(edges, [nodes[u] for u in cycle])
    directional_map = {}
    members = []
    exchanges_desc = []

    for i in range(k):
        u_curr = cycle[i]
        u_next = cycle[(i + 1) % k]
        out_edge = edges[i]
        in_edge = edges[(i - 1) % k]

        directional_map[f'{u_curr}_to_{u_next}'] = round(out_edge['similarity'], 4)
        members.append({
            'user_id': u_curr,
            'gives_skill': out_edge['teaching_skill'],
            'receives_skill': in_edge['teaching_skill'],
            'canonical_gives': out_edge['canonical_teaching_skill'],
            'canonical_receives': in_edge['canonical_teaching_skill'],
            'edge_weight': round(out_edge['similarity'], 4),
            'matching_method': out_edge['matching_method'],
            'status': 'pending',
            'responded_at': None,
        })
        exchanges_desc.append(f"{out_edge['teaching_skill']} ({round(out_edge['similarity'] * 100)}%)")

    explanation = f"{k}-person loop: " + " → ".join(exchanges_desc)

    return {
        'loop_id': loop_id,
        'loop_type': LOOP_TYPE_BY_LENGTH[k],
        'cycle_length': k,
        'participant_ids': list(cycle),
        'members': members,
        'directional_scores': directional_map,
        'average_similarity': scores['average_similarity'],
        'bottleneck_score': scores['bottleneck_score'],
        'composite_score': scores['composite_score'],
        'score_breakdown': scores['breakdown'],
        'match_explanation': explanation,
        'state': 'proposed',
        'expires_at': expires_iso,
        'created_at': now_iso,
        'updated_at': now_iso,
    }


def discover_loops(
    requesting_user_id=None,
    cycle_lengths=None,
    max_expansions=MAX_DFS_EXPANSIONS,
    max_candidates=MAX_CANDIDATES_PER_REQUEST,
):
    """
    Discover valid two-person and multi-person (3–5) Skill Loops across eligible profiles,
    score them, and idempotently persist candidates in loop_proposals.
    """
    lengths = _validate_cycle_lengths(cycle_lengths)
    focus_uid = str(requesting_user_id) if requesting_user_id else None

    eligible_profiles = profile_repository.list_eligible_profiles()
    need_multi = any(l >= MIN_MULTI_CYCLE_LENGTH for l in lengths)

    # Multi-person discovery needs full SCC edges; 2-person only needs focus_uid edges.
    graph = build_directed_skill_graph(
        eligible_profiles,
        focus_user_id=None if need_multi else focus_uid,
    )
    nodes = graph['nodes']
    adj = graph['adjacency_list']

    if focus_uid and focus_uid not in nodes:
        proposal_repository.invalidate_stale_candidates(focus_uid, set(), cycle_lengths=lengths)
        return {'discovered_count': 0, 'truncated': False, 'candidates': []}

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_iso = (now + timedelta(hours=LOOP_PROPOSAL_EXPIRATION_HOURS)).isoformat()

    seen_loop_ids = set()
    persisted = []
    truncated = False

    # 1. Two-person reciprocal discovery
    if 2 in lengths:
        for uid_a, edges_from_a in adj.items():
            for uid_b, edge_ab in edges_from_a.items():
                if len(persisted) >= max_candidates:
                    truncated = True
                    break
                edge_ba = adj.get(uid_b, {}).get(uid_a)
                if not edge_ba:
                    continue
                if focus_uid and focus_uid not in (uid_a, uid_b):
                    continue
                loop_id = make_two_person_loop_id(uid_a, uid_b)
                if loop_id in seen_loop_ids:
                    continue
                seen_loop_ids.add(loop_id)
                cand_doc = _build_two_person_candidate(
                    uid_a, uid_b, edge_ab, edge_ba, nodes, now_iso, expires_iso
                )
                persisted.append(proposal_repository.upsert_loop_candidate(cand_doc))
            if truncated:
                break

    # 2. Multi-person (3-5) discovery via Tarjan SCC + Bounded DFS
    multi_lengths = [l for l in lengths if MIN_MULTI_CYCLE_LENGTH <= l <= MAX_MULTI_CYCLE_LENGTH]
    if multi_lengths and not truncated:
        sccs = filter_multi_person_sccs(
            find_strongly_connected_components(adj),
            min_size=MIN_MULTI_CYCLE_LENGTH,
        )
        for scc in sccs:
            if focus_uid and focus_uid not in scc:
                continue
            remaining = max(0, max_candidates - len(persisted))
            if remaining == 0:
                truncated = True
                break
            cycles, scc_truncated = find_cycles_in_scc(
                scc,
                adj,
                start_user_id=focus_uid,
                min_len=MIN_MULTI_CYCLE_LENGTH,
                max_len=MAX_MULTI_CYCLE_LENGTH,
                allowed_lengths=multi_lengths,
                max_expansions=max_expansions,
                max_cycles=remaining,
            )
            if scc_truncated:
                truncated = True
            for cycle in cycles:
                loop_id = make_multi_person_loop_id(cycle)
                if loop_id in seen_loop_ids:
                    continue
                seen_loop_ids.add(loop_id)
                cand_doc = _build_multi_person_candidate(cycle, adj, nodes, now_iso, expires_iso)
                persisted.append(proposal_repository.upsert_loop_candidate(cand_doc))

    if focus_uid:
        proposal_repository.invalidate_stale_candidates(focus_uid, seen_loop_ids, cycle_lengths=lengths)

    persisted.sort(key=lambda d: d.get('composite_score', 0), reverse=True)

    if focus_uid:
        all_partner_ids = [
            pid for d in persisted for pid in (d.get('participant_ids') or [])
        ]
        users_map = _batch_fetch_public_users(all_partner_ids)
        active_persisted = [
            d for d in persisted
            if d.get('state') in ('proposed', 'pending', 'accepted')
        ]
        formatted = [_format_candidate_for_user(d, focus_uid, users_map) for d in active_persisted]
        return {'discovered_count': len(formatted), 'truncated': truncated, 'candidates': formatted}

    return {
        'discovered_count': len(persisted),
        'truncated': truncated,
        'candidates': [serialize_doc(d) for d in persisted],
    }


def discover_two_person_loops(requesting_user_id=None):
    """Backward-compatible wrapper for discovering only two-person reciprocal loops."""
    return discover_loops(requesting_user_id=requesting_user_id, cycle_lengths=[2])


def _is_proposed_candidate_still_valid(doc, profiles_by_id):
    """Verify every participant is still eligible and every directed edge is still compatible."""
    if doc.get('state') != 'proposed':
        return True
    members = doc.get('members') or []
    k = len(members)
    if k < 2:
        return False

    for m in members:
        if str(m.get('user_id')) not in profiles_by_id:
            return False

    for i in range(k):
        curr = members[i]
        nxt = members[(i + 1) % k]
        p_curr = profiles_by_id[str(curr['user_id'])]
        p_nxt = profiles_by_id[str(nxt['user_id'])]

        gives_norm = normalize_skill_tag(curr.get('gives_skill') or '')
        receives_norm = normalize_skill_tag(nxt.get('receives_skill') or '')

        curr_teach = next(
            (s for s in p_curr.get('teach_skills', []) if normalize_skill_tag(s.get('label') or '') == gives_norm),
            None,
        )
        nxt_learn = next(
            (s for s in p_nxt.get('learn_skills', []) if normalize_skill_tag(s.get('label') or '') == receives_norm),
            None,
        )
        if not curr_teach or not nxt_learn:
            return False
        if not compare_skill_pair(curr_teach, nxt_learn).get('is_compatible'):
            return False

    return True


def get_user_candidates(user_id, cycle_lengths=None):
    """Retrieve persisted loop candidates for the authenticated user, filtering stale ones."""
    uid = str(user_id)
    docs = proposal_repository.list_proposals_for_user(uid, cycle_lengths=cycle_lengths)
    if not docs:
        return []

    profiles_by_id = {
        str(p['user_id']): p
        for p in profile_repository.list_eligible_profiles()
    }

    active_docs = [
        d for d in docs
        if _is_proposed_candidate_still_valid(d, profiles_by_id)
    ]

    all_ids = [
        pid
        for d in active_docs
        for pid in (d.get('participant_ids') or [])
    ]
    users_map = _batch_fetch_public_users(all_ids)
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
