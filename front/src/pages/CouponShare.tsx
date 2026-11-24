import { useState } from 'react';
import { Button, Toast } from 'antd-mobile';
import { useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { couponApi } from '../api/coupon';

export default function CouponSharePage() {
  const navigate = useNavigate();
  const { code = '' } = useParams();
  const { user } = useAuth();
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const handleClaim = async () => {
    if (!code) return;
    setLoading(true);
    try {
      await couponApi.claimShare(code);
      setDone(true);
      Toast.show({ icon: 'success', content: '领取成功' });
    } catch (error: any) {
      Toast.show({ content: error?.message || '领取失败' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h5-page">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
        <span>领取分享券</span>
        <div style={{ width: 20 }} />
      </div>
      <div className="h5-login-bg">
        <div className="h5-login-card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>🎫</div>
          <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>
            {done ? '领取成功' : '好友送你一张优惠券'}
          </div>
          <p style={{ color: '#999', marginBottom: 20 }}>
            {done ? '可在「优惠券-未使用」中查看' : `分享码：${code}`}
          </p>
          {!user ? (
            <Button color="primary" block onClick={() => navigate('/h5/login')}>登录后领取</Button>
          ) : done ? (
            <Button color="primary" block onClick={() => navigate('/h5/coupons')}>查看我的优惠券</Button>
          ) : (
            <Button color="primary" block loading={loading} onClick={handleClaim}>立即领取</Button>
          )}
        </div>
      </div>
    </div>
  );
}