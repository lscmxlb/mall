"""重建知识库倒排索引（BM25 全文检索）。"""
from django.core.management.base import BaseCommand

from knowledge.search import rebuild_all


class Command(BaseCommand):
    help = '重建知识库倒排索引（KnowledgeIndex + KnowledgePosting）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--entry', type=int, default=None, help='只重建指定条目 ID',
        )

    def handle(self, *args, **options):
        from knowledge.models import KnowledgeEntry

        entries = None
        if options.get('entry'):
            entries = KnowledgeEntry.objects.filter(pk=options['entry'])
            if not entries.exists():
                self.stderr.write(f'条目不存在：{options["entry"]}')
                return
        count = rebuild_all(entries)
        self.stdout.write(self.style.SUCCESS(f'已重建 {count} 个条目的索引'))