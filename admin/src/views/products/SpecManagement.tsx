import React, { useState, useEffect } from 'react';
import { Select, message } from 'antd';
import { productApi } from '../../services/api';
import SkuManagement from '../../components/management/SkuManagement';

/**
 * 商品规格管理：选择商品后复用 SKU 矩阵（规格类型/规格值/SKU 一体化维护）。
 */
const SpecManagement: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [selectedProductId, setSelectedProductId] = useState<number>();

  const loadProducts = async () => {
    try {
      const res = await productApi.list({ page_size: 100 });
      const results = res?.data?.results ?? [];
      setProducts(results);
      if (!selectedProductId && results.length) {
        setSelectedProductId(results[0].id);
      }
    } catch (e) {
      message.error('加载商品列表失败');
    }
  };

  useEffect(() => { loadProducts(); }, []);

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

      {selectedProductId ? (
        <SkuManagement productId={selectedProductId} />
      ) : (
        <p style={{ color: '#999' }}>暂无商品，请先到「产品管理」创建商品。</p>
      )}
    </div>
  );
};

export default SpecManagement;
