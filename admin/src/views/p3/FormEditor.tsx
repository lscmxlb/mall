import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Alert, Button, Card, Checkbox, DatePicker, Divider, Empty, Input, InputNumber, Radio, Rate, Select,
  Space, Switch, Tabs, Tag, Tooltip, message,
} from 'antd';
import {
  ArrowDownOutlined, ArrowLeftOutlined, ArrowUpOutlined, CopyOutlined, DeleteOutlined, PlusOutlined,
  SaveOutlined, CloudUploadOutlined,
} from '@ant-design/icons';
import { formApi } from '../../services/api';
import { useI18n } from '../../i18n';
import {
  FIELD_TYPE_META, FIELD_TYPE_OPTIONS, FORM_TYPE_OPTIONS, OPTION_FIELD_TYPES, formPublicUrl, makeField,
  toPayloadFields, validateFields, type FormField, type FormFieldType,
} from './formTypes';

const { TextArea } = Input;

const STATUS_META: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  active: { color: 'success', text: '已发布' },
  inactive: { color: 'error', text: '已停用' },
};

function uniqueName(base: string, fields: FormField[], exclude?: string): string {
  let candidate = base;
  let index = 2;
  const used = new Set(fields.filter((item) => item.name !== exclude).map((item) => item.name));
  while (used.has(candidate)) {
    candidate = `${base}_${index}`;
    index += 1;
  }
  return candidate;
}

function renderControl(field: FormField) {
  const placeholder = field.placeholder || undefined;
  switch (field.type) {
    case 'textarea':
      return <TextArea rows={3} placeholder={placeholder} />;
    case 'number':
      return <InputNumber style={{ width: '100%' }} placeholder={placeholder} min={field.min} max={field.max} />;
    case 'email':
      return <Input placeholder={placeholder || 'name@example.com'} />;
    case 'phone':
      return <Input placeholder={placeholder || '请输入 11 位手机号'} maxLength={11} />;
    case 'date':
      return <DatePicker style={{ width: '100%' }} />;
    case 'select':
      return (
        <Select
          placeholder={placeholder || '请选择'}
          options={(field.options || []).map((item) => ({ label: item, value: item }))}
        />
      );
    case 'radio':
      return (
        <Radio.Group>
          {(field.options || []).map((item) => (
            <Radio key={item} value={item}>{item}</Radio>
          ))}
        </Radio.Group>
      );
    case 'checkbox':
      return (
        <Checkbox.Group>
          {(field.options || []).map((item) => (
            <Checkbox key={item} value={item}>{item}</Checkbox>
          ))}
        </Checkbox.Group>
      );
    case 'rating':
      return <Rate count={5} />;
    default:
      return <Input placeholder={placeholder} maxLength={field.max_length} />;
  }
}

