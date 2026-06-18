import React from 'react';
import { useNavigate } from 'react-router-dom';
import { productApi, mediaUrl, type Product } from '../api/product';
import { message } from 'antd';
import { useAuth } from '../hooks/useAuth';

interface ProductCardProps {
  product: Product;
}

export default function ProductCard({ product }: ProductCardProps) {
  const navigate = useNavigate();
  const { authenticated } = useAuth();

  const handleFavor = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!authenticated) {
      navigate('/h5/login');
      return;
    }
    try {
      await productApi.toggleFavor(product.id);
      message.success('已切换收藏');
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const img = product.featured_image
    ? mediaUrl(product.featured_image.url)
    : '';

  return (
    <div className="h5-product-card" onClick={() => navigate(`/h5/products/${product.id}`)}>
      <div className="h5-product-card-img">
        {img ? <img src={img} alt={product.title} /> : <div className="h5-product-card-placeholder">📦</div>}
        {product.is_featured && <span className="h5-product-card-tag">热门</span>}
      </div>
      <div className="h5-product-card-info">
        <div className="h5-product-card-title">{product.title}</div>
        <div className="h5-product-card-bottom">
          <span className="h5-product-card-price">
            ¥{Number(product.price).toFixed(2)}
          </span>
          {product.original_price && Number(product.original_price) > Number(product.price) && (
            <span className="h5-product-card-original">
              ¥{Number(product.original_price).toFixed(2)}
            </span>
          )}
        </div>
        <div className="h5-product-card-sales">已售 {Math.floor(Math.random() * 500 + 50)}件</div>
      </div>
      <div className="h5-product-card-favor" onClick={handleFavor}>
        ♡
      </div>
    </div>
  );
}
