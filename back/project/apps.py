from django.apps import AppConfig


class ProjectConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'project'
    verbose_name = '项目管理'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import ProjectIssuePostingAdapter, TimeExpensePostingAdapter

        register_posting_adapter('project_issue', ProjectIssuePostingAdapter())
        register_posting_adapter('time_expense', TimeExpensePostingAdapter())
