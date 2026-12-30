"""Centralized configuration for Skill Loops embeddings and similarity matching."""
import os

EMBEDDING_MODEL_NAME = os.getenv(
    'SKILLLOOP_EMBEDDING_MODEL',
    'sentence-transformers/all-MiniLM-L6-v2',
)
EMBEDDING_MODEL_VERSION = os.getenv(
    'SKILLLOOP_EMBEDDING_VERSION',
    'all-MiniLM-L6-v2-v1',
)
EMBEDDING_DIMENSIONS = 384
EMBEDDING_DEVICE = 'cpu'

SKILL_SIMILARITY_THRESHOLD = float(os.getenv('SKILL_SIMILARITY_THRESHOLD', '0.75'))

# Step 3: Two-person loop scoring weights (must sum to 1.0)
LOOP_SCORE_WEIGHT_BOTTLENECK = 0.50
LOOP_SCORE_WEIGHT_AVERAGE = 0.30
LOOP_SCORE_WEIGHT_RELIABILITY = 0.10
LOOP_SCORE_WEIGHT_LEVEL = 0.10
LOOP_PROPOSAL_TTL_DAYS = 7

# Step 4: Multi-person cycle discovery limits
MIN_MULTI_CYCLE_LENGTH = 3
MAX_MULTI_CYCLE_LENGTH = 5
VALID_DISCOVERY_CYCLE_LENGTHS = {2, 3, 4, 5}
MAX_DFS_EXPANSIONS = int(os.getenv('SKILLLOOP_MAX_DFS_EXPANSIONS', '5000'))
MAX_CANDIDATES_PER_REQUEST = int(os.getenv('SKILLLOOP_MAX_CANDIDATES', '25'))
