"""知识库服务（M4-10）：条目/分类/索引/检索/评论/同义词。"""
import re

from django.db import transaction
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.utils import timezone

from core.services import next_number

from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    KnowledgePosting,
    StopWord,
    Synonym,
)
from .search import index_entry, normalize_text, search

_SPLIT = re.compile(r'[\s,，;；、/|]+')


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
    index_entry(entry)


def rebuild_all_indexes():
    """全量重建倒排索引（管理命令/条目批量导入后使用）。"""
    from .search import rebuild_all

    return rebuild_all()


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


def _active_stopwords():
    return set(StopWord.objects.filter(is_active=True).values_list('word', flat=True))


def search_ranked(query='', *, category=None, include_archived=False, limit=200):
    """BM25 检索并返回带分数/摘要的结果列表（entry 实例上带 search_score/search_snippet）。"""
    if not (query or '').strip():
        return []
    rows = search(
        query, category=category, include_archived=include_archived, limit=limit,
        expand_terms=expand_terms, stopwords=_active_stopwords(),
    )
    for row in rows:
        row['entry'].search_score = row['score']
        row['entry'].search_snippet = row['snippet']
        row['entry'].search_matched = row['matched']
    return rows


def search_entries(query='', *, category=None, include_archived=False, limit=200):
    """相关度有序的条目 QuerySet（保留 BM25 顺序，供分页与列表复用）。"""
    if not (query or '').strip():
        qs = KnowledgeEntry.objects.select_related('category')
        if not include_archived:
            qs = qs.filter(status=KnowledgeEntry.Status.PUBLISHED)
        if category is not None:
            qs = qs.filter(Q(category=category) | Q(category__parent=category))
        return qs.order_by('-view_count', '-updated_at')
    rows = search_ranked(
        query, category=category, include_archived=include_archived, limit=limit,
    )
    ids = [row['entry'].pk for row in rows]
    if not ids:
        return KnowledgeEntry.objects.none()
    ordering = Case(
        *[When(pk=pk, then=Value(pos)) for pos, pk in enumerate(ids)],
        output_field=IntegerField(),
    )
    return KnowledgeEntry.objects.select_related('category').filter(pk__in=ids).order_by(ordering)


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
        'terms': KnowledgePosting.objects.values('term').distinct().count(),
        'postings': KnowledgePosting.objects.count(),
    }
