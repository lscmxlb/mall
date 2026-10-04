import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Tabs, Space } from 'antd';
import { PlusOutlined, EditOutlined, SwapOutlined, HistoryOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { warehouseApi } from '../../services/api';

const { Option } = Select;

const WarehouseManagement: React.FC = () => {
  const navigate = useNavigate();
  const [warehouses, setWarehouses] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingWarehouse, setEditingWarehouse] = useState<any>(null);
  const [form] = Form.useForm();

  // 库存商品
  const [goodsWarehouseId, setGoodsWarehouseId] = useState<number | undefined>(undefined);
  const [goods, setGoods] = useState<any[]>([]);
  const [goodsLoading, setGoodsLoading] = useState(false);
  const [goodsPage, setGoodsPage] = useState(1);
  const [goodsCount, setGoodsCount] = useState(0);

  // 库存调整
  const [adjustVisible, setAdjustVisible] = useState(false);
  const [adjustingGoods, setAdjustingGoods] = useState<any>(null);
  const [adjustForm] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.list();
      setWarehouses(res.data?.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  const fetchGoods = async (p = 1) => {
    setGoodsLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (goodsWarehouseId) params.warehouse_id = goodsWarehouseId;
      const res = await warehouseApi.listGoods(params);
      setGoods(res.data?.results || []);
      setGoodsCount(res.data?.count || 0);
      setGoodsPage(p);
    } catch (e) {
      message.error('加载库存商品失败');
    }
    setGoodsLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingWarehouse) {
        await warehouseApi.update(editingWarehouse.id, values);
        message.success('仓库已更新');
      } else {
        await warehouseApi.create(values);
        message.success('仓库已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const openAdjust = (record: any) => {
    setAdjustingGoods(record);
    adjustForm.resetFields();
    setAdjustVisible(true);
  };

  const handleAdjust = async () => {
    const values = await adjustForm.validateFields();
    try {
      const res = await warehouseApi.adjustGoods({
        sku_id: adjustingGoods.sku,
        warehouse_id: adjustingGoods.warehouse,
        change_quantity: values.change_quantity,
        remark: values.remark || '',
      });
      message.success(`调整成功，当前库存 ${res.data?.quantity ?? ''}，锁定 ${res.data?.locked_quantity ?? ''}`);
      setAdjustVisible(false);
      fetchGoods(goodsPage);
    } catch (err: any) {
      message.error(err?.response?.data?.error || '调整失败');
    }
  };

  const warehouseColumns = [
    { title: '仓库名称', dataIndex: 'name', key: 'name' },
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => {
      const map: Record<string, string> = { self: '自营', third_party: '第三方', store: '门店' };
      return map[v] || v;
    }},
    { title: '联系人', dataIndex: 'contact', key: 'contact' },
    { title: '电话', dataIndex: 'phone', key: 'phone' },
    { title: '地址', dataIndex: 'address', key: 'address', ellipsis: true },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag> },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', render: (v: boolean) => v ? <Tag color="blue">默认</Tag> : '-' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingWarehouse(record); form.setFieldsValue(record); setModalVisible(true); }} />
      ),
    },
  ];

  const goodsColumns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: 'SKU', dataIndex: 'sku_display', key: 'sku_display', render: (v: string) => v || '-' },
    { title: '库存', dataIndex: 'quantity', key: 'quantity' },
    { title: '锁定', dataIndex: 'locked_quantity', key: 'locked_quantity' },
    {
      title: '可用', key: 'available',
      render: (_: any, record: any) => Math.max(0, (record.quantity || 0) - (record.locked_quantity || 0)),
    },
    { title: '库位', dataIndex: 'location', key: 'location', render: (v: string) => v || '-' },
    { title: '最低预警', dataIndex: 'min_quantity', key: 'min_quantity' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Button
          type="link"
          icon={<SwapOutlined />}
          disabled={!record.sku}
          onClick={() => openAdjust(record)}
        >
          调整库存
        </Button>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>仓库管理</h2>
        <Space>
          <Button icon={<HistoryOutlined />} onClick={() => navigate('/inventory-logs')}>
            库存流水
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingWarehouse(null); form.resetFields(); setModalVisible(true); }}>
            新增仓库
          </Button>
        </Space>
      </div>

      <Tabs
        items={[
          {
            key: 'warehouses',
            label: '仓库',
            children: (
              <Table columns={warehouseColumns} dataSource={warehouses} rowKey="id" loading={loading} />
            ),
          },
          {
            key: 'goods',
            label: '库存商品',
            children: (
              <>
                <div style={{ marginBottom: 16 }}>
                  <Space>
                    <span>仓库:</span>
                    <Select
                      style={{ width: 200 }}
                      placeholder="全部仓库"
                      allowClear
                      value={goodsWarehouseId}
                      onChange={(v) => { setGoodsWarehouseId(v); }}
                    >
                      {warehouses.map((w) => (
                        <Option key={w.id} value={w.id}>{w.name}</Option>
                      ))}
                    </Select>
                    <Button type="primary" onClick={() => fetchGoods(1)}>查询</Button>
                  </Space>
                </div>
                <Table
                  columns={goodsColumns}
                  dataSource={goods}
                  rowKey="id"
                  loading={goodsLoading}
                  pagination={{ current: goodsPage, pageSize: 20, total: goodsCount, onChange: (p) => fetchGoods(p) }}
                />
              </>
            ),
          },
        ]}
        onChange={(key) => { if (key === 'goods' && goods.length === 0) fetchGoods(1); }}
      />

      <Modal title={editingWarehouse ? '编辑仓库' : '新增仓库'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="仓库名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="仓库编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="type" label="仓库类型" initialValue="self">
            <Select>
              <Option value="self">自营仓库</Option>
              <Option value="third_party">第三方仓库</Option>
              <Option value="store">门店仓库</Option>
            </Select>
          </Form.Item>
          <Form.Item name="contact" label="联系人" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="province" label="省份" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="city" label="城市" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="district" label="区县" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="address" label="详细地址" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="is_default" label="是否默认仓库" valuePropName="checked" initialValue={false}>
            <Input type="checkbox" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="库存调整"
        open={adjustVisible}
        onOk={handleAdjust}
        onCancel={() => setAdjustVisible(false)}
        okText="确认调整"
        cancelText="取消"
      >
        {adjustingGoods && (
          <div style={{ marginBottom: 16, color: '#666' }}>
            <div>商品：{adjustingGoods.product_name}（{adjustingGoods.sku_display || '-'}）</div>
            <div>仓库：{adjustingGoods.warehouse_name}</div>
            <div>当前库存：{adjustingGoods.quantity}，锁定：{adjustingGoods.locked_quantity}</div>
          </div>
        )}
        <Form form={adjustForm} layout="vertical">
          <Form.Item
            name="change_quantity"
            label="调整数量（正数入库 / 负数出库）"
            rules={[{ required: true, message: '请输入调整数量' }]}
          >
            <InputNumber style={{ width: '100%' }} placeholder="如：+10 或 -5" />
          </Form.Item>
          <Form.Item name="remark" label="备注">
            <Input placeholder="调整原因（可选）" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default WarehouseManagement;
