import React, { useState, useEffect } from 'react';
import { Table, Button, message, Popconfirm, Card } from 'antd';
import { productsP1Api } from '../../services/api';

const FavorList: React.FC = () => {
  const [favors, setFavors] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await productsP1Api.listFavors();
      setFavors(res.data?.results || []);
    } catch (e) {
      message.error('加载收藏失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleToggleFavor = async (productId: number) => {
    try {
      await productsP1Api.toggleFavor({ product_id: productId });
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const columns = [
    {
      title: '商品图片', dataIndex: 'product_image', key: 'product_image', width: 80,
      render: (v: string) => v ? <img src={v} alt="" style={{ width: 60, height: 60, objectFit: 'cover', borderRadius: 4 }} /> : '-',
    },
    { title: '商品名称', dataIndex: 'product_name', key: 'product_name' },
    { title: '价格', dataIndex: 'product_price', key: 'product_price', render: (v: string) => `¥${v}` },
    { title: '收藏时间', dataIndex: 'created_at', key: 'created_at' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Popconfirm title="取消收藏?" onConfirm={() => handleToggleFavor(record.product_id)}>
          <Button type="link" danger>取消收藏</Button>
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      <h2>我的收藏</h2>
      <Table columns={columns} dataSource={favors} rowKey="id" loading={loading}
        locale={{ emptyText: '暂无收藏商品' }} />
    </div>
  );
};

export default FavorList;
