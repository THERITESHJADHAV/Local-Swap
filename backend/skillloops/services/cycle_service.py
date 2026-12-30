"""Bounded DFS cycle discovery and deterministic cycle canonicalization."""
import hashlib
from ..config import (
    MAX_CANDIDATES_PER_REQUEST,
    MAX_DFS_EXPANSIONS,
    MAX_MULTI_CYCLE_LENGTH,
    MIN_MULTI_CYCLE_LENGTH,
)


def canonicalize_cycle(cycle_nodes):
    """
    Normalize a directed cycle by rotating it so the lexicographically smallest
    user_id is first, while preserving the exact directed edge order.
    Example:
      [B, C, A] -> (A, B, C)
      [C, A, B] -> (A, B, C)
      [A, C, B] -> (A, C, B)  (distinct from (A, B, C))
    """
    if not cycle_nodes:
        return ()
    min_idx = min(range(len(cycle_nodes)), key=lambda i: str(cycle_nodes[i]))
    rotated = cycle_nodes[min_idx:] + cycle_nodes[:min_idx]
    return tuple(str(n) for n in rotated)


def make_multi_person_loop_id(cycle_nodes):
    """Generate a deterministic unique loop_id for a directed cycle of length >= 3."""
    canonical = canonicalize_cycle(cycle_nodes)
    joined = '->'.join(canonical)
    digest = hashlib.sha256(joined.encode('utf-8')).hexdigest()[:16]
    return f'loop{len(canonical)}_{digest}'


def find_cycles_in_scc(
    scc_nodes,
    adjacency_list,
    start_user_id=None,
    min_len=MIN_MULTI_CYCLE_LENGTH,
    max_len=MAX_MULTI_CYCLE_LENGTH,
    allowed_lengths=None,
    max_expansions=MAX_DFS_EXPANSIONS,
    max_cycles=MAX_CANDIDATES_PER_REQUEST,
):
    """
    Discover simple directed cycles of length min_len..max_len within a single SCC
    using bounded DFS with search-budget and candidate-count safeguards.
    Returns (cycles: list[tuple[str, ...]], truncated: bool).
    """
    scc_set = set(scc_nodes)
    if len(scc_set) < min_len:
        return [], False

    if start_user_id is not None and str(start_user_id) not in scc_set:
        return [], False

    allowed_set = set(allowed_lengths) if allowed_lengths is not None else set(range(min_len, max_len + 1))
    effective_max = max((l for l in allowed_set if min_len <= l <= max_len), default=0)
    if effective_max < min_len:
        return [], False

    start_nodes = [str(start_user_id)] if start_user_id is not None else sorted(str(n) for n in scc_set)

    found_canonical = set()
    cycles = []
    expansions = 0
    truncated = False

    for root in start_nodes:
        if truncated:
            break

        path = [root]
        in_path = {root}

        def dfs(current):
            nonlocal expansions, truncated
            if truncated:
                return

            if expansions >= max_expansions or len(cycles) >= max_cycles:
                truncated = True
                return

            neighbors = adjacency_list.get(current, {})
            path_len = len(path)

            # Check if we can close a cycle back to root
            if path_len in allowed_set and root in neighbors:
                canonical = canonicalize_cycle(path)
                if canonical not in found_canonical:
                    found_canonical.add(canonical)
                    cycles.append(canonical)
                    if len(cycles) >= max_cycles:
                        truncated = True
                        return

            # Stop exploring deeper if we reached max allowed length
            if path_len >= effective_max:
                return

            for nxt in neighbors:
                if nxt not in scc_set or nxt in in_path:
                    continue
                expansions += 1
                if expansions >= max_expansions:
                    truncated = True
                    return
                path.append(nxt)
                in_path.add(nxt)
                dfs(nxt)
                in_path.remove(nxt)
                path.pop()
                if truncated:
                    return

        dfs(root)

    return cycles, truncated
