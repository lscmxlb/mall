"""富文本白名单过滤：只保留安全标签/属性，阻断脚本、事件与危险 URL。"""
import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    'p', 'br', 'hr', 'strong', 'b', 'em', 'i', 'u', 's', 'del',
    'span', 'div', 'ul', 'ol', 'li', 'blockquote',
    'h1', 'h2', 'h3', 'h4', 'a', 'img',
}
VOID_TAGS = {'br', 'hr', 'img'}
DROP_CONTENT_TAGS = {
    'script', 'style', 'iframe', 'object', 'embed', 'form', 'input',
    'button', 'textarea', 'select', 'option', 'link', 'meta', 'svg', 'math',
}
ALLOWED_ATTRS = {
    'a': {'href', 'title', 'target', 'rel'},
    'img': {'src', 'alt', 'title'},
}
GLOBAL_ATTRS = {'style'}

SAFE_CSS_PROPS = {
    'color', 'background-color', 'font-size', 'font-weight', 'font-style',
    'text-align', 'text-decoration', 'line-height', 'letter-spacing',
    'margin', 'margin-top', 'margin-bottom', 'margin-left', 'margin-right',
    'padding', 'padding-top', 'padding-bottom', 'padding-left', 'padding-right',
    'border-radius',
}
SAFE_CSS_VALUE = re.compile(r'^[#a-zA-Z0-9\s.,%()+\-/]+$')


def is_safe_url(value, schemes=('http', 'https'), allow_relative=True):
    if not isinstance(value, str):
        return False
    value = value.strip()
    if not value or len(value) > 2000:
        return False
    if allow_relative and value.startswith(('/', '#', '?')):
        return True
    parsed = urlparse(value)
    scheme = (parsed.scheme or '').lower()
    if scheme not in schemes:
        return False
    if scheme in ('http', 'https'):
        return bool(parsed.netloc)
    return bool(parsed.path or parsed.netloc)


def sanitize_style(style):
    if not isinstance(style, str):
        return ''
    clean = []
    for chunk in style.split(';'):
        if ':' not in chunk:
            continue
        prop, value = chunk.split(':', 1)
        prop = prop.strip().lower()
        value = value.strip()
        if prop not in SAFE_CSS_PROPS or not value or len(value) > 120:
            continue
        lowered = value.lower()
        if any(bad in lowered for bad in ('url', 'expression', 'javascript', '@import', 'behavior', 'binding')):
            continue
        if not SAFE_CSS_VALUE.match(value):
            continue
        clean.append(f'{prop}: {value}')
    return '; '.join(clean)


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.drop_stack = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self.drop_stack.append(tag)
            return
        if self.drop_stack or tag not in ALLOWED_TAGS:
            return
        clean_attrs = []
        href_present = False
        src_present = False
        for key, value in attrs:
            key = (key or '').lower()
            value = value or ''
            if key.startswith('on'):
                continue
            if key not in ALLOWED_ATTRS.get(tag, set()) | GLOBAL_ATTRS:
                continue
            if key == 'href':
                if not is_safe_url(value, schemes=('http', 'https', 'tel', 'mailto')):
                    continue
                href_present = True
            elif key == 'src':
                if not is_safe_url(value):
                    continue
                src_present = True
            elif key == 'target':
                if value != '_blank':
                    continue
            elif key == 'style':
                value = sanitize_style(value)
                if not value:
                    continue
            clean_attrs.append(f'{key}="{escape(value, quote=True)}"')
        if tag == 'img' and not src_present:
            return
        if tag == 'a' and href_present:
            clean_attrs.append('rel="noopener noreferrer"')
        attr_text = (' ' + ' '.join(clean_attrs)) if clean_attrs else ''
        self.out.append(f'<{tag}{attr_text}>')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.drop_stack:
            if tag == self.drop_stack[-1]:
                self.drop_stack.pop()
            return
        if tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.out.append(f'</{tag}>')

    def handle_data(self, data):
        if not self.drop_stack:
            self.out.append(escape(data, quote=False))

    def handle_entityref(self, name):
        if not self.drop_stack:
            self.out.append(f'&{name};')

    def handle_charref(self, name):
        if not self.drop_stack:
            self.out.append(f'&#{name};')

    def handle_comment(self, data):
        return

    def handle_decl(self, decl):
        return

    def handle_pi(self, data):
        return

    def unknown_decl(self, data):
        return


def sanitize_html(html):
    if not isinstance(html, str):
        return ''
    parser = _Sanitizer()
    parser.feed(html)
    parser.close()
    return ''.join(parser.out).strip()
