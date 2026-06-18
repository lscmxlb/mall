import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Tabs, Space, Select } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import { productApi, skuApi } from '../../services/api';

const SpecManagement: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [selectedProductId, setSelectedProductId] = useState<number>();
  const [specTypes, setSpecTypes] = useState<any[]>([]);
  const [skus, setSkus] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [specTypeModal, setSpecTypeModal] = useState(false);
  const [skuModal, setSkuModal] = useState(false);
  const [editingSku, setEditingSku] = useState<any>(null);
  const [skuForm] = Form.useForm();
  const [specTypeForm] = Form.useForm();

  // Load product list
  const loadProducts = async () => {
    try {
      const res = await productApi.list({ page_size: 100 });
      const results = res?.data?.results ?? res?.results ?? [];
      setProducts(results);
      if (!selectedProductId && results.length) {
        setSelectedProductId(results[0].id);
      }
    } catch (e) {
      message.error('加载商品列表失败');
    }
  };

  useEffect(() => { loadProducts(); }, []);

  // Load specs and SKUs when product changes
  const loadProductSpecs = async (productId: number) => {
    setLoading(true);
    try {
      const [specRes, skuRes] = await Promise.all([
        skuApi.getSpecTypes(productId),
        skuApi.getSkus(productId),
      ]);
      const specData = specRes?.data?.results ?? specRes?.results ?? [];
      const skuData = skuRes?.data?.results ?? skuRes?.results ?? [];
      setSpecTypes(specData);
      setSkus(skuData);
    } catch (e) {
      message.error('加载规格数据失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedProductId) loadProductSpecs(selectedProductId);
  }, [selectedProductId]);

  // Create spec type with values
  const handleCreateSpecType = async () => {
    const values = await specTypeForm.validateFields();
    const valueList = values.values
      .split('\n')
      .map((v: string) => v.trim())
      .filter((v: string) => v);
    if (!valueList.length) {
      message.error('请至少填写一个规格值');
      return;
    }
    try {
      await skuApi.addSpecType(selectedProductId!, { name: values.name, values: valueList });
      message.success('规格类型已创建');
      setSpecTypeModal(false);
      specTypeForm.resetFields();
      loadProductSpecs(selectedProductId!);
    } catch (e: any) {
      message.error(e.response?.data?.error || '创建失败');
    }
  };

  // Delete spec type
  const handleDeleteSpecType = async (id: number) => {
    try {
      await skuApi.deleteSpecType(id);
      message.success('规格类型已删除');
      loadProductSpecs(selectedProductId!);
    } catch (e) {
      message.error('删除失败');
    }
  };

  // Save SKU
  const handleSaveSku = async () => {
    const values = await skuForm.validateFields();
    try {
      await skuApi.saveSku(selectedProductId!, {
        ...values,
        id: editingSku?.id,
      });
      message.success(editingSku ? 'SKU已更新' : 'SKU已创建');
      setSkuModal(false);
      skuForm.resetFields();
      setEditingSku(null);
      loadProductSpecs(selectedProductId!);
    } catch (e: any) {
      message.error(e.response?.data?.error || '保存失败');
    }
  };

  // Delete SKU
  const handleDeleteSku = async (id: number) => {
    try {
      await skuApi.deleteSku(id);
      message.success('SKU已删除');
      loadProductSpecs(selectedProductId!);
    } catch (e) {
      message.error('删除失败');
    }
  };

  const handleEditSku = (record: any) => {
    setEditingSku(record);
    skuForm.setFieldsValue(record);
    setSkuModal(true);
  };

  const handleAddSku = () => {
    setEditingSku(null);
    skuForm.resetFields();
    setSkuModal(true);
  };

  const specTypeColumns = [
    { title: '规格名称', dataIndex: 'name', key: 'name', width: 150 },
    {
      title: '规格值',
      key: 'values',
      render: (_: any, record: any) => (
        <Space wrap>
          {record.values?.map((v: any) => (
            <Tag key={v.id} color="blue">{v.name}</Tag>
          ))}
        </Space>
      ),
    },
    {
      title: '操作',
      key: 'actions',
      width: 100,
      render: (_: any, record: any) => (
        <Popconfirm title="删除规格类型会同时删除关联SKU，确认？" onConfirm={() => handleDeleteSpecType(record.id)}>
          <Button type="link" danger size="small" icon={<DeleteOutlined />}>删除</Button>
        </Popconfirm>
      ),
    },
  ];

  const skuColumns = [
    { title: 'SKU编码', dataIndex: 'coding', key: 'coding', width: 120, render: (v: string) => v || '-' },
    { title: '规格组合', dataIndex: 'spec_display', key: 'spec_display', width: 200 },
    { title: '价格', dataIndex: 'price', key: 'price', width: 100, render: (v: string) => `¥${v}` },
    { title: '库存', dataIndex: 'inventory', key: 'inventory', width: 80 },
    { title: '条形码', dataIndex: 'barcode', key: 'barcode', width: 130, render: (v: string) => v || '-' },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 80,
      render: (v: boolean) => v ? <Tag color="green">启用</Tag> : <Tag color="default">禁用</Tag>,
    },
    {
      title: '操作',
      key: 'actions',
      width: 120,
      render: (_: any, record: any) => (
        <span>
          <Button type="link" size="small" onClick={() => handleEditSku(record)}>编辑</Button>
          <Popconfirm title="确认删除？" onConfirm={() => handleDeleteSku(record.id)}>
            <Button type="link" danger size="small">删除</Button>
          </Popconfirm>
        </span>
      ),
    },
  ];

  return (
    <div>
      <h2>商品规格管理</h2>

      <div style={{ marginBottom: 16 }}>
        选择商品: <Select
          style={{ width: 300 }}
          value={selectedProductId}
          onChange={setSelectedProductId}
          placeholder="请选择商品"
          options={products.map(p => ({ label: p.title, value: p.id }))}
        />
      </div>

      <Tabs
        items={[
          {
            key: '1',
            label: '规格类型',
            children: (
              <div>
                <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                  onClick={() => { specTypeForm.resetFields(); setSpecTypeModal(true); }}
                  disabled={!selectedProductId}>
                  新建规格类型
                </Button>
                <Table columns={specTypeColumns} dataSource={specTypes} rowKey="id"
                  loading={loading} pagination={false} size="middle" />
              </div>
            ),
          },
          {
            key: '2',
            label: 'SKU列表',
            children: (
              <div>
                <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                  onClick={handleAddSku} disabled={!selectedProductId}>
                  新建SKU
                </Button>
                <Table columns={skuColumns} dataSource={skus} rowKey="id"
                  loading={loading} pagination={false} size="middle" />
              </div>
            ),
          },
        ]}
      />

      {/* Spec Type Modal */}
      <Modal title="新建规格类型" open={specTypeModal} onOk={handleCreateSpecType}
        onCancel={() => { setSpecTypeModal(false); specTypeForm.resetFields(); }}>
        <Form form={specTypeForm} layout="vertical">
          <Form.Item name="name" label="规格名称" rules={[{ required: true, message: '请输入规格名称' }]}>
            <Input placeholder="如：颜色、尺码" />
          </Form.Item>
          <Form.Item name="values" label="规格值" rules={[{ required: true, message: '请输入规格值' }]}
            help="每行一个规格值，如：红色{'\n'}绿色{'\n'}蓝色">
            <Input.TextArea rows={5} placeholder="每行一个规格值" />
          </Form.Item>
        </Form>
      </Modal>

      {/* SKU Modal */}
      <Modal title={editingSku ? '编辑SKU' : '新建SKU'} open={skuModal} onOk={handleSaveSku}
        onCancel={() => { setSkuModal(false); skuForm.resetFields(); setEditingSku(null); }}>
        <Form form={skuForm} layout="vertical">
          <Form.Item name="coding" label="SKU编码">
            <Input placeholder="如：SKU-001" />
          </Form.Item>
          <Form.Item name="price" label="价格" rules={[{ required: true, message: '请输入价格' }]}>
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="original_price" label="原价">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="inventory" label="库存" rules={[{ required: true, message: '请输入库存' }]}>
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="weight" label="重量(kg)">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="barcode" label="条形码">
            <Input placeholder="商品条形码" />
          </Form.Item>
          <Form.Item name="is_active" label="状态" valuePropName="checked" initialValue={true}>
            <Select>
              <Select.Option value={true}>启用</Select.Option>
              <Select.Option value={false}>禁用</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SpecManagement;
