"""Skill normalization utilities for Skill Loops."""
import re


def clean_skill_label(label):
    """Trim leading/trailing whitespace and collapse repeated spaces."""
    if not isinstance(label, str):
        return ''
    return re.sub(r'\s+', ' ', label).strip()


def normalize_skill_tag(label):
    """
    Normalize a skill label for deterministic matching and deduplication.

    Examples:
    - " Python " -> "python"
    - "REACT JS" -> "react js"
    - "Machine   Learning" -> "machine learning"
    """
    cleaned = clean_skill_label(label)
    return cleaned.lower()


def deduplicate_skill_entries(entries):
    """
    Deduplicate normalized skill entries by normalized_tag while preserving
    the first occurrence's display label.
    """
    seen = set()
    unique = []
    for entry in entries:
        tag = entry.get('normalized_tag', '')
        if not tag or tag in seen:
            continue
        seen.add(tag)
        unique.append(entry)
    return unique
