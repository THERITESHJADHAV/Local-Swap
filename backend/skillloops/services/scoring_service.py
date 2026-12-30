"""Transparent scoring for two-person reciprocal Skill Loops."""
from ..config import (
    LOOP_SCORE_WEIGHT_AVERAGE,
    LOOP_SCORE_WEIGHT_BOTTLENECK,
    LOOP_SCORE_WEIGHT_LEVEL,
    LOOP_SCORE_WEIGHT_RELIABILITY,
    SKILL_SIMILARITY_THRESHOLD,
)

_LEVEL_RANK = {'Beginner': 1, 'Intermediate': 2, 'Advanced': 3}


def _level_alignment(teach_level, learn_level):
    """Score how well teacher proficiency meets learner target level (0.85–1.0)."""
    t_rank = _LEVEL_RANK.get(teach_level, 2)
    l_rank = _LEVEL_RANK.get(learn_level, 1)
    if t_rank >= l_rank:
        return 1.0
    return 0.85 if (l_rank - t_rank) == 1 else 0.70


def compute_two_person_score(edge_ab, edge_ba, profile_a, profile_b):
    """
    Compute directional and composite scores for a valid A <-> B reciprocal loop.
    Both directions must independently meet SKILL_SIMILARITY_THRESHOLD.
    """
    sim_ab = float(edge_ab['similarity'])
    sim_ba = float(edge_ba['similarity'])

    if sim_ab < SKILL_SIMILARITY_THRESHOLD or sim_ba < SKILL_SIMILARITY_THRESHOLD:
        raise ValueError('Both directional similarities must meet the similarity threshold.')

    bottleneck_score = round(min(sim_ab, sim_ba), 4)
    average_similarity = round((sim_ab + sim_ba) / 2.0, 4)

    rel_a = float(profile_a.get('reliability_score') if profile_a.get('reliability_score') is not None else 0.5)
    rel_b = float(profile_b.get('reliability_score') if profile_b.get('reliability_score') is not None else 0.5)
    reliability_avg = round(max(0.0, min(1.0, (rel_a + rel_b) / 2.0)), 4)

    align_ab = _level_alignment(edge_ab.get('teaching_level'), edge_ab.get('learning_level'))
    align_ba = _level_alignment(edge_ba.get('teaching_level'), edge_ba.get('learning_level'))
    level_alignment = round((align_ab + align_ba) / 2.0, 4)

    composite_score = round(
        LOOP_SCORE_WEIGHT_BOTTLENECK * bottleneck_score
        + LOOP_SCORE_WEIGHT_AVERAGE * average_similarity
        + LOOP_SCORE_WEIGHT_RELIABILITY * reliability_avg
        + LOOP_SCORE_WEIGHT_LEVEL * level_alignment,
        4,
    )

    return {
        'score_a_to_b': round(sim_ab, 4),
        'score_b_to_a': round(sim_ba, 4),
        'bottleneck_score': bottleneck_score,
        'composite_score': composite_score,
        'breakdown': {
            'average_similarity': average_similarity,
            'reliability_avg': reliability_avg,
            'level_alignment': level_alignment,
        },
    }
