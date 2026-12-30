"""Management command to backfill missing or outdated skill embeddings on swap_profiles."""
from datetime import datetime, timezone
from django.core.management.base import BaseCommand
from skillloops.config import EMBEDDING_MODEL_NAME
from skillloops.repositories.profile_repository import get_profiles_collection
from skillloops.services.embedding_service import (
    is_valid_embedding,
    refresh_skill_embeddings,
)
from skillloops.services.normalization import normalize_skill_tag
from skillloops.services.skill_rules import resolve_canonical_skill


class Command(BaseCommand):
    help = 'Backfill missing, invalid, or outdated skill embeddings on swap_profiles.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Inspect profiles and report what would be updated without writing to MongoDB.',
        )

    def _skill_needs_backfill(self, skill):
        expected_canonical = resolve_canonical_skill(skill.get('normalized_tag') or skill.get('label', ''))
        return (
            skill.get('embedding_model') != EMBEDDING_MODEL_NAME
            or skill.get('canonical_tag') != expected_canonical
            or not is_valid_embedding(skill.get('embedding'))
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        col = get_profiles_collection()
        profiles = list(col.find())

        total_profiles = len(profiles)
        updated_profiles = 0
        total_cache_hits = 0
        total_generated = 0
        total_failed = 0

        self.stdout.write(f'Scanning {total_profiles} swap_profiles (dry_run={dry_run})...')

        for profile in profiles:
            teach = profile.get('teach_skills') or []
            learn = profile.get('learn_skills') or []

            # Ensure normalized_tag exists if missing
            for s in teach + learn:
                if not s.get('normalized_tag') and s.get('label'):
                    s['normalized_tag'] = normalize_skill_tag(s['label'])

            needs = any(self._skill_needs_backfill(s) for s in teach + learn)
            if not needs:
                continue

            if dry_run:
                missing_count = sum(1 for s in teach + learn if self._skill_needs_backfill(s))
                self.stdout.write(
                    f"  [DRY-RUN] user_id={profile.get('user_id')}: {missing_count} skill(s) need embeddings"
                )
                updated_profiles += 1
                continue

            updated_doc, stats = refresh_skill_embeddings(profile, previous_profile=profile)
            total_cache_hits += stats['cache_hits']
            total_generated += stats['generated']
            total_failed += stats['failed']

            col.update_one(
                {'_id': profile['_id']},
                {'$set': {
                    'teach_skills': updated_doc.get('teach_skills', []),
                    'learn_skills': updated_doc.get('learn_skills', []),
                    'updated_at': datetime.now(timezone.utc).isoformat(),
                }},
            )
            updated_profiles += 1
            self.stdout.write(
                f"  Updated user_id={profile.get('user_id')} "
                f"(cache_hits={stats['cache_hits']}, generated={stats['generated']}, failed={stats['failed']})"
            )

        self.stdout.write(self.style.SUCCESS(
            f'Backfill complete. profiles_updated={updated_profiles}, '
            f'cache_hits={total_cache_hits}, generated={total_generated}, failed={total_failed}'
        ))
