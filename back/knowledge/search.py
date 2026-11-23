"""知识库全文检索：中文二元组/英文词切分 + 倒排索引 + BM25 相关度排序。

不依赖数据库扩展（SQLite/PostgreSQL 同一套实现）：
- 入库：按条目重建 `KnowledgePosting`（正文/标题/标签分列词频）与文档长度；
- 检索：词项扩展（同义词/停用词）→ 倒排召回 → BM25 打分 → 标题/短语加权 → 摘要。
"""
import math
import re
from collections import Counter

from .models import KnowledgeEntry, KnowledgePosting

CJK_RUN = re.compile(r'[\u4e00-\u9fff]+')
ALNUM = re.compile(r'[a-z0-9]+')
_TAG = re.compile(r'<[^>]+>')
_NON_WORD = re.compile(r'[^\w\u4e00-\u9fff]+')

BM25_K1 = 1.5
BM25_B = 0.75
FIELD_TITLE_WEIGHT = 3
FIELD_TAG_WEIGHT = 2


def normalize_text(*parts):
    """归一化检索文本：小写、去标点、保留中英文数字与单字。"""
    raw = ' '.join(str(p or '') for p in parts).lower()
    raw = _TAG.sub(' ', raw)
    raw = _NON_WORD.sub(' ', raw)
    return re.sub(r'\s+', ' ', raw).strip()


def tokenize(text):
    """切词：中文按单字 + 二元组，英文/数字按整词。"""
    normalized = normalize_text(text)
    tokens = []
    for match in CJK_RUN.finditer(normalized):
        run = match.group(0)
        tokens.extend(run[i:i + 1] for i in range(len(run)))
        tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
    tokens.extend(ALNUM.findall(normalized))
    return tokens


def index_entry(entry):
    """重建单个条目的倒排索引与文档长度。"""
    from .models import KnowledgeIndex

    title_tokens = tokenize(entry.title)
    tag_tokens = tokenize(entry.tags or '')
    body_tokens = tokenize(entry.content or '')
    extra_tokens = tokenize(
        ' '.join([
            entry.category.name if entry.category_id else '',
            entry.get_entry_type_display(),
        ])
    )
    total = Counter(title_tokens + tag_tokens + body_tokens + extra_tokens)
    title_counts = Counter(title_tokens)
    tag_counts = Counter(tag_tokens)
    KnowledgePosting.objects.filter(entry=entry).delete()
    KnowledgePosting.objects.bulk_create([
        KnowledgePosting(
            entry=entry, term=term, tf=freq,
            title_tf=title_counts.get(term, 0), tag_tf=tag_counts.get(term, 0),
        )
        for term, freq in total.items()
    ])
    KnowledgeIndex.objects.update_or_create(
        entry=entry,
        defaults={
            'search_text': normalize_text(
                entry.title, entry.content, entry.tags,
                entry.category.name if entry.category_id else '',
                entry.get_entry_type_display(),
            ),
            'keywords': (entry.tags or '')[:500],
            'token_count': sum(total.values()),
            'title_token_count': len(title_tokens),
        },
    )


def rebuild_all(entries=None):
    """重建全部（或指定）条目的索引，返回条目数。"""
    qs = entries if entries is not None else KnowledgeEntry.objects.all()
    count = 0
    for entry in qs.iterator():
        index_entry(entry)
        count += 1
    return count


def query_terms(query, *, expand_terms=None, stopwords=()):
    """把查询展开为去重词项：同义词扩展后再切词。"""
    raw_terms = expand_terms(query) if expand_terms else (query or '').lower().split()
    terms = []
    for raw in raw_terms:
        if not raw or raw in stopwords:
            continue
        for token in tokenize(raw):
            if token in stopwords or token in terms:
                continue
            terms.append(token)
    return terms


