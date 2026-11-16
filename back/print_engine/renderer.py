"""打印渲染引擎（M4-5）：PDF / HTML / Excel + 条码/二维码。

PDF 使用 ReportLab（Spec §8.13 原选 WeasyPrint，但当前运行环境缺少
Pango/Cairo 原生依赖，改用 ReportLab 等价实现，接口与模板配置不变）；
条码用 python-barcode，二维码用 qrcode。
"""
import base64
import io
import html
from decimal import Decimal

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import qrcode
from barcode import get_barcode_class
from barcode.writer import ImageWriter
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A5, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

from .sources import resolve_field

FONT_NAME = 'STSong-Light'
_FONT_READY = False

PAPER = {
    'A4': A4,
    'A5': A5,
    'R80': (80 * mm, 200 * mm),
}

DEFAULT_LINE_COLUMNS = [
    ('line_no', '#', 12),
    ('item', '品名', 0),
    ('spec', '规格/批次', 30),
    ('quantity', '数量', 20),
    ('unit_price', '单价', 26),
    ('amount', '金额', 28),
]


def _ensure_font():
    global _FONT_READY
    if _FONT_READY:
        return
    try:
        pdfmetrics.registerFont(UnicodeCIDFont(FONT_NAME))
    except Exception:  # 已注册或环境不支持 CID 字体
        pass
    _FONT_READY = True


def _font_name():
    _ensure_font()
    return FONT_NAME


def _page_size(fmt):
    base = PAPER.get(fmt.paper_size, A4)
    if fmt.paper_size != 'R80' and fmt.orientation == 'landscape':
        return landscape(base)
    return base


def _fit(text, width, font_size):
    """按可用宽度截断文本（PDF 无自动换行，长品名以省略号收尾）。"""
    text = '' if text is None else str(text)
    font = _font_name()
    if pdfmetrics.stringWidth(text, font, font_size) <= width:
        return text
    ellipsis = '...'
    limit = len(text)
    while limit > 0:
        candidate = text[:limit] + ellipsis
        if pdfmetrics.stringWidth(candidate, font, font_size) <= width:
            return candidate
        limit -= 1
    return ellipsis


def barcode_png(value, kind='code128'):
    klass = get_barcode_class(kind)
    buffer = io.BytesIO()
    klass(str(value), writer=ImageWriter()).write(buffer)
    return buffer.getvalue()


def qrcode_png(value):
    buffer = io.BytesIO()
    image = qrcode.make(str(value))
    image.save(buffer, format='PNG')
    return buffer.getvalue()


def _line_columns(fmt):
    columns = [
        (item.field or 'item', item.label, float(item.width_mm or 0), item)
        for item in fmt.items.filter(section='line')
    ]
    if columns:
        return columns
    return [(key, label, width, None) for key, label, width in DEFAULT_LINE_COLUMNS]


def _header_items(fmt):
    return list(fmt.items.filter(section='header'))


def _draw_header_items(pdf, fmt, ctx, x, y, width, height):
    """表头两列键值；条码/二维码类型绘制图形。"""
    items = _header_items(fmt)
    col_width = width / 2
    cursor_y = y
    for index, item in enumerate(items):
        col = index % 2
        if col == 0 and index > 0:
            cursor_y -= 7 * mm
        px = x + col * col_width
        label = f'{item.label}：' if item.label else ''
        pdf.setFont(_font_name(), 9)
        pdf.drawString(px, cursor_y, _fit(label, col_width * 0.35, 9))
        if item.item_type == 'barcode':
            value = resolve_field(ctx, item.field or 'doc_no')
            if value:
                self_image = PILImage.open(io.BytesIO(barcode_png(value)))
                pdf.drawImage(ImageReader(self_image), px + col_width * 0.36, cursor_y - 2 * mm,
                              width=col_width * 0.55, height=9 * mm, preserveAspectRatio=True,
                              anchor='sw')
        elif item.item_type == 'qrcode':
            value = resolve_field(ctx, item.field or 'doc_no')
            if value:
                self_image = PILImage.open(io.BytesIO(qrcode_png(value)))
                pdf.drawImage(ImageReader(self_image), px + col_width * 0.36, cursor_y - 4 * mm,
                              width=14 * mm, height=14 * mm, anchor='sw')
        else:
            value = resolve_field(ctx, item.field)
            if item.item_type == 'amount':
                value = f'¥{value}' if value else value
            pdf.setFont(_font_name(), item.font_size or 9)
            pdf.drawString(px + col_width * 0.36, cursor_y, _fit(value, col_width * 0.62, item.font_size or 9))
    return cursor_y - 8 * mm


