"""解析 mysqldump 文本，仅取迁移需要的建表列顺序与扩展 INSERT 数据。"""

import gzip
import re
from decimal import Decimal, InvalidOperation

_CREATE_RE = re.compile(r'^CREATE TABLE\s+`([^`]+)`', re.IGNORECASE)
_INSERT_RE = re.compile(r'^INSERT\s+(?:IGNORE\s+)?INTO\s+`([^`]+)`', re.IGNORECASE)
_COLUMN_RE = re.compile(r'^\s*`([^`]+)`\s')
_INT_RE = re.compile(r'^[+-]?\d+$')
_DECIMAL_RE = re.compile(r'^[+-]?(?:\d+\.\d*|\.\d+|\d+e[+-]?\d+)$', re.IGNORECASE)

_ESCAPES = {
    '0': '\0', 'b': '\b', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a',
}


class SqlDumpError(ValueError):
    pass


def _open_dump(path):
    if str(path).endswith('.gz'):
        return gzip.open(path, 'rt', encoding='utf-8', errors='replace')
    return open(path, 'r', encoding='utf-8', errors='replace')


def _convert(token, quoted):
    if quoted:
        return token
    upper = token.upper()
    if upper == 'NULL':
        return None
    if _INT_RE.match(token):
        return int(token)
    if _DECIMAL_RE.match(token):
        try:
            return Decimal(token)
        except InvalidOperation:
            pass
    return token


def _parse_tuple(text, start):
    """从 start 的 '(' 开始解析一行值，返回 (values, next_index)。"""
    if start >= len(text) or text[start] != '(':
        raise SqlDumpError(f'期望 "("，位置 {start}')
    i = start + 1
    n = len(text)
    values = []
    token = []
    quoted = False
    quote_char = None

    while i < n:
        ch = text[i]
        if quote_char:
            if ch == '\\':
                if i + 1 >= n:
                    token.append('\\')
                    i += 1
                    continue
                nxt = text[i + 1]
                token.append(_ESCAPES.get(nxt, nxt))
                i += 2
                continue
            if ch == quote_char:
                if i + 1 < n and text[i + 1] == quote_char:
                    token.append(quote_char)
                    i += 2
                    continue
                quote_char = None
                i += 1
                continue
            token.append(ch)
            i += 1
            continue

        if ch in ("'", '"'):
            quoted = True
            quote_char = ch
            i += 1
            continue
        if ch == ',':
            values.append(_convert(''.join(token).strip(), quoted))
            token = []
            quoted = False
            i += 1
            continue
        if ch == ')':
            values.append(_convert(''.join(token).strip(), quoted))
            return values, i + 1
        if ch.isspace():
            i += 1
            continue
        token.append(ch)
        i += 1

    raise SqlDumpError('INSERT 值列表未闭合')


def parse_values(text, columns):
    """解析 INSERT ... VALUES 后的一组元组。"""
    match = re.search(r'\bVALUES\b', text, re.IGNORECASE)
    if not match:
        raise SqlDumpError('INSERT 语句缺少 VALUES')
    i = match.end()
    n = len(text)
    rows = []
    while i < n:
        while i < n and (text[i].isspace() or text[i] == ','):
            i += 1
        if i >= n or text[i] == ';':
            break
        if text[i] != '(':
            raise SqlDumpError(f'VALUES 后存在无法识别的字符：{text[i:i + 30]!r}')
        values, i = _parse_tuple(text, i)
        if len(values) != len(columns):
            raise SqlDumpError(
                f'列数不匹配：期望 {len(columns)}，实际 {len(values)}，值 {values[:3]!r}'
            )
        rows.append(dict(zip(columns, values)))
    return rows


def load_dump(path, wanted_tables=None):
    """返回 {表名: [行dict]}；wanted_tables 为空时加载全部表。"""
    wanted = set(wanted_tables) if wanted_tables else None
    columns = {}
    data = {}
    current_create = None
    insert_buffer = []
    quote_char = None

    with _open_dump(path) as fh:
        for raw_line in fh:
            line = raw_line.rstrip('\n')

            if current_create is not None:
                if line.startswith(')'):
                    current_create = None
                else:
                    match = _COLUMN_RE.match(line)
                    if match:
                        columns.setdefault(current_create, []).append(match.group(1))
                continue

            create_match = _CREATE_RE.match(line)
            if create_match:
                table = create_match.group(1)
                current_create = table
                columns[table] = []
                continue

            if insert_buffer:
                insert_buffer.append(line)
                if _statement_ends(insert_buffer):
                    _consume_insert(insert_buffer, columns, data, wanted)
                    insert_buffer = []
                continue

            insert_match = _INSERT_RE.match(line)
            if insert_match:
                table = insert_match.group(1)
                if wanted is not None and table not in wanted:
                    continue
                if table not in columns:
                    raise SqlDumpError(f'表 {table} 的 INSERT 早于 CREATE TABLE')
                insert_buffer = [line]
                if not _statement_ends(insert_buffer):
                    continue
                _consume_insert(insert_buffer, columns, data, wanted)
                insert_buffer = []

    if insert_buffer:
        raise SqlDumpError('文件结束时仍有未闭合的 INSERT 语句')
    if wanted is not None:
        missing = wanted - set(data)
        for table in missing:
            data[table] = []
    return data, columns


def _statement_ends(lines):
    """判断缓冲区最后是否出现引号外的分号。"""
    in_quote = None
    escaped = False
    for line in lines:
        for ch in line:
            if escaped:
                escaped = False
                continue
            if ch == '\\':
                escaped = True
                continue
            if in_quote:
                if ch == in_quote:
                    in_quote = None
                continue
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == ';':
                return True
    return False


def _consume_insert(buffer, columns, data, wanted):
    text = '\n'.join(buffer)
    match = _INSERT_RE.match(text)
    if not match:
        return
    table = match.group(1)
    if wanted is not None and table not in wanted:
        return
    data.setdefault(table, [])
    data[table].extend(parse_values(text, columns[table]))