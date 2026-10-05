import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Space, message, Card, Divider, InputNumber, Upload, Tag } from 'antd';
import { ArrowLeftOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const { TextArea } = Input;

interface MediaValue {
  id?: number;
  url?: string;
}

const MediaUpload: React.FC<{ value?: MediaValue; onChange?: (v?: MediaValue) => void }> = ({ value, onChange }) => {
  const [uploading, setUploading] = useState(false);

  const handleUpload = async (file: File) => {
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('title', file.name);
      fd.append('file_type', 'image');
      const res = await merchantApi.uploadMedia(fd);
      const media = res?.data ?? res;
      onChange?.({ id: media.id, url: media.url });
      message.success('上传成功');
    } catch (e: any) {
      message.error(e?.message || '上传失败');
    } finally {
      setUploading(false);
    }
  };

  if (value?.url) {
    return (
      <Space>
        <img src={value.url} alt="素材" style={{ maxWidth: 160, maxHeight: 120, objectFit: 'contain', border: '1px solid #f0f0f0', borderRadius: 4 }} />
        <Button size="small" danger onClick={() => onChange?.(undefined)}>移除</Button>
      </Space>
    );
  }
  return (
    <Upload
      showUploadList={false}
      accept="image/*"
      beforeUpload={(file) => { handleUpload(file as unknown as File); return false; }}
    >
      <Button icon={<UploadOutlined />} loading={uploading}>上传图片</Button>
    </Upload>
  );
};

const statusColors: Record<string, string> = { pending: 'orange', approved: 'green', suspended: 'red', rejected: 'default' };
const statusLabels: Record<string, string> = { pending: '待审核', approved: '已通过', suspended: '已停用', rejected: '已驳回' };

const MerchantForm: React.FC = () => {
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [loading, setLoading] = useState(false);
  const [isEditing] = useState(!!id);
  const [merchant, setMerchant] = useState<any>(null);

  useEffect(() => {
    if (id) loadMerchant(Number(id));
  }, [id]);

  const loadMerchant = async (merchantId: number) => {
    try {
      const res = await merchantApi.detail(merchantId);
      const data = res?.data ?? res;
      setMerchant(data);
      form.setFieldsValue({
        name: data.name,
        contact_name: data.contact_name,
        phone: data.phone,
        description: data.description,
        license_number: data.license_number,
        commission_rate: data.commission_rate ? Number(data.commission_rate) * 100 : undefined,
        logo: data.logo ? { id: data.logo.id, url: data.logo.url } : undefined,
        business_license: data.business_license ? { id: data.business_license.id, url: data.business_license.url } : undefined,
      });
    } catch {
      message.error('加载入驻商信息失败');
    }
  };

  const onFinish = async (values: any) => {
    setLoading(true);
    try {
      const data = {
        name: values.name,
        contact_name: values.contact_name || '',
        phone: values.phone || '',
        description: values.description || '',
        license_number: values.license_number || '',
        commission_rate: values.commission_rate !== undefined && values.commission_rate !== null
          ? values.commission_rate / 100
          : null,
        logo_id: values.logo?.id ?? null,
        business_license_id: values.business_license?.id ?? null,
      };
      if (id) {
        await merchantApi.update(Number(id), data);
        message.success('入驻商更新成功');
      } else {
        await merchantApi.create(data);
        message.success('入驻商创建成功');
      }
      navigate('/merchants');
    } catch (e: any) {
      message.error(e?.message || '提交失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <Button icon={<ArrowLeftOutlined />} style={{ marginBottom: 16 }} onClick={() => navigate('/merchants')}>返回</Button>
      <Card title={isEditing ? `编辑入驻商${merchant?.code ? `（${merchant.code}）` : ''}` : '新增入驻商'}>
        <Form form={form} layout="vertical" onFinish={onFinish}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <Form.Item name="name" label="入驻商名称" rules={[{ required: true, message: '请输入入驻商名称' }]}>
              <Input />
            </Form.Item>
            <Form.Item label="状态">
              {isEditing && merchant ? (
                <Tag color={statusColors[merchant.status]}>{statusLabels[merchant.status]}</Tag>
              ) : (
                <Tag color="orange">待审核（创建后生效）</Tag>
              )}
            </Form.Item>
            <Form.Item name="contact_name" label="联系人">
              <Input />
            </Form.Item>
            <Form.Item name="phone" label="联系电话">
              <Input />
            </Form.Item>
            <Form.Item name="license_number" label="营业执照号">
              <Input />
            </Form.Item>
            <Form.Item name="commission_rate" label="佣金率覆盖（空=按类目）">
              <InputNumber min={0} max={100} step={0.5} style={{ width: '100%' }} addonAfter="%" placeholder="留空按类目抽佣" />
            </Form.Item>
          </div>
          <Divider orientation="left">资质素材</Divider>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <Form.Item name="logo" label="Logo">
              <MediaUpload />
            </Form.Item>
            <Form.Item name="business_license" label="营业执照">
              <MediaUpload />
            </Form.Item>
          </div>
          <Form.Item name="description" label="简介">
            <TextArea rows={3} />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>{isEditing ? '更新' : '创建'}</Button>
              <Button onClick={() => navigate('/merchants')}>取消</Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
};

export default MerchantForm;
