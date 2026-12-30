"""Development management command to test semantic similarity and alias rules between two skill labels."""
from django.core.management.base import BaseCommand
from skillloops.config import EMBEDDING_MODEL_NAME, SKILL_SIMILARITY_THRESHOLD
from skillloops.services.similarity_service import compare_skill_pair


class Command(BaseCommand):
    help = 'Compare two skill labels using alias resolution, block rules, and sentence embeddings.'

    def add_arguments(self, parser):
        parser.add_argument('teaching_skill', type=str, help='First skill label (teaching)')
        parser.add_argument('learning_skill', type=str, help='Second skill label (learning)')

    def handle(self, *args, **options):
        teach = options['teaching_skill']
        learn = options['learning_skill']

        result = compare_skill_pair(teach, learn)
        sim_display = (
            f"{result['similarity_score']:.4f}"
            if result['similarity_score'] is not None
            else 'N/A'
        )

        self.stdout.write(f"Teaching skill: {result['teaching_skill']} (canonical: '{result['canonical_teaching_skill']}')")
        self.stdout.write(f"Learning skill: {result['learning_skill']} (canonical: '{result['canonical_learning_skill']}')")
        self.stdout.write(f"Model: {EMBEDDING_MODEL_NAME}")
        self.stdout.write(f"Method: {result['matching_method']}")
        self.stdout.write(f"Similarity: {sim_display}")
        self.stdout.write(f"Threshold: {SKILL_SIMILARITY_THRESHOLD}")
        self.stdout.write(f"Compatible: {'Yes' if result['is_compatible'] else 'No'}")
        self.stdout.write(f"Reason: {result['reason']}")
