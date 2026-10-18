import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button, Checkbox, DatePicker, DotLoading, Input, Picker, Radio, Rate, TextArea, Toast,
} from 'antd-mobile';
import { h5Api } from '../../api/client';
import { useI18n } from '../../i18n';
import './form.css';

type FieldType =
  | 'text' | 'textarea' | 'number' | 'email' | 'phone'
  | 'date' | 'select' | 'radio' | 'checkbox' | 'rating';

interface FormField {
  name: string;
  label: string;
  type: FieldType;
  required?: boolean;
  placeholder?: string;
  help?: string;
  options?: string[];
  min?: number;
  max?: number;
  max_length?: number;
}

interface FormDetail {
  id: number;
  name: string;
  form_code: string;
  form_type: string;
  description: string;
  fields: FormField[];
}

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PHONE_RE = /^1[3-9]\d{9}$/;

type Translate = (source: string, vars?: Record<string, string | number>) => string;

function isBlank(value: any): boolean {
  return value === undefined || value === null || value === '' || (Array.isArray(value) && value.length === 0);
}

function validateValues(
  fields: FormField[],
  values: Record<string, any>,
  t: Translate,
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const field of fields) {
    const value = values[field.name];
    if (isBlank(value)) {
      if (field.required) errors[field.name] = t('请填写{label}', { label: field.label });
      continue;
    }
    if (field.type === 'text' || field.type === 'textarea') {
      if (field.max_length && String(value).length > field.max_length) {
        errors[field.name] = t('{label}不能超过 {count} 个字符', { label: field.label, count: field.max_length });
      }
    } else if (field.type === 'number') {
      const number = Number(value);
      if (Number.isNaN(number)) errors[field.name] = t('{label}需为数字', { label: field.label });
      else if (field.min != null && number < field.min) {
        errors[field.name] = t('{label}不能小于 {min}', { label: field.label, min: field.min });
      } else if (field.max != null && number > field.max) {
        errors[field.name] = t('{label}不能大于 {max}', { label: field.label, max: field.max });
      }
    } else if (field.type === 'email') {
      if (!EMAIL_RE.test(String(value))) errors[field.name] = t('{label}格式不正确', { label: field.label });
    } else if (field.type === 'phone') {
      if (!PHONE_RE.test(String(value))) errors[field.name] = t('{label}格式不正确', { label: field.label });
    } else if (field.type === 'date') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value))) errors[field.name] = t('{label}格式不正确', { label: field.label });
    } else if (field.type === 'rating') {
      const number = Number(value);
      if (!Number.isInteger(number) || number < 1 || number > 5) {
        errors[field.name] = t('{label}需在 1-5 星之间', { label: field.label });
      }
    } else if (field.type === 'select' || field.type === 'radio') {
      if (!(field.options || []).includes(String(value))) errors[field.name] = t('{label}选项无效', { label: field.label });
    } else if (field.type === 'checkbox') {
      if (!Array.isArray(value) || value.some((item) => !(field.options || []).includes(String(item)))) {
        errors[field.name] = t('{label}选项无效', { label: field.label });
      }
    }
  }
  return errors;
}

function extractServerErrors(error: any): Record<string, string> {
  const fieldErrors = error?.data?.data;
  if (!fieldErrors || typeof fieldErrors !== 'object' || Array.isArray(fieldErrors)) return {};
  const result: Record<string, string> = {};
  Object.entries(fieldErrors).forEach(([key, value]) => {
    if (Array.isArray(value)) result[key] = String(value[0] ?? '');
    else if (value != null) result[key] = String(value);
  });
  return result;
}

