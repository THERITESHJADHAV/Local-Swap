"""Tarjan's Strongly Connected Components (SCC) algorithm for Skill Loops."""


def find_strongly_connected_components(adjacency_list):
    """
    Find all Strongly Connected Components in a directed graph using Tarjan's algorithm.
    Args:
        adjacency_list: dict mapping node_id -> dict/iterable of neighbor node_ids.
    Returns:
        List of SCCs, where each SCC is a list of node_ids.
    """
    if not adjacency_list:
        return []

    index_counter = 0
    indices = {}
    lowlink = {}
    stack = []
    on_stack = set()
    sccs = []

    def strongconnect(node):
        nonlocal index_counter
        indices[node] = index_counter
        lowlink[node] = index_counter
        index_counter += 1
        stack.append(node)
        on_stack.add(node)

        for neighbor in adjacency_list.get(node, ()):
            if neighbor not in adjacency_list:
                continue
            if neighbor not in indices:
                strongconnect(neighbor)
                if lowlink[neighbor] < lowlink[node]:
                    lowlink[node] = lowlink[neighbor]
            elif neighbor in on_stack:
                if indices[neighbor] < lowlink[node]:
                    lowlink[node] = indices[neighbor]

        if lowlink[node] == indices[node]:
            component = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == node:
                    break
            sccs.append(component)

    for node in adjacency_list:
        if node not in indices:
            strongconnect(node)

    return sccs


def filter_multi_person_sccs(sccs, min_size=3):
    """Return only SCCs with at least min_size participants."""
    return [comp for comp in sccs if len(comp) >= min_size]
