import React, { useState, useEffect } from 'react';
import { Loading, Button } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import ProductCard from '../components/ProductCard';
import EmptyState from '../components/EmptyState';
import { productApi, type Product } from '../api/product';
import { useAuth } from '../hooks/useAuth';

export default function FavoritesPage() {
  const navigate = useNavigate();
  const { authenticated } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!authenticated) {
      navigate('/h5/login');
      return;
    }
    productApi.getFavorites({ page: 1, page_size: 50 })
      .then((res) => {
        setProducts(res.results || []);
        setLoading(false);
      })
      .catch(() => {
        setLoading(false);
      });
  }, [authenticated, navigate]);

  if (loading) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  return (
    <div className="h5-page h5-favorites">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>我的收藏</span>
        <div style={{ width: 20 }} />
      </div>

      {products.length === 0 ? (
        <EmptyState
          description="暂无收藏商品"
          action={<Button color="primary" onClick={() => navigate('/h5/products')}>去逛逛</Button>}
        />
      ) : (
        <div className="h5-product-grid">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </div>
  );
}
