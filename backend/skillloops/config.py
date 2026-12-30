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