function FieldInput({
  field,
  value,
  onChange,
}: {
  field: FormField;
  value: any;
  onChange: (value: any) => void;
}) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const [dateOpen, setDateOpen] = useState(false);
  const { t } = useI18n();
  const placeholder = field.placeholder || '';

  if (field.type === 'textarea') {
    return (
      <TextArea
        value={value || ''}
        placeholder={placeholder || t('请输入')}
        maxLength={field.max_length}
        showCount={!!field.max_length}
        rows={3}
        onChange={onChange}
      />
    );
  }
  if (field.type === 'number') {
    return (
      <Input
        type="number"
        value={value ?? ''}
        placeholder={placeholder || t('请输入数字')}
        onChange={onChange}
      />
    );
  }
  if (field.type === 'email') {
    return (
      <Input type="email" value={value || ''} placeholder={placeholder || 'name@example.com'} onChange={onChange} />
    );
  }
  if (field.type === 'phone') {
    return (
      <Input
        type="tel"
        value={value || ''}
        maxLength={11}
        placeholder={placeholder || t('请输入 11 位手机号')}
        onChange={onChange}
      />
    );
  }
  if (field.type === 'date') {
    return (
      <>
        <Button block fill="outline" onClick={() => setDateOpen(true)}>
          {value || t('请选择日期')}
        </Button>
        <DatePicker
          visible={dateOpen}
          precision="day"
          value={value ? new Date(`${value}T00:00:00`) : new Date()}
          onClose={() => setDateOpen(false)}
          onConfirm={(date) => {
            if (date) {
              const year = date.getFullYear();
              const month = String(date.getMonth() + 1).padStart(2, '0');
              const day = String(date.getDate()).padStart(2, '0');
              onChange(`${year}-${month}-${day}`);
            }
            setDateOpen(false);
          }}
        />
      </>
    );
  }
  if (field.type === 'select') {
    const options = field.options || [];
    return (
      <>
        <Button block fill="outline" onClick={() => setPickerOpen(true)}>
          {value || t('请选择')}
        </Button>
        <Picker
          visible={pickerOpen}
          columns={[options.map((option) => ({ label: option, value: option }))]}
          value={value ? [value] : []}
          onClose={() => setPickerOpen(false)}
          onConfirm={(selected) => {
            onChange(selected[0]);
            setPickerOpen(false);
          }}
        />
      </>
    );
  }
  if (field.type === 'radio') {
    return (
      <Radio.Group value={value || ''} onChange={onChange}>
        {(field.options || []).map((option) => (
          <Radio key={option} value={option} block>
            {option}
          </Radio>
        ))}
      </Radio.Group>
    );
  }
  if (field.type === 'checkbox') {
    return (
      <Checkbox.Group value={Array.isArray(value) ? value : []} onChange={onChange}>
        {(field.options || []).map((option) => (
          <Checkbox key={option} value={option} block>
            {option}
          </Checkbox>
        ))}
      </Checkbox.Group>
    );
  }
  if (field.type === 'rating') {
    return <Rate value={Number(value) || 0} onChange={onChange} />;
  }
  return <Input value={value || ''} placeholder={placeholder || t('请输入')} maxLength={field.max_length} onChange={onChange} />;
}

