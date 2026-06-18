from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from audit.models import OperationLog

class Command(BaseCommand):
    help = '清理超过指定天数的操作日志'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=180,
            help='保留日志的天数，默认180天'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='仅显示将要删除的日志数量，不实际删除'
        )
    
    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry-run']
        
        cutoff_date = timezone.now() - timedelta(days=days)
        old_logs = OperationLog.objects.filter(timestamp__lt=cutoff_date)
        count = old_logs.count()
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(f'发现 {count} 条超过 {days} 天的日志将被删除')
            )
        else:
            deleted_count, _ = old_logs.delete()
            self.stdout.write(
                self.style.SUCCESS(f'成功删除 {deleted_count} 条过期日志')
            )