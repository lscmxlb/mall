export type FormFieldType =
  | 'text'
  | 'textarea'
  | 'number'
  | 'email'
  | 'phone'
  | 'date'
  | 'select'
  | 'radio'
  | 'checkbox'
  | 'rating';

export interface FormField {
  name: string;
  label: string;
  type: FormFieldType;
  required?: boolean;
  placeholder?: string;
  help?: string;
  options?: string[];
  min?: number;
  max?: number;
  max_length?: number;
  _key?: string;
}

export interface FormRecord {
  id: number;
  name: string;
  form_code: string;
  form_type: 'feedback' | 'survey' | 'registration' | 'custom';
  form_type_display?: string;
  description: string;
  fields: FormField[];
  status: 'draft' | 'active' | 'inactive';
  status_display?: string;
  submit_count: number;
  created_at: string;
  updated_at: string;
}

export const FORM_TYPE_OPTIONS = [
  { label: '意见反馈', value: 'feedback' },
  { label: '问卷调查', value: 'survey' },
  { label: '报名表单', value: 'registration' },
  { label: '自定义', value: 'custom' },
];

export const FIELD_TYPE_META: Record<FormFieldType, { label: string; icon: string; hint: string }> = {
  text: { label: '单行文本', icon: 'T', hint: '姓名、标题等短文本' },
  textarea: { label: '多行文本', icon: '¶', hint: '建议、备注等长文本' },
  number: { label: '数字', icon: '#', hint: '数量、金额等数值' },
  email: { label: '邮箱', icon: '@', hint: '自动校验邮箱格式' },
  phone: { label: '手机号', icon: '📱', hint: '自动校验 11 位手机号' },
  date: { label: '日期', icon: '📅', hint: 'YYYY-MM-DD 日期' },
  select: { label: '下拉选择', icon: '▾', hint: '从选项中选择一项' },
  radio: { label: '单选', icon: '◉', hint: '平铺展示单选项' },
  checkbox: { label: '多选', icon: '☑', hint: '可选择多个选项' },
  rating: { label: '评分', icon: '★', hint: '1-5 星评分' },
};

export const FIELD_TYPE_OPTIONS = (Object.keys(FIELD_TYPE_META) as FormFieldType[]).map((value) => ({
  value,
  label: FIELD_TYPE_META[value].label,
}));

export const OPTION_FIELD_TYPES: FormFieldType[] = ['select', 'radio', 'checkbox'];

export const H5_BASE_URL = `${window.location.protocol}//${window.location.hostname}:3301`;

export function formPublicUrl(formCode: string): string {
  return `${H5_BASE_URL}/h5/forms/${formCode}`;
}

export function makeField(type: FormFieldType, index: number): FormField {
  const field: FormField = {
    _key: `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    name: `${type}_${index + 1}`,
    label: FIELD_TYPE_META[type].label,
    type,
    required: false,
    placeholder: '',
    help: '',
  };
  if (OPTION_FIELD_TYPES.includes(type)) {
    field.options = ['选项1', '选项2'];
  }
  if (type === 'rating') field.max = 5;
  if (type === 'text' || type === 'textarea') field.max_length = type === 'text' ? 100 : 500;
  return field;
}

export function toPayloadFields(fields: FormField[]): FormField[] {
  return fields.map(({ _key, ...rest }) => ({
    ...rest,
    options: OPTION_FIELD_TYPES.includes(rest.type) ? rest.options : undefined,
    min: rest.type === 'number' ? rest.min : undefined,
    max: rest.type === 'number' || rest.type === 'rating' ? rest.max : undefined,
    max_length: rest.type === 'text' || rest.type === 'textarea' ? rest.max_length : undefined,
  }));
}

export function validateFields(fields: FormField[]): string | null {
  if (!fields.length) return null;
  const names = new Set<string>();
  for (let index = 0; index < fields.length; index += 1) {
    const field = fields[index];
    const prefix = `第 ${index + 1} 个字段：`;
    if (!field.label.trim()) return `${prefix}名称不能为空`;
    if (!/^[A-Za-z][A-Za-z0-9_]{0,49}$/.test(field.name)) {
      return `${prefix}标识需以字母开头，仅含字母/数字/下划线`;
    }
    if (names.has(field.name)) return `${prefix}标识「${field.name}」重复`;
    names.add(field.name);
    if (OPTION_FIELD_TYPES.includes(field.type)) {
      const options = (field.options || []).map((item) => item.trim()).filter(Boolean);
      if (!options.length) return `${prefix}请至少配置一个选项`;
      if (new Set(options).size !== options.length) return `${prefix}选项不能重复`;
    }
    if (field.type === 'number' && field.min != null && field.max != null && field.min > field.max) {
      return `${prefix}最小值不能大于最大值`;
    }
  }
  return null;
}
