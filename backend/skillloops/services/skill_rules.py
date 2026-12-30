"""Deterministic skill alias mapping and blocked incompatible pair rules."""
from .normalization import normalize_skill_tag

# Maps normalized alias -> canonical lowercase skill name.
# Special characters like ++, #, and . are preserved by normalize_skill_tag.
SKILL_ALIASES = {
    'react.js': 'react',
    'reactjs': 'react',
    'react': 'react',
    'node.js': 'node.js',
    'nodejs': 'node.js',
    'js': 'javascript',
    'javascript': 'javascript',
    'ts': 'typescript',
    'typescript': 'typescript',
    'ml': 'machine learning',
    'machine learning': 'machine learning',
    'ai': 'artificial intelligence',
    'artificial intelligence': 'artificial intelligence',
    'dl': 'deep learning',
    'deep learning': 'deep learning',
    'sql': 'structured query language',
    'structured query language': 'structured query language',
    'c++': 'c plus plus',
    'c plus plus': 'c plus plus',
    'ui design': 'user interface design',
    'user interface design': 'user interface design',
    'ux design': 'user experience design',
    'user experience design': 'user experience design',
    'seo': 'search engine optimization',
    'search engine optimization': 'search engine optimization',
    'watercolour painting': 'watercolor painting',
    'watercolor painting': 'watercolor painting',
    'python programming': 'python',
    'python': 'python',
    'html5': 'html',
    'html': 'html',
    'css3': 'css',
    'css': 'css',
}

# Symmetric pairs that must never be treated as compatible even if embeddings are close.
# Stored using canonical lowercase names.
INCOMPATIBLE_SKILL_PAIRS = {
    frozenset({'acoustic guitar', 'electric guitar'}),
    frozenset({'java', 'javascript'}),
    frozenset({'machine learning', 'deep learning'}),
    frozenset({'graphic design', 'ui/ux design'}),
    frozenset({'graphic design', 'user interface design'}),
    frozenset({'graphic design', 'user experience design'}),
    frozenset({'programming', 'python'}),
    frozenset({'web development', 'frontend development'}),
    frozenset({'photography', 'portrait photography'}),
    frozenset({'cooking', 'italian baking'}),
}


def resolve_canonical_skill(label_or_tag):
    """Normalize a skill name and resolve it through the alias dictionary."""
    normalized = normalize_skill_tag(label_or_tag)
    if not normalized:
        return ''
    return SKILL_ALIASES.get(normalized, normalized)


def is_blocked_pair(canonical_a, canonical_b):
    """Return True if two canonical skills are explicitly marked incompatible."""
    if not canonical_a or not canonical_b or canonical_a == canonical_b:
        return False
    return frozenset({canonical_a, canonical_b}) in INCOMPATIBLE_SKILL_PAIRS
