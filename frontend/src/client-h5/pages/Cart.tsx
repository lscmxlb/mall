import React, { useState, useEffect } from 'react';
import { Checkbox, Button, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { message } from 'antd';
import { cartApi, type CartItem } from '../api/cart';
import { mediaUrl } from '../api/client';
import { getUser } from '../api/auth';
import EmptyState from '../components/EmptyState';
import { refreshCartCount } from '../hooks/useCartCount';

export default function CartPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<CartItem[]>([]);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<Set<number>>(new Set());
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    const user = getUser();
    setIsLoggedIn(!!user);
    if (user) {
      loadCart();
    } else {
      setLoading(false);
    }
  }, []);

  if (!isLoggedIn && !loading) {
    return (
      <div className="h5-page h5-cart" style={{ padding: 20, textAlign: 'center' }}>
        <EmptyState
          description="请先登录后查看购物车"
          image={
            <svg viewBox="0 0 24 24" width="64" height="64" fill="#ccc">
              <path d="M7 18c-1.1 0-1.99.9-1.99 2S5.9 22 7 22s2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45c-.16.28-.25.61-.25.96 0 1.1.9 2 2 2h12v-2H7.42c-.14 0-.25-.11-.25-.25l.03-.12.9-1.63h7.45c.75 0 1.41-.41 1.75-1.03l3.58-6.49A1.003 1.003 0 0020 4H5.21l-.94-2H1zm16 16c-1.1 0-1.99.9-1.99 2s.89 2 1.99 2 2-.9 2-2-.9-2-2-2z" />
            </svg>
          }
        />
        <Button color="primary" block onClick={() => navigate('/h5/login')} style={{ marginTop: 20 }}>
          登录后查看
        </Button>
      </div>
    );
  }

  const loadCart = async () => {
    setLoading(true);
    try {
      const res = await cartApi.getList({ page: 1, page_size: 50 });
      setItems(res.results || []);
      setSelected(new Set((res.results || []).map((i: CartItem) => i.id)));
    } catch {
      setItems([]);
    }
    setLoading(false);
  };

  const toggleSelect = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selected.size === items.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(items.map((i) => i.id)));
    }
  };

  const handleQuantityChange = async (id: number, qty: number) => {
    if (qty < 1) return;
    setUpdating((prev) => new Set(prev).add(id));
    try {
      await cartApi.update(id, qty);
      setItems((prev) =>
        prev.map((item) =>
          item.id === id ? { ...item, quantity: qty, subtotal: String(Number(item.price) * qty) } : item,
        ),
      );
      await refreshCartCount();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setUpdating((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  const handleRemove = async (id: number) => {
    try {
      await cartApi.remove(id);
      await loadCart();
      await refreshCartCount();
      Toast.show({ icon: 'success', content: '已删除' });
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const handleClearCart = async () => {
    try {
      await cartApi.clear();
      setItems([]);
      setSelected(new Set());
      await refreshCartCount();
      Toast.show({ icon: 'success', content: '购物车已清空' });
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const selectedItems = items.filter((i) => selected.has(i.id));
  const totalPrice = selectedItems
    .reduce((sum, i) => sum + Number(i.subtotal), 0)
    .toFixed(2);

  if (loading) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="h5-page h5-cart">
        <EmptyState
          description="购物车是空的"
          action={
            <Button color="primary" onClick={() => navigate('/h5')}>
              去逛逛
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="h5-page h5-cart">
      {/* Trust banner */}
      <div className="h5-trust-banner">
        <div className="h5-trust-item">✅ 正品保证</div>
        <div className="h5-trust-item">📦 精选好物</div>
        <div className="h5-trust-item">🔄 售后无忧</div>
      </div>

      {/* Cart header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 16px', background: '#fff', margin: '0 12px 8px', borderRadius: 8 }}>
        <span style={{ fontWeight: 600 }}>购物车 ({items.length})</span>
        <span style={{ fontSize: 13, color: '#999', cursor: 'pointer' }} onClick={handleClearCart}>清空</span>
      </div>

      {/* Cart items */}
      <div style={{ padding: '0 12px' }}>
        {items.map((item) => (
          <div key={item.id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: 12, background: '#fff', borderRadius: 8, marginBottom: 8 }}>
            <div className={`h5-checkbox ${selected.has(item.id) ? 'checked' : ''}`} onClick={() => toggleSelect(item.id)}>
              {selected.has(item.id) && <svg width="12" height="12" viewBox="0 0 12 12"><path d="M10 3L4.5 8.5 2 6" stroke="#fff" strokeWidth="2" fill="none"/></svg>}
            </div>
            <img
              src={item.product_image ? mediaUrl(item.product_image) : ''}
              alt={item.product_name}
              style={{ width: 80, height: 80, objectFit: 'cover', borderRadius: 6 }}
              onClick={() => navigate(`/h5/products/${item.product_id}`)}
            />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 14, color: '#333', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', marginBottom: 4 }}>{item.product_name}</div>
              {item.sku_specs && item.sku_specs.length > 0 && (
                <div style={{ fontSize: 12, color: '#999', marginBottom: 6 }}>
                  {item.sku_specs.map((s: any, i: number) => (
                    <span key={i} style={{ marginRight: 6 }}>{s.value}</span>
                  ))}
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: 15, color: '#f50', fontWeight: 600 }}>¥{Number(item.price).toFixed(2)}</span>
                <div className="h5-qty-stepper">
                  <button className="h5-qty-btn" disabled={item.quantity <= 1} onClick={() => handleQuantityChange(item.id, item.quantity - 1)}>−</button>
                  <span className="h5-qty-val">{item.quantity}</span>
                  <button className="h5-qty-btn" onClick={() => handleQuantityChange(item.id, item.quantity + 1)}>+</button>
                </div>
              </div>
            </div>
            <span style={{ fontSize: 12, color: '#999', cursor: 'pointer', flexShrink: 0 }} onClick={() => handleRemove(item.id)}>删除</span>
          </div>
        ))}
      </div>

      {/* Bottom bar */}
      <div className="h5-bottom-bar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }} onClick={toggleSelectAll}>
          <div className={`h5-checkbox ${selected.size === items.length ? 'checked' : ''}`}>
            {selected.size === items.length && <svg width="12" height="12" viewBox="0 0 12 12"><path d="M10 3L4.5 8.5 2 6" stroke="#fff" strokeWidth="2" fill="none"/></svg>}
          </div>
          <span style={{ fontSize: 13, color: '#666' }}>全选</span>
        </div>
        <div style={{ flex: 1, textAlign: 'right' }}>
          <span style={{ fontSize: 12, color: '#666' }}>合计: </span>
          <span style={{ fontSize: 18, color: '#f50', fontWeight: 700 }}>¥{totalPrice}</span>
        </div>
        <button
          className="h5-gradient-btn"
          style={{ padding: '8px 16px', borderRadius: 20 }}
          disabled={selectedItems.length === 0}
          onClick={() => navigate('/h5/checkout')}
        >
          结算({selected.size})
        </button>
      </div>
    </div>
  );
}