const FormEditor: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { t } = useI18n();
  const formId = Number(id);

  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [meta, setMeta] = useState({
    name: '',
    form_code: '',
    form_type: 'custom',
    description: '',
    status: 'draft',
  });
  const [fields, setFields] = useState<FormField[]>([]);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('props');

  const selectedIndex = useMemo(
    () => fields.findIndex((item) => item._key === selectedKey),
    [fields, selectedKey],
  );
  const selectedField = selectedIndex >= 0 ? fields[selectedIndex] : null;

  useEffect(() => {
    if (!formId) {
      const first = makeField('text', 0);
      setFields([first]);
      setSelectedKey(first._key || null);
      return;
    }
    setLoading(true);
    formApi.getForm(formId)
      .then((res) => {
        const record = res.data;
        setMeta({
          name: record.name,
          form_code: record.form_code,
          form_type: record.form_type,
          description: record.description || '',
          status: record.status,
        });
        const nextFields: FormField[] = (record.fields || []).map((field: FormField) => ({
          ...field,
          _key: `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        }));
        setFields(nextFields);
        setSelectedKey(nextFields[0]?._key || null);
      })
      .catch((err) => message.error(err?.message || '加载表单失败'))
      .finally(() => setLoading(false));
  }, [formId]);

  const addField = (type: FormFieldType) => {
    const created = makeField(type, fields.length);
    created.name = uniqueName(created.name, fields);
    setFields([...fields, created]);
    setSelectedKey(created._key || null);
    setActiveTab('props');
  };

  const updateField = (patch: Partial<FormField>) => {
    if (!selectedField) return;
    setFields(fields.map((item) => (item._key === selectedField._key ? { ...item, ...patch } : item)));
  };

  const moveField = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= fields.length) return;
    const next = [...fields];
    const [item] = next.splice(index, 1);
    next.splice(target, 0, item);
    setFields(next);
  };

  const duplicateField = (index: number) => {
    const source = fields[index];
    const copy: FormField = {
      ...source,
      _key: `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      name: uniqueName(`${source.name}_copy`, fields),
      label: t('{label}（副本）', { label: source.label }),
      options: source.options ? [...source.options] : undefined,
    };
    const next = [...fields];
    next.splice(index + 1, 0, copy);
    setFields(next);
    setSelectedKey(copy._key || null);
    setActiveTab('props');
  };

  const removeField = (index: number) => {
    const removedKey = fields[index]._key;
    const next = fields.filter((_, itemIndex) => itemIndex !== index);
    setFields(next);
    if (selectedKey === removedKey) {
      setSelectedKey(next[Math.max(0, index - 1)]?._key || null);
    }
  };

  const updateOption = (optionIndex: number, value: string) => {
    if (!selectedField) return;
    const options = [...(selectedField.options || [])];
    options[optionIndex] = value;
    updateField({ options });
  };

  const addOption = () => {
    if (!selectedField) return;
    updateField({ options: [...(selectedField.options || []), `选项${(selectedField.options?.length || 0) + 1}`] });
  };

  const removeOption = (optionIndex: number) => {
    if (!selectedField) return;
    updateField({ options: (selectedField.options || []).filter((_, index) => index !== optionIndex) });
  };

  const save = async (publish = false): Promise<boolean> => {
    if (!meta.name.trim()) {
      message.warning('请填写表单名称');
      return false;
    }
    if (!/^[A-Za-z][A-Za-z0-9_-]{1,49}$/.test(meta.form_code)) {
      message.warning('表单标识需以字母开头，仅含字母/数字/下划线/中划线，长度 2-50');
      return false;
    }
    const fieldError = validateFields(fields);
    if (fieldError) {
      message.warning(fieldError);
      return false;
    }
    if (publish && !fields.length) {
      message.warning('表单尚未添加字段，无法发布');
      return false;
    }
    setSaving(true);
    try {
      const payload = {
        name: meta.name.trim(),
        form_code: meta.form_code.trim(),
        form_type: meta.form_type,
        description: meta.description || '',
        fields: toPayloadFields(fields),
      };
      let currentId = formId;
      if (formId) {
        await formApi.updateForm(formId, payload);
      } else {
        const res = await formApi.createForm(payload);
        currentId = res.data.id;
        navigate(`/form-designer/${currentId}/edit`, { replace: true });
      }
      if (publish && currentId) {
        await formApi.setFormStatus(currentId, 'active');
        setMeta((prev) => ({ ...prev, status: 'active' }));
      }
      message.success(publish ? '保存并发布成功' : '保存成功');
      return true;
    } catch (err: any) {
      message.error(err?.message || '保存失败');
      return false;
    } finally {
      setSaving(false);
    }
  };

  const statusMeta = STATUS_META[meta.status] || { color: 'default', text: meta.status };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/form-designer')}>
            返回
          </Button>
          <h2 style={{ margin: 0 }}>{formId ? meta.name || '表单设计器' : '新建表单'}</h2>
          <Tag color={statusMeta.color}>{statusMeta.text}</Tag>
          {formId > 0 && meta.status === 'active' && (
            <Tooltip title={formPublicUrl(meta.form_code)}>
              <Tag icon={<CopyOutlined />} style={{ cursor: 'pointer' }} onClick={() => {
                navigator.clipboard?.writeText(formPublicUrl(meta.form_code));
                message.success(t('填写链接已复制'));
              }}>
                /h5/forms/{meta.form_code}
              </Tag>
            </Tooltip>
          )}
        </Space>
        <Space>
          <Button icon={<SaveOutlined />} loading={saving} onClick={() => save(false)}>
            保存
          </Button>
          <Button type="primary" icon={<CloudUploadOutlined />} loading={saving} onClick={() => save(true)}>
            {meta.status === 'active' ? '保存并重新发布' : '保存并发布'}
          </Button>
        </Space>
      </div>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="左侧点击组件加入表单，中间调整顺序，右侧编辑属性并实时预览。发布后 H5 用户即可填写，修改后需重新发布生效。"
      />

      <div style={{ display: 'flex', gap: 16, alignItems: 'flex-start' }}>
        <Card size="small" title="字段组件" loading={loading} style={{ width: 180, flex: '0 0 180px' }}>
          <Space direction="vertical" style={{ width: '100%' }} size={6}>
            {(Object.keys(FIELD_TYPE_META) as FormFieldType[]).map((type) => (
              <Button key={type} block onClick={() => addField(type)} style={{ textAlign: 'left' }}>
                <span style={{ display: 'inline-block', width: 20, color: '#1677ff' }}>{FIELD_TYPE_META[type].icon}</span>
                {FIELD_TYPE_META[type].label}
              </Button>
            ))}
          </Space>
        </Card>

        <div style={{ flex: 1, minWidth: 0 }}>
          <Card size="small" title="表单设置" style={{ marginBottom: 16 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12 }}>
              <div>
                <div style={{ marginBottom: 4, color: '#666' }}>表单名称</div>
                <Input
                  value={meta.name}
                  maxLength={100}
                  placeholder="如：用户满意度调查"
                  onChange={(event) => setMeta({ ...meta, name: event.target.value })}
                />
              </div>
              <div>
                <div style={{ marginBottom: 4, color: '#666' }}>表单标识</div>
                <Input
                  value={meta.form_code}
                  placeholder="如：satisfaction_2026"
                  onChange={(event) => setMeta({ ...meta, form_code: event.target.value })}
                />
              </div>
              <div>
                <div style={{ marginBottom: 4, color: '#666' }}>表单类型</div>
                <Select
                  style={{ width: '100%' }}
                  value={meta.form_type}
                  options={FORM_TYPE_OPTIONS}
                  onChange={(value) => setMeta({ ...meta, form_type: value })}
                />
              </div>
              <div>
                <div style={{ marginBottom: 4, color: '#666' }}>表单描述（H5 顶部展示）</div>
                <Input
                  value={meta.description}
                  maxLength={200}
                  placeholder="选填"
                  onChange={(event) => setMeta({ ...meta, description: event.target.value })}
                />
              </div>
            </div>
          </Card>

          <Card
            size="small"
            title={t('表单字段（{count}）', { count: fields.length })}
            extra={<span style={{ color: '#999', fontSize: 12 }}>点击字段卡片编辑，右侧调整属性</span>}
          >
            {fields.length === 0 ? (
              <Empty description="从左侧点击组件开始搭建表单" />
            ) : (
              <Space direction="vertical" style={{ width: '100%' }} size={8}>
                {fields.map((field, index) => (
                  <div
                    key={field._key}
                    onClick={() => {
                      setSelectedKey(field._key || null);
                      setActiveTab('props');
                    }}
                    style={{
                      border: `1px solid ${field._key === selectedKey ? '#1677ff' : '#e5e7eb'}`,
                      background: field._key === selectedKey ? '#f0f7ff' : '#fff',
                      borderRadius: 8,
                      padding: '10px 12px',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 10,
                    }}
                  >
                    <Tag color="blue" style={{ margin: 0 }}>{index + 1}</Tag>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 500 }}>
                        {field.label}
                        {field.required && <span style={{ color: '#ff4d4f', marginLeft: 4 }}>*</span>}
                      </div>
                      <div style={{ color: '#999', fontSize: 12 }}>
                        {FIELD_TYPE_META[field.type]?.label} · {field.name}
                      </div>
                    </div>
                    <Space size={0} onClick={(event) => event.stopPropagation()}>
                      <Tooltip title="上移">
                        <Button size="small" type="text" icon={<ArrowUpOutlined />} disabled={index === 0} onClick={() => moveField(index, -1)} />
                      </Tooltip>
                      <Tooltip title="下移">
                        <Button size="small" type="text" icon={<ArrowDownOutlined />} disabled={index === fields.length - 1} onClick={() => moveField(index, 1)} />
                      </Tooltip>
                      <Tooltip title="复制字段">
                        <Button size="small" type="text" icon={<CopyOutlined />} onClick={() => duplicateField(index)} />
                      </Tooltip>
                      <Tooltip title="删除字段">
                        <Button size="small" type="text" danger icon={<DeleteOutlined />} onClick={() => removeField(index)} />
                      </Tooltip>
                    </Space>
                  </div>
                ))}
              </Space>
            )}
          </Card>
        </div>

        <Card size="small" style={{ width: 340, flex: '0 0 340px' }}>
          <Tabs
            activeKey={activeTab}
            onChange={setActiveTab}
            items={[
              {
                key: 'props',
                label: '字段属性',
                children: selectedField ? (
                  <Space direction="vertical" style={{ width: '100%' }} size={12}>
                    <div>
                      <div style={{ marginBottom: 4, color: '#666' }}>字段名称</div>
                      <Input
                        value={selectedField.label}
                        maxLength={60}
                        onChange={(event) => updateField({ label: event.target.value })}
                      />
                    </div>
                    <div>
                      <div style={{ marginBottom: 4, color: '#666' }}>字段标识（提交数据键名）</div>
                      <Input
                        value={selectedField.name}
                        onChange={(event) => updateField({ name: event.target.value })}
                      />
                    </div>
                    <div>
                      <div style={{ marginBottom: 4, color: '#666' }}>字段类型</div>
                      <Select
                        style={{ width: '100%' }}
                        value={selectedField.type}
                        options={FIELD_TYPE_OPTIONS}
                        onChange={(value: FormFieldType) => {
                          const patch: Partial<FormField> = { type: value };
                          if (OPTION_FIELD_TYPES.includes(value) && !selectedField.options?.length) {
                            patch.options = ['选项1', '选项2'];
                          }
                          if (value === 'rating') patch.max = 5;
                          updateField(patch);
                        }}
                      />
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ color: '#666' }}>必填</span>
                      <Switch checked={!!selectedField.required} onChange={(checked) => updateField({ required: checked })} />
                    </div>
                    <div>
                      <div style={{ marginBottom: 4, color: '#666' }}>占位提示</div>
                      <Input
                        value={selectedField.placeholder}
                        placeholder="选填"
                        onChange={(event) => updateField({ placeholder: event.target.value })}
                      />
                    </div>
                    <div>
                      <div style={{ marginBottom: 4, color: '#666' }}>帮助说明</div>
                      <Input
                        value={selectedField.help}
                        placeholder="显示在输入框下方"
                        onChange={(event) => updateField({ help: event.target.value })}
                      />
                    </div>

                    {OPTION_FIELD_TYPES.includes(selectedField.type) && (
                      <>
                        <Divider style={{ margin: '4px 0' }} />
                        <div style={{ color: '#666' }}>选项配置</div>
                        <Space direction="vertical" style={{ width: '100%' }} size={6}>
                          {(selectedField.options || []).map((option, optionIndex) => (
                            <div key={optionIndex} style={{ display: 'flex', gap: 6 }}>
                              <Input
                                value={option}
                                onChange={(event) => updateOption(optionIndex, event.target.value)}
                              />
                              <Button
                                danger
                                icon={<DeleteOutlined />}
                                onClick={() => removeOption(optionIndex)}
                              />
                            </div>
                          ))}
                          <Button block icon={<PlusOutlined />} onClick={addOption}>
                            添加选项
                          </Button>
                        </Space>
                      </>
                    )}

                    {selectedField.type === 'number' && (
                      <>
                        <Divider style={{ margin: '4px 0' }} />
                        <div>
                          <div style={{ marginBottom: 4, color: '#666' }}>最小值 / 最大值</div>
                          <Space>
                            <InputNumber
                              placeholder="不限"
                              value={selectedField.min}
                              onChange={(value) => updateField({ min: value ?? undefined })}
                            />
                            <InputNumber
                              placeholder="不限"
                              value={selectedField.max}
                              onChange={(value) => updateField({ max: value ?? undefined })}
                            />
                          </Space>
                        </div>
                      </>
                    )}

                    {(selectedField.type === 'text' || selectedField.type === 'textarea') && (
                      <>
                        <Divider style={{ margin: '4px 0' }} />
                        <div>
                          <div style={{ marginBottom: 4, color: '#666' }}>最大长度</div>
                          <InputNumber
                            min={1}
                            max={5000}
                            style={{ width: '100%' }}
                            value={selectedField.max_length}
                            onChange={(value) => updateField({ max_length: value ?? undefined })}
                          />
                        </div>
                      </>
                    )}

                    {selectedField.type === 'rating' && (
                      <Alert type="info" showIcon message="评分固定为 1-5 星，提交值范围由服务端校验。" />
                    )}
                  </Space>
                ) : (
                  <Empty description="请选择左侧字段进行配置" />
                ),
              },
              {
                key: 'preview',
                label: '实时预览',
                children: (
                  <div style={{ background: '#f5f7fa', borderRadius: 8, padding: 16 }}>
                    <div style={{ background: '#fff', borderRadius: 8, padding: 16 }}>
                      <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 4 }}>
                        {meta.name || '未命名表单'}
                      </div>
                      {meta.description && (
                        <div style={{ color: '#888', fontSize: 12, marginBottom: 12 }}>{meta.description}</div>
                      )}
                      {fields.length === 0 ? (
                        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无字段" />
                      ) : (
                        <Space direction="vertical" style={{ width: '100%' }} size={14}>
                          {fields.map((field) => (
                            <div key={field._key}>
                              <div style={{ marginBottom: 6 }}>
                                {field.label}
                                {field.required && <span style={{ color: '#ff4d4f', marginLeft: 4 }}>*</span>}
                              </div>
                              {renderControl(field)}
                              {field.help && (
                                <div style={{ color: '#999', fontSize: 12, marginTop: 4 }}>{field.help}</div>
                              )}
                            </div>
                          ))}
                          <Button type="primary" block>提交</Button>
                        </Space>
                      )}
                    </div>
                  </div>
                ),
              },
            ]}
          />
        </Card>
      </div>
    </div>
  );
};

export default FormEditor;