def _draw_top_codes(pdf, fmt, ctx, width, height, margin):
    value = str(ctx.get('doc_no') or '')
    if not value:
        return height - margin
    if fmt.paper_size == 'R80':
        # 小票纸窄：条码/二维码放到标题下方，左侧条码、右侧二维码
        top = height - margin - 6 * mm
        if fmt.show_barcode:
            image = PILImage.open(io.BytesIO(barcode_png(value)))
            pdf.drawImage(ImageReader(image), margin, top - 12 * mm,
                          width=(width - 18 * mm), height=12 * mm,
                          preserveAspectRatio=True, anchor='sw')
        if fmt.show_qrcode:
            image = PILImage.open(io.BytesIO(qrcode_png(value)))
            pdf.drawImage(ImageReader(image), margin + width - 14 * mm, top - 14 * mm,
                          width=14 * mm, height=14 * mm, anchor='sw')
        return top - 22 * mm
    cursor_x = width - margin
    if fmt.show_qrcode:
        image = PILImage.open(io.BytesIO(qrcode_png(value)))
        size = 16 * mm
        pdf.drawImage(ImageReader(image), cursor_x - size, height - margin - size,
                      width=size, height=size, anchor='sw')
        cursor_x -= size + 4 * mm
    if fmt.show_barcode:
        image = PILImage.open(io.BytesIO(barcode_png(value)))
        bar_width = min(45 * mm, max(cursor_x - margin, 20 * mm))
        pdf.drawImage(ImageReader(image), cursor_x - bar_width, height - margin - 12 * mm,
                      width=bar_width, height=12 * mm, preserveAspectRatio=True, anchor='sw')
    return height - margin - 20 * mm


def _draw_line_header(pdf, columns, x, y, width):
    total_fixed = sum(col[2] for col in columns)
    flexible = [col for col in columns if not col[2]]
    flex_width = (width - total_fixed * mm) / len(flexible) if flexible else 0
    pdf.setFillColor(colors.HexColor('#EFEFEF'))
    pdf.rect(x, y - 6 * mm, width, 6 * mm, stroke=0, fill=1)
    pdf.setFillColor(colors.black)
    pdf.setFont(_font_name(), 8.5)
    cursor_x = x
    for field, label, width_mm, item in columns:
        col_width = width_mm * mm if width_mm else flex_width
        align = item.align if item else ('center' if field == 'line_no' else 'left')
        text = _fit(label, col_width - 2 * mm, 8.5)
        if align == 'right':
            pdf.drawRightString(cursor_x + col_width - 1.5 * mm, y - 4.2 * mm, text)
        elif align == 'center':
            pdf.drawCentredString(cursor_x + col_width / 2, y - 4.2 * mm, text)
        else:
            pdf.drawString(cursor_x + 1.5 * mm, y - 4.2 * mm, text)
        cursor_x += col_width
    pdf.line(x, y - 6 * mm, x + width, y - 6 * mm)
    return y - 6 * mm


