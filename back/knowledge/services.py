"""知识库服务（M4-10）：条目/分类/索引/检索/评论/同义词。"""
import re

from django.db import transaction
from django.db.models import Q, F
from django.utils import timezone

from core.services import next_number

from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    KnowledgeIndex,
    StopWord,
    Synonym,
)

_SPLIT = re.compile(r'[\s,，;；、/|]+')


def normalize_text(*parts):
    """归一化检索文本：小写、去标点、保留中英文数字与单字。"""
    raw = ' '.join(str(p or '') for p in parts).lower()
    raw = re.sub(r'<[^>]+>', ' ', raw)
    raw = re.sub(r'[^\w\u4e00-\u9fff]+', ' ', raw)
    return re.sub(r'\s+', ' ', raw).strip()


# ---------------------------------------------------------------------------
# 分类
# ---------------------------------------------------------------------------

def create_category(*, code, name, parent=None, description='', sort_order=0):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('分类编码与名称不能为空')
    if parent is not None and parent.parent_id is not None:
        raise ValueError('知识分类最多两级')
    return KnowledgeCategory.objects.update_or_create(
        code=code,
        defaults={
            'name': name.strip()[:100], 'parent': parent,
            'description': (description or '')[:300],
            'sort_order': sort_order or 0, 'is_active': True,
        },
    )[0]


def update_category(category, **fields):
    if 'parent' in fields and fields['parent'] is not None:
        parent = fields['parent']
        if parent.pk == category.pk:
            raise ValueError('上级分类不能是自己')
        if parent.parent_id is not None:
            raise ValueError('知识分类最多两级')
        if category.children.exists():
            raise ValueError('存在子分类时不能调整上级')
    for key in ('name', 'description', 'sort_order', 'is_active', 'parent'):
        if key in fields:
            setattr(category, key, fields[key])
    category.save()
    return category


def delete_category(category):
    if category.children.exists():
        raise ValueError('请先处理子分类')
    if category.entries.exists():
        raise ValueError('分类下存在知识条目')
    category.delete()


# ---------------------------------------------------------------------------
# 条目
# ---------------------------------------------------------------------------

@transaction.atomic
def create_entry(*, title, category=None, entry_type=KnowledgeEntry.EntryType.ARTICLE,
                 content='', tags='', source_url='', operator=None):
    if not (title or '').strip():
        raise ValueError('标题不能为空')
    if entry_type not in KnowledgeEntry.EntryType.values:
        raise ValueError('条目类型不合法')
    entry = KnowledgeEntry.objects.create(
        code=next_number('knowledge_entry'), title=title.strip()[:200],
        category=category, entry_type=entry_type, content=content or '',
        tags=(tags or '')[:300], source_url=(source_url or '')[:500],
        created_by=operator,
    )
    rebuild_index(entry)
    return entry


@transaction.atomic
def update_entry(entry, **fields):
    if fields.get('title') is not None and not str(fields['title']).strip():
        raise ValueError('标题不能为空')
    if fields.get('entry_type') and fields['entry_type'] not in KnowledgeEntry.EntryType.values:
        raise ValueError('条目类型不合法')
    for key in ('title', 'category', 'entry_type', 'content', 'tags', 'source_url'):
        if key in fields:
            setattr(entry, key, fields[key])
    entry.save()
    rebuild_index(entry)
    return entry


def rebuild_index(entry):
    search_text = normalize_text(
        entry.title, entry.content, entry.tags,
        entry.category.name if entry.category_id else '',
        entry.get_entry_type_display(),
    )
    KnowledgeIndex.objects.update_or_create(
        entry=entry,
        defaults={'search_text': search_text, 'keywords': (entry.tags or '')[:500]},
    )


def publish_entry(entry):
    if entry.status == KnowledgeEntry.Status.PUBLISHED:
        return entry
    entry.status = KnowledgeEntry.Status.PUBLISHED
    entry.published_at = timezone.now()
    entry.save(update_fields=['status', 'published_at', 'updated_at'])
    rebuild_index(entry)
    return entry


def archive_entry(entry):
    entry.status = KnowledgeEntry.Status.ARCHIVED
    entry.save(update_fields=['status', 'updated_at'])
    return entry


def delete_entry(entry):
    entry.delete()


def expand_terms(query):
    """去掉停用词并扩展同义词。"""
    terms = [t for t in _SPLIT.split((query or '').lower()) if t]
    stops = set(StopWord.objects.filter(is_active=True).values_list('word', flat=True))
    result = []
    seen = set()
    for term in terms:
        if term in stops:
            continue
        candidates = [term]
        for syn in Synonym.objects.filter(is_active=True):
            alternatives = syn.alternatives()
            if term == syn.term.lower() or term in alternatives:
                candidates.extend([syn.term.lower()] + alternatives)
        for cand in candidates:
            if cand and cand not in seen:
                seen.add(cand)
                result.append(cand)
    return result


def search_entries(query='', *, category=None, include_archived=False):
    qs = KnowledgeEntry.objects.select_related('category')
    if not include_archived:
        qs = qs.filter(status=KnowledgeEntry.Status.PUBLISHED)
    if category is not None:
        qs = qs.filter(Q(category=category) | Q(category__parent=category))
    terms = expand_terms(query)
    if terms:
        condition = Q()
        for term in terms:
            condition |= (
                Q(title__icontains=term)
                | Q(tags__icontains=term)
                | Q(index__search_text__icontains=term)
            )
        qs = qs.filter(condition)
    return qs.distinct().order_by('-view_count', '-updated_at')


def record_view(entry):
    KnowledgeEntry.objects.filter(pk=entry.pk).update(view_count=F('view_count') + 1)
    entry.refresh_from_db(fields=['view_count'])


# ---------------------------------------------------------------------------
# 评论 / 同义词 / 停用词
# ---------------------------------------------------------------------------

def add_comment(entry, body, *, is_internal=False, operator=None):
    if not (body or '').strip():
        raise ValueError('评论内容不能为空')
    return KnowledgeComment.objects.create(
        entry=entry, body=body.strip(), is_internal=is_internal, created_by=operator,
    )


def delete_comment(comment):
    comment.delete()


def save_synonym(*, term, synonyms):
    term = (term or '').strip().lower()
    if not term or not (synonyms or '').strip():
        raise ValueError('词与同义词不能为空')
    return Synonym.objects.update_or_create(
        term=term,
        defaults={'synonyms': synonyms.strip()[:500], 'is_active': True},
    )[0]


def delete_synonym(row):
    row.delete()


def save_stopword(word):
    word = (word or '').strip().lower()
    if not word:
        raise ValueError('停用词不能为空')
    return StopWord.objects.update_or_create(
        word=word, defaults={'is_active': True})[0]


def delete_stopword(row):
    row.delete()


def knowledge_stats():
    return {
        'categories': KnowledgeCategory.objects.filter(is_active=True).count(),
        'entries': KnowledgeEntry.objects.count(),
        'published': KnowledgeEntry.objects.filter(
            status=KnowledgeEntry.Status.PUBLISHED).count(),
        'drafts': KnowledgeEntry.objects.filter(
            status=KnowledgeEntry.Status.DRAFT).count(),
        'comments': KnowledgeComment.objects.count(),
    }