def _highlight(plain, raw_terms, width, *, tokens=False):
    """在归一化文本中定位首个命中词并截取片段；未命中返回 None。

    tokens=False 只匹配完整词，tokens=True 时退化到分词（含单字）。
    """
    lowered = plain.lower()
    hit = -1
    hit_term = ''
    candidates = []
    for term in raw_terms:
        needle = (term or '').strip().lower()
        if needle:
            candidates.append(needle)
    if tokens:
        for term in raw_terms:
            if term:
                candidates.extend(tokenize(term))
    # 优先最长匹配，避免只命中单字
    for needle in sorted(set(candidates), key=len, reverse=True):
        pos = lowered.find(needle)
        if pos >= 0 and (hit < 0 or pos < hit):
            hit, hit_term = pos, needle
    if hit < 0:
        return None
    start = max(0, hit - width // 2)
    end = min(len(plain), hit + len(hit_term) + width // 2)
    snippet = plain[start:end]
    pos = snippet.lower().find(hit_term)
    if pos >= 0:
        snippet = (
            snippet[:pos] + '【' + snippet[pos:pos + len(hit_term)] + '】'
            + snippet[pos + len(hit_term):]
        )
    return ('…' if start > 0 else '') + snippet + ('…' if end < len(plain) else '')


def _snippet(entry, raw_terms, width=60):
    """生成纯文本摘要：优先正文命中，其次标题；用【】标出命中词。"""
    body = normalize_text((entry.content or '').strip())
    title = normalize_text(entry.title)
    for tokens in (False, True):
        for text in (body, title):
            if not text:
                continue
            matched = _highlight(text, raw_terms, width, tokens=tokens)
            if matched:
                return matched
    if body:
        return body[:width] + ('…' if len(body) > width else '')
    return title[:width] + ('…' if len(title) > width else '')


def search(query, *, category=None, include_archived=False, limit=200,
           expand_terms=None, stopwords=()):
    """BM25 检索，返回 [{entry, score, snippet, matched}] 按相关度倒序。"""
    from django.db.models import Avg, Q

    qs = KnowledgeEntry.objects.select_related('category', 'index')
    if not include_archived:
        qs = qs.filter(status=KnowledgeEntry.Status.PUBLISHED)
    if category is not None:
        qs = qs.filter(Q(category=category) | Q(category__parent=category))
    terms = query_terms(query, expand_terms=expand_terms, stopwords=stopwords)
    if not terms:
        return []

    stats = qs.aggregate(avg_len=Avg('index__token_count'))
    total_docs = qs.count()
    avg_len = float(stats['avg_len'] or 0) or 1.0

    scores = {}
    matched = {}
    posting_rows = list(
        KnowledgePosting.objects.filter(term__in=terms, entry__in=qs)
        .values('term', 'entry_id', 'tf', 'title_tf', 'tag_tf')
    )
    doc_lengths = {
        row['id']: (row['index__token_count'] or 1)
        for row in qs.values('id', 'index__token_count')
    }
    # 词项文档频率（entry+term 唯一，逐条计数即为 df）
    df = Counter(row['term'] for row in posting_rows)
    for row in posting_rows:
        term = row['term']
        n = df.get(term, 0)
        if not n:
            continue
        idf = math.log(1 + (total_docs - n + 0.5) / (n + 0.5))
        tf = row['tf'] + FIELD_TITLE_WEIGHT * row['title_tf'] + FIELD_TAG_WEIGHT * row['tag_tf']
        dl = doc_lengths.get(row['entry_id'], 1)
        denom = tf + BM25_K1 * (1 - BM25_B + BM25_B * dl / avg_len)
        scores[row['entry_id']] = scores.get(row['entry_id'], 0.0) + idf * tf * (BM25_K1 + 1) / denom
        matched.setdefault(row['entry_id'], set()).add(term)

    if not scores:
        return []

    entries = {e.pk: e for e in qs.filter(pk__in=list(scores))}
    phrase = normalize_text(query).replace(' ', '')
    raw_terms = expand_terms(query) if expand_terms else (query or '').lower().split()
    results = []
    for entry_id, score in scores.items():
        entry = entries.get(entry_id)
        if entry is None:
            continue
        if phrase:
            title_norm = normalize_text(entry.title).replace(' ', '')
            text_norm = (entry.index.search_text if hasattr(entry, 'index') else '').replace(' ', '')
            if phrase in title_norm:
                score += 3.0
            elif phrase in text_norm:
                score += 1.0
        results.append({
            'entry': entry,
            'score': round(score, 6),
            'snippet': _snippet(entry, raw_terms),
            'matched': sorted(matched.get(entry_id, ())),
        })
    results.sort(key=lambda row: (-row['score'], -row['entry'].view_count, -row['entry'].pk))
    return results[:limit]