def _draw_rows(pdf, fmt, ctx, columns, x, y, width, height, margin):
    total_fixed = sum(col[2] for col in columns)
    flexible = [col for col in columns if not col[2]]
    flex_width = (width - total_fixed * mm) / len(flexible) if flexible else 0
    for row in ctx.get('lines') or []:
        if y < margin + 18 * mm:
            pdf.showPage()
            pdf.setFont(_font_name(), 9)
            y = height - margin
            y = _draw_line_header(pdf, columns, x, y, width)
        pdf.setFont(_font_name(), 8.5)
        cursor_x = x
        for field, label, width_mm, item in columns:
            col_width = width_mm * mm if width_mm else flex_width
            value = row.get(field, '')
            text = _fit(value, col_width - 3 * mm, 8.5)
            align = item.align if item else ('center' if field == 'line_no' else 'left')
            if align == 'right':
                pdf.drawRightString(cursor_x + col_width - 1.5 * mm, y - 4 * mm, text)
            elif align == 'center':
                pdf.drawCentredString(cursor_x + col_width / 2, y - 4 * mm, text)
            else:
                pdf.drawString(cursor_x + 1.5 * mm, y - 4 * mm, text)
            cursor_x += col_width
        y -= 6 * mm
        pdf.setStrokeColor(colors.HexColor('#DDDDDD'))
        pdf.line(x, y + 1.5 * mm, x + width, y + 1.5 * mm)
        pdf.setStrokeColor(colors.black)
    return y


def render_pdf(fmt, ctx):
    _ensure_font()
    buffer = io.BytesIO()
    page_width, page_height = _page_size(fmt)
    pdf = canvas.Canvas(buffer, pagesize=(page_width, page_height))
    margin = 10 * mm if fmt.paper_size == 'R80' else 14 * mm
    width = page_width - 2 * margin
    height = page_height

    pdf.setTitle(f'{fmt.title or fmt.name} {ctx.get("doc_no", "")}')
    pdf.setFont(_font_name(), 14)
    pdf.drawCentredString(page_width / 2, height - margin, _fit(fmt.title or fmt.name, width, 14))
    y = _draw_top_codes(pdf, fmt, ctx, page_width, height, margin)
    y = _draw_header_items(pdf, fmt, ctx, margin, y, width, height)

    columns = _line_columns(fmt)
    if (ctx.get('lines') or []) or fmt.items.filter(section='line').exists():
        y = _draw_line_header(pdf, columns, margin, y, width)
        y = _draw_rows(pdf, fmt, ctx, columns, margin, y, width, height, margin)

    if fmt.footer_note:
        pdf.setFont(_font_name(), 8)
        pdf.setFillColor(colors.HexColor('#666666'))
        pdf.drawString(margin, margin / 2, _fit(fmt.footer_note, width, 8))
        pdf.setFillColor(colors.black)
    pdf.setFont(_font_name(), 8)
    pdf.drawRightString(page_width - margin, margin / 2,
                        f'打印时间 {timezone.localtime().strftime("%Y-%m-%d %H:%M")}')
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _esc(value):
    return html.escape('' if value is None else str(value))


