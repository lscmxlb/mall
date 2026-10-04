import React, { useState, useEffect } from 'react';
import { Button, Tag, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { couponApi, type Coupon } from '../api/coupon';
import EmptyState from '../components/EmptyState';

const typeLabels: Record<string, string> = {
  discount: '满减',
  percentage: '折扣',
  free_shipping: '包邮',
};

export default function CouponsPage() {
  const navigate = useNavigate();
  const [available, setAvailable] = useState<Coupon[]>([]);
  const [myCoupons, setMyCoupons] = useState<Coupon[]>([]);
  const [loading, setLoading] = useState(true);
  const [claiming, setClaiming] = useState<Set<number>>(new Set());

  useEffect(() => {
    Promise.all([
      couponApi.getList().catch(() => []),
      couponApi.getMyCoupons({ status: 'unused' }).catch(() => ({ results: [] })),
    ]).then(([avail, my]) => {
      setAvailable(Array.isArray(avail) ? avail : []);
      setMyCoupons(my.results || []);
      setLoading(false);
    });
  }, []);

  const handleClaim = async (id: number) => {
    setClaiming((prev) => new Set(prev).add(id));
    try {
      await couponApi.claim(id);
      Toast.show({ icon: 'success', content: '领取成功' });
      // Refresh lists
      const [avail, my] = await Promise.all([
        couponApi.getList().catch(() => []),
        couponApi.getMyCoupons({ status: 'unused' }).catch(() => ({ results: [] })),
      ]);
      setAvailable(Array.isArray(avail) ? avail : []);
      setMyCoupons(my.results || []);
    } catch (err: any) {
      alert(err.message || '领取失败');
    } finally {
      setClaiming((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  const renderCoupon = (coupon: Coupon, isMy: boolean) => (
    <div key={coupon.id} className="h5-coupon-card">
      <div className="h5-coupon-left">
        <div className="h5-coupon-value">
          {coupon.type === 'percentage'
            ? `${(coupon.value * 10).toFixed(1)}折`
            : coupon.type === 'free_shipping'
              ? '包邮'
              : `¥${coupon.value}`}
        </div>
        <div className="h5-coupon-condition">
          {coupon.min_order_amount ? `满${coupon.min_order_amount}可用` : '无门槛'}
        </div>
      </div>
      <div className="h5-coupon-right">
        <div className="h5-coupon-name">{coupon.name}</div>
        <div className="h5-coupon-type">{typeLabels[coupon.type] || coupon.type}</div>
        {coupon.end_at && <div className="h5-coupon-expire">有效期至: {new Date(coupon.end_at).toLocaleDateString('zh-CN')}</div>}
        {!isMy && (
          <Button
            size="mini"
            color="primary"
            loading={claiming.has(coupon.id)}
            onClick={() => handleClaim(coupon.id)}
          >
            领取
          </Button>
        )}
      </div>
    </div>
  );

  if (loading) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  return (
    <div className="h5-page h5-coupons">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>优惠券</span>
        <div style={{ width: 20 }} />
      </div>

      {/* My coupons */}
      <div className="h5-coupon-section">
        <h4>我的优惠券 ({myCoupons.length})</h4>
        {myCoupons.length === 0 ? (
          <EmptyState description="暂无已领取的优惠券" />
        ) : (
          myCoupons.map((c) => renderCoupon(c, true))
        )}
      </div>

      {/* Available coupons */}
      <div className="h5-coupon-section">
        <h4>可领取 ({available.length})</h4>
        {available.length === 0 ? (
          <EmptyState description="暂无可领取的优惠券" />
        ) : (
          available.map((c) => renderCoupon(c, false))
        )}
      </div>
    </div>
  );
}
