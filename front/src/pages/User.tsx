import { useState, useEffect } from 'react';
import { Button, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { orderApi } from '../api/order';
import { userApi } from '../api/user';
import { couponApi } from '../api/coupon';
import { distributionApi } from '../api/distribution';


const orderMenu = [
  { icon: '💳', label: '待付款', status: 'pending', badge: true },
  { icon: '📦', label: '待发货', status: 'confirmed' },
  { icon: '🚚', label: '待收货', status: 'shipped' },
  { icon: '⭐', label: '待评价', status: 'delivered' },
  { icon: '🔄', label: '售后', status: 'refunded' },
];

const serviceMenu = [
  { icon: '水', label: '我的水账户', link: '/h5/water' },
  { icon: '💧', label: '水业务工作台', link: '/h5/water/workbench' },
  { icon: '🎁', label: '积分换水', link: '/h5/points' },
  { icon: '♡', label: '我的收藏', link: '/h5/favorites' },
  { icon: '🎫', label: '优惠券', link: '/h5/coupons' },
  { icon: '📍', label: '收货地址', link: '/h5/addresses' },
  { icon: '🕐', label: '浏览历史', link: '/h5/history' },
  { icon: '📩', label: '消息中心', link: '/h5/messages' },
  { icon: '🔄', label: '我的售后', link: '/h5/aftersale' },
  { icon: '⚙️', label: '设置', link: '/h5/settings' },
  { icon: '💁', label: '帮助中心', link: '/h5/settings' },
];

export default function UserPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [pendingCount, setPendingCount] = useState(0);
  const [balance, setBalance] = useState('0.00');
  const [integral, setIntegral] = useState(0);
  const [couponCount, setCouponCount] = useState(0);

  useEffect(() => {
    if (user) {
      orderApi.getList({ status: 'pending', page: 1, page_size: 1 })
        .then((res) => setPendingCount(res.count || 0))
        .catch(() => {});
      distributionApi.getBrokerageSummary()
        .then((res) => setBalance(res.available || '0.00'))
        .catch(() => {});
      userApi.getIntegralBalance()
        .then((res) => setIntegral(res.balance || 0))
        .catch(() => {});
      couponApi.getMyCoupons({ status: 'unused', page_size: 1 })
        .then((res) => setCouponCount(res.count || 0))
        .catch(() => {});
    }
  }, [user]);

  if (!user) {
    return (
      <div className="h5-page h5-user">
        <div className="h5-login-bg">
          <div className="h5-login-card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: 48, marginBottom: 16 }}>👤</div>
            <h3 style={{ margin: '0 0 8px', fontSize: 18 }}>未登录</h3>
            <p style={{ color: '#999', marginBottom: 24 }}>登录后享受更多权益</p>
            <Button color="primary" block size="large" onClick={() => navigate('/h5/login')}>
              登录/注册
            </Button>
          </div>
        </div>
      </div>
    );
  }

  const avatarName = user.nickname || user.username || '用户';

  return (
    <div className="h5-page h5-user">
      {/* Gradient header with curved bottom */}
      <div className="h5-gradient-header" style={{ paddingBottom: 48 }} onClick={() => navigate('/h5/user/profile')}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, position: 'relative', zIndex: 1 }}>
          <div style={{
            width: 56, height: 56, borderRadius: '50%',
            background: 'rgba(255,255,255,0.2)', display: 'flex',
            alignItems: 'center', justifyContent: 'center',
            fontSize: 24, color: '#fff', fontWeight: 600,
            border: '2px solid rgba(255,255,255,0.4)',
          }}>
            {avatarName.charAt(0)}
          </div>
          <div>
            <div style={{ fontSize: 17, fontWeight: 600 }}>{avatarName}</div>
            {user.phone && <div style={{ fontSize: 12, opacity: 0.8, marginTop: 2 }}>{user.phone}</div>}
          </div>
        </div>
      </div>

      {/* Stats card */}
      <div className="h5-stats-card">
        <div className="h5-stats-item" onClick={() => navigate('/h5/water/workbench')}>
          <span className="h5-stats-value">{balance}</span>
          <span>佣金余额</span>
        </div>
        <div className="h5-stats-item" onClick={() => navigate('/h5/points')}>
          <span className="h5-stats-value">{integral}</span>
          <span>积分</span>
        </div>
        <div className="h5-stats-item" onClick={() => navigate('/h5/coupons')}>
          <span className="h5-stats-value">{couponCount}</span>
          <span>优惠券</span>
        </div>
      </div>

      {/* Order status grid */}
      <div className="h5-card">
        <div className="h5-section-header" style={{ padding: '0 0 12px' }} onClick={() => navigate('/h5/orders')}>
          <span>我的订单</span>
          <span className="h5-section-header-more">全部订单 ›</span>
        </div>
        <div className="h5-order-status-grid">
          {orderMenu.map((m) => (
            <div key={m.label} className="h5-order-status-item" onClick={() => navigate(m.status ? `/h5/orders?status=${m.status}` : '/h5/orders')}>
              <span>{m.icon}</span>
              <span>{m.label}</span>
              {m.badge && pendingCount > 0 && (
                <span style={{
                  position: 'absolute', top: -4, right: -4,
                  minWidth: 16, height: 16, padding: '0 4px',
                  background: '#f50', color: '#fff',
                  borderRadius: 8, fontSize: 10,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}>{pendingCount}</span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Service grid */}
      <div className="h5-card">
        <div className="h5-section-header" style={{ padding: '0 0 12px' }}>
          <span>常用功能</span>
        </div>
        <div className="h5-service-grid">
          {serviceMenu.map((s) => (
            <div key={s.label} className="h5-service-item" onClick={() => navigate(s.link)}>
              <span>{s.icon}</span>
              <span>{s.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Logout */}
      <div style={{ padding: '16px 12px' }}>
        <Button
          block
          fill="outline"
          color="danger"
          size="large"
          onClick={async () => {
            await logout();
            Toast.show({ content: '已退出登录' });
            navigate('/h5');
          }}
        >
          退出登录
        </Button>
      </div>
    </div>
  );
}