def render_html(fmt, ctx):
    header_cells = []
    for item in _header_items(fmt):
        if item.item_type in ('barcode', 'qrcode'):
            value = resolve_field(ctx, item.field or 'doc_no')
            src = ''
            if value:
                raw = barcode_png(value) if item.item_type == 'barcode' else qrcode_png(value)
                src = f'data:image/png;base64,{base64.b64encode(raw).decode()}'
            content = f'<img src="{src}" style="max-height:48px" />' if src else ''
        else:
            value = resolve_field(ctx, item.field)
            if item.item_type == 'amount' and value:
                value = f'¥{value}'
            content = _esc(value)
        header_cells.append(
            f'<div class="cell"><span class="label">{_esc(item.label)}</span>'
            f'<span class="value">{content}</span></div>'
        )

    columns = _line_columns(fmt)
    head = ''.join(f'<th>{_esc(label)}</th>' for _, label, _, _ in columns)
    body = ''
    for row in ctx.get('lines') or []:
        cells = ''.join(f'<td>{_esc(row.get(field, ""))}</td>' for field, _, _, _ in columns)
        body += f'<tr>{cells}</tr>'
    if not body:
        body = f'<tr><td colspan="{len(columns)}" class="empty">无明细</td></tr>'

    codes = ''
    value = str(ctx.get('doc_no') or '')
    if value and (fmt.show_qrcode or fmt.show_barcode):
        imgs = []
        if fmt.show_qrcode:
            imgs.append(f'<img src="data:image/png;base64,{base64.b64encode(qrcode_png(value)).decode()}" />')
        if fmt.show_barcode:
            imgs.append(f'<img src="data:image/png;base64,{base64.b64encode(barcode_png(value)).decode()}" />')
        codes = f'<div class="codes">{"".join(imgs)}</div>'

    page = {
        'A4': 'A4', 'A5': 'A5', 'R80': '80mm 200mm',
    }.get(fmt.paper_size, 'A4')
    orientation = 'landscape' if fmt.orientation == 'landscape' and fmt.paper_size != 'R80' else 'portrait'
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8" />
<title>{_esc(fmt.title or fmt.name)} {_esc(ctx.get('doc_no', ''))}</title>
<style>
  @page {{ size: {page} {orientation}; margin: 10mm; }}
  body {{ font-family: "Songti SC", "SimSun", serif; color: #111; font-size: 12px; }}
  h1 {{ text-align: center; font-size: 20px; margin: 0 0 8px; }}
  .head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4px 24px; flex: 1; }}
  .cell {{ display: flex; gap: 8px; }}
  .label {{ color: #555; white-space: nowrap; }}
  .value {{ font-weight: 500; }}
  .codes {{ display: flex; gap: 10px; align-items: flex-start; }}
  .codes img {{ max-height: 64px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 14px; }}
  th, td {{ border-bottom: 1px solid #ddd; padding: 5px 6px; }}
  th {{ background: #f2f2f2; text-align: left; }}
  td.empty {{ text-align: center; color: #999; }}
  .footer {{ margin-top: 16px; color: #777; font-size: 11px; display: flex; justify-content: space-between; }}
</style></head>
<body>
  <h1>{_esc(fmt.title or fmt.name)}</h1>
  <div class="head">
    <div class="grid">{''.join(header_cells)}</div>
    {codes}
  </div>
  <table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>
  <div class="footer"><span>{_esc(fmt.footer_note)}</span><span>打印时间 {timezone.localtime().strftime('%Y-%m-%d %H:%M')}</span></div>
</body></html>"""


def render_excel(fmt, ctx):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = (fmt.name or '打印')[:31]
    bold = Font(bold=True)
    fill = PatternFill('solid', fgColor='EFEFEF')

    sheet['A1'] = fmt.title or fmt.name
    sheet['A1'].font = Font(bold=True, size=14)
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=6)

    row = 3
    for item in _header_items(fmt):
        value = resolve_field(ctx, item.field)
        if item.item_type == 'amount' and value:
            value = f'¥{value}'
        sheet.cell(row=row, column=1, value=item.label).font = bold
        sheet.cell(row=row, column=2, value=value)
        row += 1

    row += 1
    columns = _line_columns(fmt)
    for index, (_, label, _, _) in enumerate(columns, start=1):
        cell = sheet.cell(row=row, column=index, value=label)
        cell.font = bold
        cell.fill = fill
        cell.alignment = Alignment(horizontal='center')
        sheet.column_dimensions[get_column_letter(index)].width = max(12, len(label) * 2 + 4)
    row += 1
    for line in ctx.get('lines') or []:
        for index, (field, _, _, _) in enumerate(columns, start=1):
            sheet.cell(row=row, column=index, value=line.get(field, ''))
        row += 1

    if fmt.footer_note:
        row += 1
        sheet.cell(row=row, column=1, value=fmt.footer_note)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def context_amount_summary(ctx):
    """供归档标题使用：优先金额，其次单号。"""
    for key in ('total_amount', 'amount', 'subtotal'):
        value = ctx.get(key)
        if value:
            try:
                return Decimal(str(value).replace(',', ''))
            except Exception:
                return value
    return ''
