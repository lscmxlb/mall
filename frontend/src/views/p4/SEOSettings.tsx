import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Card, message, Divider, Table, Popconfirm, Space } from 'antd';
import { SaveOutlined, EditOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import { configApi } from '../../services/api';

const { TextArea } = Input;

const SEOSettings: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();
  const [seoItems, setSeoItems] = useState<any[]>([]);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [editForm] = Form.useForm();

  const fetchConfigs = async () => {
    try {
      const res = await configApi.list({ page_size: 100 });
      const seo = (res.results || []).filter((r: any) => r.key?.startsWith('seo_') || ['site_title', 'site_description', 'site_keywords'].includes(r.key));
      setSeoItems(seo);
      const formValues: any = {};
      seo.forEach((s: any) => { formValues[s.key] = s.value; });
      form.setFieldsValue(formValues);
    } catch { message.error('获取配置失败'); }
  };

  useEffect(() => { fetchConfigs(); }, []);

  const handleSave = async (values: any) => {
    setLoading(true);
    try {
      const promises = Object.entries(values).map(([key, value]) => {
        const existing = seoItems.find((s: any) => s.key === key);
        if (existing) {
          return configApi.updateConfig(existing.id, { ...existing, key, value });
        }
        return configApi.create({ key, value, description: `SEO: ${key}` });
      });
      await Promise.all(promises);
      message.success('保存成功');
      fetchConfigs();
    } catch { message.error('保存失败'); }
    finally { setLoading(false); }
  };

  return (
    <div>
      <h2>SEO 设置</h2>
      <Card title="站点基本信息">
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="site_title" label="站点标题">
            <Input placeholder="我的商城 - 精选好物" />
          </Form.Item>
          <Form.Item name="site_keywords" label="站点关键词">
            <Input placeholder="电商,商城,精选好物" />
          </Form.Item>
          <Form.Item name="site_description" label="站点描述">
            <TextArea rows={3} placeholder="一个精选好物的电商平台..." />
          </Form.Item>
          <Form.Item name="seo_og_title" label="Open Graph 标题">
            <Input />
          </Form.Item>
          <Form.Item name="seo_og_description" label="Open Graph 描述">
            <TextArea rows={2} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" icon={<SaveOutlined />} loading={loading} htmlType="submit">
              保存设置
            </Button>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
};

export default SEOSettings;
