"""In-memory directed skill graph builder for Skill Loops."""
from .profile_service import compute_eligibility
from .similarity_service import compare_teaching_to_learning


def _find_skill_level(skills, label):
    """Look up the level of a matched skill by label."""
    for s in (skills or []):
        if s.get('label') == label:
            return s.get('level', 'Intermediate')
    return 'Intermediate'


def build_directed_skill_graph(profiles, focus_user_id=None):
    """
    Build an in-memory directed graph over eligible Skill Loop profiles.
    - Nodes: eligible user_id -> profile
    - Directed edge A -> B: A teaches a skill compatible with what B wants to learn.
    - When focus_user_id is provided, only evaluates edges involving focus_user_id.
    """
    eligible_nodes = {}
    for p in (profiles or []):
        uid = str(p.get('user_id') or '')
        if not uid:
            continue
        eligible, _ = compute_eligibility(p)
        if eligible:
            eligible_nodes[uid] = p

    adjacency_list = {uid: {} for uid in eligible_nodes}
    user_ids = list(eligible_nodes.keys())

    for uid_a in user_ids:
        profile_a = eligible_nodes[uid_a]
        for uid_b in user_ids:
            if uid_a == uid_b:
                continue
            if focus_user_id and uid_a != focus_user_id and uid_b != focus_user_id:
                continue

            profile_b = eligible_nodes[uid_b]
            match = compare_teaching_to_learning(profile_a, profile_b)
            if not match.get('has_match'):
                continue

            adjacency_list[uid_a][uid_b] = {
                'from_user_id': uid_a,
                'to_user_id': uid_b,
                'teaching_skill': match['teaching_skill'],
                'learning_skill': match['learning_skill'],
                'canonical_teaching_skill': match['canonical_teaching_skill'],
                'canonical_learning_skill': match['canonical_learning_skill'],
                'similarity': float(match['skill_similarity']),
                'matching_method': match['matching_method'],
                'reason': match['reason'],
                'teaching_level': _find_skill_level(profile_a.get('teach_skills'), match['teaching_skill']),
                'learning_level': _find_skill_level(profile_b.get('learn_skills'), match['learning_skill']),
            }

    return {
        'nodes': eligible_nodes,
        'adjacency_list': adjacency_list,
    }
