import React, { useState, useEffect } from 'react';
import { Table, Button, InputNumber, Space, message, Popconfirm, Tag, Card, Empty } from 'antd';
import { DeleteOutlined, ShoppingCartOutlined, ClearOutlined } from '@ant-design/icons';
import { cartApi } from '../services/api';
import type { ColumnsType } from 'antd/es/table';

interface CartItem {
  id: number;
  product_id: number;
  product_name: string;
  product_image?: string;
  price: string;
  sku_id?: number;
  sku_specs?: string[];
  sku_price: string;
  quantity: number;
  subtotal: string;
}

const Cart: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<CartItem[]>([]);
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);
  const [total, setTotal] = useState(0);

  const fetchCart = async () => {
    setLoading(true);
    try {
      const res: any = await cartApi.list();
      setData(res.data?.results || []);
      setTotal(res.data?.count || 0);
    } catch (err: any) {
      message.error('获取购物车失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchCart(); }, []);

  const handleUpdateQuantity = async (itemId: number, quantity: number) => {
    if (quantity <= 0) return;
    try {
      await cartApi.update(itemId, quantity);
      message.success('已更新');
      fetchCart();
    } catch {
      message.error('更新失败');
    }
  };

  const handleRemove = async (itemId: number) => {
    try {
      await cartApi.remove(itemId);
      message.success('已移除');
      fetchCart();
    } catch {
      message.error('移除失败');
    }
  };

  const handleRemoveBatch = async () => {
    if (selectedRowKeys.length === 0) return;
    try {
      await cartApi.removeBatch(selectedRowKeys as number[]);
      message.success(`已移除 ${selectedRowKeys.length} 件商品`);
      setSelectedRowKeys([]);
      fetchCart();
    } catch {
      message.error('批量移除失败');
    }
  };

  const handleClear = async () => {
    try {
      await cartApi.clear();
      message.success('购物车已清空');
      setSelectedRowKeys([]);
      fetchCart();
    } catch {
      message.error('清空失败');
    }
  };

  const columns: ColumnsType<CartItem> = [
    {
      title: '商品',
      dataIndex: 'product_name',
      key: 'product_name',
      render: (text: string, record: CartItem) => (
        <div>
          <div style={{ fontWeight: 500 }}>{text}</div>
          {record.sku_specs && record.sku_specs.length > 0 && (
            <Tag color="blue" style={{ marginTop: 4 }}>{record.sku_specs.join(' / ')}</Tag>
          )}
        </div>
      ),
    },
    {
      title: '单价',
      dataIndex: 'sku_price',
      key: 'sku_price',
      width: 120,
      render: (val: string) => `¥${val}`,
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 140,
      render: (val: number, record: CartItem) => (
        <InputNumber
          min={1}
          max={999}
          value={val}
          onChange={(v) => v && handleUpdateQuantity(record.id, v)}
          size="small"
        />
      ),
    },
    {
      title: '小计',
      dataIndex: 'subtotal',
      key: 'subtotal',
      width: 120,
      render: (val: string) => <span style={{ color: '#ff4d4f', fontWeight: 600 }}>¥{val}</span>,
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      render: (_, record: CartItem) => (
        <Popconfirm title="确认移除?" onConfirm={() => handleRemove(record.id)}>
          <Button type="text" danger size="small" icon={<DeleteOutlined />}>移除</Button>
        </Popconfirm>
      ),
    },
  ];

  const rowSelection = {
    selectedRowKeys,
    onChange: (keys: React.Key[]) => setSelectedRowKeys(keys),
  };

  const totalPrice = data.reduce((sum, item) => sum + parseFloat(item.subtotal), 0);
  const totalQty = data.reduce((sum, item) => sum + item.quantity, 0);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><ShoppingCartOutlined /> 购物车</h2>
        <Space>
          <Button
            danger
            icon={<DeleteOutlined />}
            onClick={handleRemoveBatch}
            disabled={selectedRowKeys.length === 0}
          >
            移除选中 ({selectedRowKeys.length})
          </Button>
          <Popconfirm title="确认清空购物车?" onConfirm={handleClear}>
            <Button icon={<ClearOutlined />}>清空购物车</Button>
          </Popconfirm>
        </Space>
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        rowSelection={rowSelection}
        locale={{ emptyText: <Empty description="购物车为空" /> }}
        pagination={{ pageSize: 50, total, showTotal: (t) => `共 ${t} 件商品` }}
      />

      {data.length > 0 && (
        <Card style={{ marginTop: 16, textAlign: 'right' }}>
          <Space size="large">
            <span>共 <b>{totalQty}</b> 件商品</span>
            <span style={{ color: '#ff4d4f', fontSize: 18 }}>
              合计: <b>¥{totalPrice.toFixed(2)}</b>
            </span>
            <Button type="primary" size="large" onClick={() => message.info('结算功能开发中')}>
              去结算
            </Button>
          </Space>
        </Card>
      )}
    </div>
  );
};

export default Cart;
