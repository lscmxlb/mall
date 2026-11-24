import React, { useEffect, useState } from 'react';
import { Button, Input, Select, Space, message } from 'antd';
import { ArrowDownOutlined, ArrowUpOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import { productApi } from '../../../services/api';
import type { ProductParam } from './ProductPreview';

interface ParamsTemplate {
  id: number;
  name: string;
  params: { name: string; required?: boolean }[];
}

interface ParamsEditorProps {
  value?: ProductParam[];
  onChange?: (params: ProductParam[]) => void;
}

const MAX_PARAMS = 30;

const ParamsEditor: React.FC<ParamsEditorProps> = ({ value, onChange }) => {
  const list = value || [];
  const [templates, setTemplates] = useState<ParamsTemplate[]>([]);

  useEffect(() => {
    productApi
      .paramsTemplates()
      .then((res) => setTemplates(res.data?.results || []))
      .catch(() => setTemplates([]));
  }, []);

  const update = (next: ProductParam[]) => onChange?.(next);

  const handleAdd = () => {
    if (list.length >= MAX_PARAMS) {
      message.warning(`最多 ${MAX_PARAMS} 条参数`);
      return;
    }
    update([...list, { name: '', value: '' }]);
  };

  const handleChange = (index: number, key: keyof ProductParam, text: string) => {
    update(list.map((item, i) => (i === index ? { ...item, [key]: text } : item)));
  };

  const handleDelete = (index: number) => {
    update(list.filter((_, i) => i !== index));
  };

  const handleMove = (index: number, offset: number) => {
    const target = index + offset;
    if (target < 0 || target >= list.length) return;
    const next = [...list];
    [next[index], next[target]] = [next[target], next[index]];
    update(next);
  };

  // 模板参数为 [{name, required}]：同名跳过，不覆盖已填值
  const handleApplyTemplate = (templateId: number) => {
    const template = templates.find((t) => t.id === templateId);
    if (!template) return;
    const existing = new Set(list.map((item) => item.name.trim()));
    const additions = (template.params || [])
      .filter((p) => p.name?.trim() && !existing.has(p.name.trim()))
      .map((p) => ({ name: p.name.trim(), value: '' }));
    if (!additions.length) {
      message.info('模板参数已全部存在');
      return;
    }
    if (list.length + additions.length > MAX_PARAMS) {
      message.warning(`带入后将超过 ${MAX_PARAMS} 条上限`);
      return;
    }
    update([...list, ...additions]);
    message.success(`已带入 ${additions.length} 条参数`);
  };

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        {templates.length > 0 && (
          <Select
            placeholder="从模板带入"
            style={{ width: 200 }}
            value={undefined}
            onSelect={(id) => {
              if (typeof id === 'number') handleApplyTemplate(id);
            }}
            options={templates.map((t) => ({ value: t.id, label: t.name }))}
          />
        )}
        <Button icon={<PlusOutlined />} onClick={handleAdd} disabled={list.length >= MAX_PARAMS}>
          添加参数
        </Button>
        <span style={{ color: '#999', fontSize: 12 }}>{list.length}/{MAX_PARAMS}</span>
      </Space>

      {list.length === 0 ? (
        <div style={{ padding: '16px 0', color: '#bbb', fontSize: 13 }}>
          暂无参数，可手动添加或从模板带入（如「品牌」「产地」「规格」）
        </div>
      ) : (
        list.map((item, index) => (
          <Space key={index} style={{ display: 'flex', marginBottom: 8 }} align="start">
            <Input
              placeholder="参数名"
              maxLength={50}
              value={item.name}
              onChange={(e) => handleChange(index, 'name', e.target.value)}
              style={{ width: 160 }}
            />
            <Input
              placeholder="参数值"
              maxLength={500}
              value={item.value}
              onChange={(e) => handleChange(index, 'value', e.target.value)}
              style={{ width: 320 }}
            />
            <Button
              type="text"
              icon={<ArrowUpOutlined />}
              disabled={index === 0}
              onClick={() => handleMove(index, -1)}
            />
            <Button
              type="text"
              icon={<ArrowDownOutlined />}
              disabled={index === list.length - 1}
              onClick={() => handleMove(index, 1)}
            />
            <Button type="text" danger icon={<DeleteOutlined />} onClick={() => handleDelete(index)} />
          </Space>
        ))
      )}
    </div>
  );
};

export default ParamsEditor;