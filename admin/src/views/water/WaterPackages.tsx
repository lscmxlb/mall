import React, { useMemo, useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, useOptions, usePagedList } from './shared';

const WATER_TYPES = [
  { value: 0, label: '普通商品' },
  { value: 1, label: '水票' },
  { value: 2, label: '促销套餐' },
  { value: 3, label: '配送费' },
];

const TYPE_COLOR: Record<number, string> = { 0: 'default', 1: 'blue', 2: 'green', 3: 'orange' };

const listLoader = (params: Record<string, any>) => apiClient.get('/water/product-configs/', params);

const WaterPackages: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [reloadToken, setReloadToken] = useState(0);
  const { rows, total, page, setPage, loading, refresh } = usePagedList(
    listLoader, filters, reloadToken,
  );
  const products = useOptions('/products/');
  const waterConfigs = useOptions('/water/product-configs/');
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);

  const productOptions = useMemo(
    () => products.map((item: any) => ({
      value: item.id,
      label: `${item.title || item.name || item.id}${item.sku_code ? `（${item.sku_code}）` : ''}`,
    })),
    [products],
  );

  const baseOptions = useMemo(
    () => waterConfigs
      .filter((item: any) => item.water_type === 1)
      .map((item: any) => ({
        value: item.product,
        label: item.product_name || `#${item.product}`,
      })),
    [waterConfigs],
  );

  const openModal = (record?: any) => {
    setEditing(record || null);
    setOpen(true);
    form.resetFields();
    form.setFieldsValue(record || {
      water_type: 1,
      is_bucket_deposit: false,
      deposit_price: 0,
      buy_count: 0,
      give_buckets: 0,
      expire_days: 365,
      delivery_fee: 0,
      delivery_fee_once: true,
      min_delivery_buckets: 0,
      credit_amount: 0,
      allow_pickup: true,
      sort: 0,
      status: true,
    });
  };

  const closeModal = () => {
    setOpen(false);
    setEditing(null);
  };

  const submit = async () => {
    const values = await form.validateFields();
    setSubmitting(true);
    try {
      if (editing) {
        await apiClient.put(`/water/product-configs/${editing.id}/`, values);
        message.success('套餐配置已更新');
      } else {
        await apiClient.post('/water/product-configs/', values);
        message.success('套餐配置已创建');
      }
      closeModal();
      refresh();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    } finally {
      setSubmitting(false);
    }
  };

  const remove = async (record: any) => {
    try {
      await apiClient.delete(`/water/product-configs/${record.id}/`);
      message.success('已删除');
      refresh();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const toggleStatus = async (record: any, checked: boolean) => {
    try {
      await apiClient.put(`/water/product-configs/${record.id}/`, { ...record, status: checked });
      message.success(checked ? '已启用' : '已停用');
      refresh();
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  return (
    <Card
      title="套餐配置"
      extra={(
        <Space>
          <Input.Search
            allowClear
            placeholder="按商品名称搜索"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={(value) => setFilters((prev) => ({ ...prev, keyword: value || undefined }))}
            style={{ width: 220 }}
          />
          <Select
            allowClear
            placeholder="业务类型"
            style={{ width: 140 }}
            options={WATER_TYPES}
            onChange={(value) => setFilters((prev) => ({ ...prev, water_type: value }))}
          />
          <Select
            allowClear
            placeholder="状态"
            style={{ width: 110 }}
            options={[{ value: true, label: '启用' }, { value: false, label: '停用' }]}
            onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
          />
          <Button icon={<ReloadOutlined />} onClick={() => { setKeyword(''); setFilters({}); setReloadToken((v) => v + 1); }}>
            重置
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openModal()}>
            新建套餐
          </Button>
        </Space>
      )}
    >
      <Table
        rowKey="id"
        size="small"
        loading={loading}
        dataSource={rows}
        pagination={{
          current: page,
          total,
          pageSize: 20,
          showSizeChanger: false,
          onChange: setPage,
        }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          {
            title: '商品',
            dataIndex: 'product_name',
            render: (value, record: any) => value || `#${record.product}`,
          },
          {
            title: '归属基础水种',
            dataIndex: 'base_product_name',
            width: 160,
            render: (value: string, record: any) => (
              record.water_type === 2 ? (value || <Tag color="red">未设置</Tag>) : '-'
            ),
          },
          {
            title: '类型',
            dataIndex: 'water_type',
            width: 110,
            render: (value: number, record: any) => (
              <Tag color={TYPE_COLOR[value] || 'default'}>{record.water_type_display || value}</Tag>
            ),
          },
          {
            title: '买赠',
            width: 150,
            render: (_: any, record: any) => (
              record.buy_count || record.give_buckets
                ? `买 ${record.buy_count} 赠 ${record.give_buckets} · 共 ${record.total_buckets} 桶`
                : '-'
            ),
          },
          {
            title: '押金',
            width: 130,
            render: (_: any, record: any) => (
              record.is_bucket_deposit ? `${amountText(record.deposit_price)}/桶` : '不收'
            ),
          },
          {
            title: '配送费',
            width: 120,
            render: (_: any, record: any) => (
              `${amountText(record.delivery_fee)}${record.delivery_fee_once ? '/单' : '/程'}`
            ),
          },
          { title: '起送桶数', dataIndex: 'min_delivery_buckets', width: 100 },
          { title: '有效期(天)', dataIndex: 'expire_days', width: 100 },
          {
            title: '自提',
            dataIndex: 'allow_pickup',
            width: 80,
            render: (value: boolean) => (value ? <Tag color="green">允许</Tag> : <Tag>禁止</Tag>),
          },
          { title: '排序', dataIndex: 'sort', width: 80 },
          {
            title: '状态',
            dataIndex: 'status',
            width: 90,
            render: (value: boolean, record: any) => (
              <Switch checked={value} size="small" onChange={(checked) => toggleStatus(record, checked)} />
            ),
          },
          {
            title: '操作',
            width: 140,
            render: (_: any, record: any) => (
              <Space size={4}>
                <Button size="small" type="link" onClick={() => openModal(record)}>编辑</Button>
                <Popconfirm title="确认删除该套餐配置？" onConfirm={() => remove(record)}>
                  <Button size="small" type="link" danger>删除</Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? `编辑套餐配置 #${editing.id}` : '新建套餐配置'}
        open={open}
        onCancel={closeModal}
        onOk={submit}
        confirmLoading={submitting}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item
            name="product"
            label="商品"
            rules={[{ required: true, message: '请选择商品' }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              placeholder="选择商品"
              options={productOptions}
            />
          </Form.Item>
          <Form.Item name="water_type" label="业务类型" rules={[{ required: true }]}>
            <Select options={WATER_TYPES} />
          </Form.Item>
          <Form.Item noStyle shouldUpdate={(prev, next) => prev.water_type !== next.water_type}>
            {() => (form.getFieldValue('water_type') === 2 ? (
              <Form.Item
                name="base_product"
                label="归属基础水种"
                rules={[{ required: true, message: '促销套餐必须归属水票类基础水种' }]}
                extra="水票到账、押金、配送与佣金均按基础水种归集"
              >
                <Select
                  showSearch
                  optionFilterProp="label"
                  placeholder="选择水票类基础商品"
                  options={baseOptions}
                />
              </Form.Item>
            ) : null)}
          </Form.Item>
          <Space size={16} style={{ display: 'flex' }}>
            <Form.Item name="buy_count" label="购买桶数" style={{ width: 150 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="give_buckets" label="赠送桶数" style={{ width: 150 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item noStyle shouldUpdate>
              {() => (
                <Form.Item label="到账总桶数">
                  <Input
                    disabled
                    value={Number(form.getFieldValue('buy_count') || 0) + Number(form.getFieldValue('give_buckets') || 0)}
                  />
                </Form.Item>
              )}
            </Form.Item>
          </Space>
          <Form.Item name="expire_days" label="水票有效期（天）">
            <InputNumber min={1} style={{ width: 180 }} />
          </Form.Item>
          <Space size={16} style={{ display: 'flex' }}>
            <Form.Item name="is_bucket_deposit" label="收取循环桶押金" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item noStyle shouldUpdate={(prev, next) => prev.is_bucket_deposit !== next.is_bucket_deposit}>
              {() => (form.getFieldValue('is_bucket_deposit') ? (
                <Form.Item name="deposit_price" label="单桶押金（元）" style={{ width: 180 }}>
                  <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                </Form.Item>
              ) : null)}
            </Form.Item>
          </Space>
          <Space size={16} style={{ display: 'flex' }}>
            <Form.Item name="delivery_fee" label="配送费（元）" style={{ width: 180 }}>
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="delivery_fee_once" label="一单一程只收一次" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="min_delivery_buckets" label="起送桶数" style={{ width: 160 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Space size={16} style={{ display: 'flex' }}>
            <Form.Item name="credit_amount" label="固定信用额度（元）" style={{ width: 200 }}>
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="allow_pickup" label="允许网点自提" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="sort" label="排序" style={{ width: 120 }}>
              <InputNumber style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="status" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
        </Form>
      </Modal>
    </Card>
  );
};

export default WaterPackages;