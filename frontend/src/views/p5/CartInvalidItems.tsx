import React, { useState } from 'react';
import { Card, Table, Button, Tag, Space, Modal, message } from 'antd';
import { WarningOutlined, DeleteOutlined } from '@ant-design/icons';
import { cartCheckApi } from '../../services/api';

const CartInvalidItems: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const checkInvalid = async () => {
    setLoading(true);
    try {
      const res = await cartCheckApi.checkInvalid();
      setItems(res.invalid_items || []);
      if (res.invalid_count === 0) message.success('购物车中无失效商品');
    } catch { /* silent */ }
    finally { setLoading(false); }
  };

  const columns = [
    { title: 'ID', dataIndex: 'item_id', key: 'item_id', width: 60 },
    { title: '商品ID', dataIndex: 'product_id', key: 'product_id', width: 80 },
    { title: '商品名称', dataIndex: 'product_name', key: 'product_name', ellipsis: true },
    { title: '原因', key: 'reason', width: 100, render: (v: string) => (
      <Tag color="red">{v}</Tag>
    )},
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2><WarningOutlined /> 购物车失效商品</h2>
        <Button type="primary" icon={<SearchOutlined />} onClick={checkInvalid}>检查</Button>
      </div>
      <Table columns={columns} dataSource={items} rowKey="item_id" loading={loading} pagination={false} />
    </div>
  );
};

export default CartInvalidItems;
