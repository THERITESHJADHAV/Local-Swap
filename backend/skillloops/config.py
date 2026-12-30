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