export default function FormPage() {
  const { code } = useParams<{ code: string }>();
  const navigate = useNavigate();
  const { t } = useI18n();
  const [form, setForm] = useState<FormDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [values, setValues] = useState<Record<string, any>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const fields = useMemo(() => form?.fields || [], [form]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setNotFound(false);
    setValues({});
    setErrors({});
    setSubmitted(false);
    h5Api
      .get<FormDetail>(`/api/forms/${code}/`)
      .then((data) => {
        if (cancelled) return;
        setForm(data);
        document.title = data.name;
      })
      .catch(() => {
        if (!cancelled) setNotFound(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [code]);

  const setValue = (name: string, value: any) => {
    setValues((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  };

  const handleSubmit = async () => {
    if (!form) return;
    const nextErrors = validateValues(fields, values, t);
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      Toast.show({ content: t('还有 {count} 项需要检查', { count: Object.keys(nextErrors).length }) });
      return;
    }
    setSubmitting(true);
    try {
      await h5Api.post(`/api/forms/${code}/submit/`, { data: values });
      setSubmitted(true);
      window.scrollTo(0, 0);
    } catch (error: any) {
      const serverErrors = extractServerErrors(error);
      if (Object.keys(serverErrors).length > 0) {
        setErrors(serverErrors);
        Toast.show({ content: t('提交内容有误，请按提示修改') });
      } else {
        Toast.show({ content: error?.message || t('提交失败，请稍后重试') });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const resetForm = () => {
    setValues({});
    setErrors({});
    setSubmitted(false);
    window.scrollTo(0, 0);
  };

  if (loading) {
    return (
      <div className="h5-form-page">
        <div className="h5-form-loading">
          <DotLoading color="primary" />
          <span>{t('加载表单中...')}</span>
        </div>
      </div>
    );
  }

  if (notFound || !form) {
    return (
      <div className="h5-form-page">
        <div className="h5-form-header">
          <span onClick={() => navigate(-1)}>←</span>
          <span>{t('填写表单')}</span>
          <span style={{ width: 20 }} />
        </div>
        <div className="h5-form-empty">
          <div className="h5-form-empty-icon">📋</div>
          <div className="h5-form-empty-title">{t('表单不存在或已停止收集')}</div>
          <div className="h5-form-empty-desc">{t('请联系活动方确认链接是否正确')}</div>
          <Button color="primary" fill="outline" onClick={() => navigate('/h5')}>
            {t('返回商城')}
          </Button>
        </div>
      </div>
    );
  }

  if (submitted) {
    return (
      <div className="h5-form-page">
        <div className="h5-form-header">
          <span onClick={() => navigate('/h5')}>←</span>
          <span>{t('提交成功')}</span>
          <span style={{ width: 20 }} />
        </div>
        <div className="h5-form-success">
          <div className="h5-form-success-icon">✓</div>
          <div className="h5-form-success-title">{t('提交成功')}</div>
          <div className="h5-form-success-desc">{t('感谢您的参与，我们会尽快处理您的信息')}</div>
          <div className="h5-form-success-actions">
            <Button block color="primary" onClick={resetForm}>
              {t('再填一份')}
            </Button>
            <Button block fill="outline" onClick={() => navigate('/h5')}>
              {t('返回商城')}
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h5-form-page">
      <div className="h5-form-header">
        <span onClick={() => navigate(-1)}>←</span>
        <span>{t('填写表单')}</span>
        <span style={{ width: 20 }} />
      </div>

      <div className="h5-form-hero">
        <div className="h5-form-hero-title">{form.name}</div>
        {form.description && <div className="h5-form-hero-desc">{form.description}</div>}
        <div className="h5-form-hero-meta">{t('共 {count} 个问题', { count: fields.length })}</div>
      </div>

      <div className="h5-form-body">
        {fields.map((field, index) => (
          <div className="h5-form-field" key={field.name}>
            <div className="h5-form-label">
              <span className="h5-form-index">{index + 1}</span>
              <span>
                {field.label}
                {field.required && <span className="h5-form-required">*</span>}
              </span>
            </div>
            <div className={`h5-form-control ${errors[field.name] ? 'is-error' : ''}`}>
              <FieldInput field={field} value={values[field.name]} onChange={(value) => setValue(field.name, value)} />
            </div>
            {errors[field.name] ? (
              <div className="h5-form-error">{errors[field.name]}</div>
            ) : (
              field.help && <div className="h5-form-help">{field.help}</div>
            )}
          </div>
        ))}

        <Button
          block
          color="primary"
          size="large"
          loading={submitting}
          className="h5-form-submit"
          onClick={handleSubmit}
        >
          {t('提交表单')}
        </Button>
        <div className="h5-form-note">{t('提交即表示您同意我们收集以上信息用于处理您的反馈')}</div>
      </div>
    </div>
  );
}
