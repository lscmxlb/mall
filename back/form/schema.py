"""表单字段 Schema：归一化、校验与提交数据校验。"""
import re
from datetime import date

from rest_framework import serializers

FIELD_TYPES = {
    'text', 'textarea', 'number', 'email', 'phone',
    'date', 'select', 'radio', 'checkbox', 'rating',
}
OPTION_TYPES = {'select', 'radio', 'checkbox'}
MAX_FIELDS = 50
MAX_OPTIONS = 50
NAME_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,49}$')
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PHONE_RE = re.compile(r'^1[3-9]\d{9}$')


def _text(value, default=''):
    return str(value).strip() if value is not None else default


def normalize_field(raw, index):
    if not isinstance(raw, dict):
        raise serializers.ValidationError(f'第 {index + 1} 个字段需为对象')
    name = _text(raw.get('name'))
    if not NAME_RE.match(name):
        raise serializers.ValidationError(f'第 {index + 1} 个字段标识需以字母开头，仅含字母/数字/下划线')
    label = _text(raw.get('label'))
    if not label:
        raise serializers.ValidationError(f'字段 {name} 缺少名称')
    field_type = _text(raw.get('type'), 'text')
    if field_type not in FIELD_TYPES:
        raise serializers.ValidationError(f'字段 {name} 类型不支持：{field_type}')

    field = {
        'name': name,
        'label': label,
        'type': field_type,
        'required': bool(raw.get('required', False)),
        'placeholder': _text(raw.get('placeholder')),
        'help': _text(raw.get('help')),
    }
    if field_type in OPTION_TYPES:
        options = raw.get('options')
        if not isinstance(options, list) or not options:
            raise serializers.ValidationError(f'字段 {name} 需要配置选项')
        cleaned = []
        for option in options:
            if isinstance(option, dict):
                option = option.get('label') or option.get('value')
            option = _text(option)
            if not option:
                continue
            if option in cleaned:
                raise serializers.ValidationError(f'字段 {name} 选项重复：{option}')
            cleaned.append(option)
        if not cleaned:
            raise serializers.ValidationError(f'字段 {name} 需要配置选项')
        if len(cleaned) > MAX_OPTIONS:
            raise serializers.ValidationError(f'字段 {name} 选项不能超过 {MAX_OPTIONS} 个')
        field['options'] = cleaned
    if field_type == 'number':
        for key in ('min', 'max'):
            value = raw.get(key)
            if value in (None, ''):
                continue
            try:
                field[key] = float(value)
            except (TypeError, ValueError):
                raise serializers.ValidationError(f'字段 {name} 的 {key} 需为数字')
        if 'min' in field and 'max' in field and field['min'] > field['max']:
            raise serializers.ValidationError(f'字段 {name} 的最小值不能大于最大值')
    if field_type == 'rating':
        field['max'] = 5
    if field_type in ('text', 'textarea'):
        max_length = raw.get('max_length')
        if max_length not in (None, ''):
            try:
                max_length = int(max_length)
            except (TypeError, ValueError):
                raise serializers.ValidationError(f'字段 {name} 的最大长度需为整数')
            if max_length < 1 or max_length > 5000:
                raise serializers.ValidationError(f'字段 {name} 的最大长度需在 1-5000 之间')
            field['max_length'] = max_length
    return field


def normalize_fields(raw):
    if raw in (None, ''):
        return []
    if not isinstance(raw, list):
        raise serializers.ValidationError('fields 需为数组')
    if len(raw) > MAX_FIELDS:
        raise serializers.ValidationError(f'字段数量不能超过 {MAX_FIELDS} 个')
    fields = [normalize_field(item, index) for index, item in enumerate(raw)]
    names = [field['name'] for field in fields]
    if len(names) != len(set(names)):
        raise serializers.ValidationError('字段标识不能重复')
    return fields


def _is_empty(value):
    return value is None or value == '' or value == []


def validate_submission(fields, data):
    """按字段 Schema 校验并清洗提交数据，未知字段忽略。"""
    if not isinstance(data, dict):
        raise serializers.ValidationError('data 需为对象')
    cleaned = {}
    errors = {}
    for field in fields:
        name = field['name']
        label = field['label']
        value = data.get(name)
        if _is_empty(value):
            if field.get('required'):
                errors[name] = f'{label}不能为空'
            continue
        field_type = field['type']
        if field_type in ('text', 'textarea'):
            value = str(value).strip()
            max_length = field.get('max_length')
            if max_length and len(value) > max_length:
                errors[name] = f'{label}不能超过 {max_length} 个字符'
                continue
        elif field_type == 'number':
            try:
                value = float(value)
            except (TypeError, ValueError):
                errors[name] = f'{label}需为数字'
                continue
            if 'min' in field and value < field['min']:
                errors[name] = f'{label}不能小于 {field["min"]:g}'
                continue
            if 'max' in field and value > field['max']:
                errors[name] = f'{label}不能大于 {field["max"]:g}'
                continue
        elif field_type == 'email':
            value = str(value).strip()
            if not EMAIL_RE.match(value):
                errors[name] = f'{label}格式不正确'
                continue
        elif field_type == 'phone':
            value = str(value).strip()
            if not PHONE_RE.match(value):
                errors[name] = f'{label}格式不正确'
                continue
        elif field_type == 'date':
            value = str(value).strip()
            try:
                date.fromisoformat(value)
            except ValueError:
                errors[name] = f'{label}格式需为 YYYY-MM-DD'
                continue
        elif field_type == 'rating':
            try:
                value = int(value)
            except (TypeError, ValueError):
                errors[name] = f'{label}需为整数'
                continue
            if value < 1 or value > 5:
                errors[name] = f'{label}需在 1-5 之间'
                continue
        elif field_type in OPTION_TYPES:
            options = field.get('options') or []
            if field_type == 'checkbox':
                if not isinstance(value, list):
                    errors[name] = f'{label}需为数组'
                    continue
                invalid = [item for item in value if item not in options]
                if invalid:
                    errors[name] = f'{label}包含无效选项'
                    continue
                value = [str(item) for item in value]
            else:
                value = str(value)
                if value not in options:
                    errors[name] = f'{label}选项无效'
                    continue
        cleaned[name] = value
    if errors:
        raise serializers.ValidationError({'data': errors})
    return cleaned
