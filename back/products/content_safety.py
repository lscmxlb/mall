"""商品详情富文本的安全清洗与媒体地址处理。

白名单口径见 back/docs/PRODUCT_DETAIL_SPEC.md §6.5：
- 只保留基础排版标签，剥离 script/iframe/video/table 等；
- 图片去掉固定宽高并补 max-width，适配 H5/小程序；
- 外链补 rel，读取时把 /media 相对地址按请求 host 绝对化。
"""
import re

import bleach
from bleach.css_sanitizer import CSSSanitizer

MAX_CONTENT_LENGTH = 200_000

ALLOWED_TAGS = {
    'p', 'br', 'div', 'span', 'strong', 'b', 'em', 'i', 'u', 's',
    'h1', 'h2', 'h3', 'h4', 'ul', 'ol', 'li', 'blockquote',
    'a', 'img', 'hr',
}

ALLOWED_ATTRIBUTES = {
    '*': ['style'],
    'a': ['href', 'title', 'target', 'rel'],
    'img': ['src', 'alt', 'style'],
}

ALLOWED_PROTOCOLS = {'http', 'https', 'mailto'}

ALLOWED_CSS_PROPERTIES = [
    'text-align', 'color', 'background-color', 'font-size', 'font-weight',
    'line-height', 'text-decoration', 'margin', 'margin-top', 'margin-bottom',
    'padding', 'max-width', 'width', 'height',
]

_CSS_SANITIZER = CSSSanitizer(allowed_css_properties=ALLOWED_CSS_PROPERTIES)
_IMG_TAG_RE = re.compile(r'<img\b[^>]*>', re.IGNORECASE)
_ANCHOR_TAG_RE = re.compile(r'<a\b[^>]*>', re.IGNORECASE)
_MEDIA_ATTR_RE = re.compile(r'(src|href)\s*=\s*"(/media/[^"]*)"', re.IGNORECASE)
_BASE64_IMAGE_RE = re.compile(r'<img\b[^>]*\bsrc\s*=\s*"\s*data:image/', re.IGNORECASE)
_STYLE_ATTR_RE = re.compile(r'\sstyle\s*=\s*"([^"]*)"', re.IGNORECASE)
_DROP_ELEMENT_RE = re.compile(r'<(script|style)\b[^>]*>.*?</\1\s*>', re.IGNORECASE | re.DOTALL)


def contains_base64_image(html: str) -> bool:
    """是否内嵌了 base64 图片（编辑器不允许直接落库）。"""
    return bool(_BASE64_IMAGE_RE.search(html or ''))


def sanitize_product_html(html: str, request=None) -> str:
    """清洗商品详情 HTML；传入 request 时把 /media 地址改为绝对地址。"""
    if not html:
        return ''
    html = _DROP_ELEMENT_RE.sub('', html)
    cleaned = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
        css_sanitizer=_CSS_SANITIZER,
    )
    cleaned = _IMG_TAG_RE.sub(lambda match: _normalize_image_tag(match.group(0)), cleaned)
    cleaned = _ANCHOR_TAG_RE.sub(lambda match: _harden_anchor(match.group(0)), cleaned)
    if request is not None:
        cleaned = _absolutize_media(cleaned, request)
    return cleaned


def _normalize_image_tag(tag: str) -> str:
    tag = re.sub(r'\s+width\s*=\s*"[^"]*"', '', tag, flags=re.IGNORECASE)
    tag = re.sub(r'\s+height\s*=\s*"[^"]*"', '', tag, flags=re.IGNORECASE)
    match = _STYLE_ATTR_RE.search(tag)
    if match:
        declarations = _keep_safe_image_declarations(match.group(1))
        new_attr = f' style="{";".join(declarations)}"'
        return f'{tag[:match.start()]}{new_attr}{tag[match.end():]}'
    return _append_attr(tag, 'style="max-width:100%;height:auto"')


def _keep_safe_image_declarations(style: str) -> list:
    declarations = []
    for raw in style.split(';'):
        declaration = raw.strip()
        if not declaration or ':' not in declaration:
            continue
        prop = declaration.split(':', 1)[0].strip().lower()
        if prop in {'width', 'height'}:
            continue
        declarations.append(declaration)
    joined = ';'.join(declarations).lower()
    if 'max-width' not in joined:
        declarations.append('max-width:100%')
    if not re.search(r'(^|;)\s*height\s*:', joined):
        declarations.append('height:auto')
    return declarations


def _harden_anchor(tag: str) -> str:
    if not re.search(r'\btarget\s*=', tag, re.IGNORECASE):
        return tag
    if re.search(r'\brel\s*=', tag, re.IGNORECASE):
        return tag
    return _append_attr(tag, 'rel="noopener noreferrer"')


def _append_attr(tag: str, attr: str) -> str:
    index = tag.rfind('>')
    if index == -1:
        return tag
    head = tag[:index].rstrip().rstrip('/')
    return f'{head} {attr}>'


def _absolutize_media(html: str, request) -> str:
    def replace(match):
        attr, path = match.group(1), match.group(2)
        try:
            absolute = request.build_absolute_uri(path)
        except Exception:
            return match.group(0)
        return f'{attr}="{absolute}"'

    return _MEDIA_ATTR_RE.sub(replace, html)