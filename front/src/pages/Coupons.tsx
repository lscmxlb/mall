import React, { useState, useEffect } from 'react';
import { Button, Tag, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { couponApi, type Coupon, type UserCoupon } from '../api/coupon';
import EmptyState from '../components/EmptyState';

const typeLabels: Record<string, string> = {
  discount: '满减',
  percentage: '折扣',
  free_shipping: '包邮',
};

const MY_TABS = [
  { key: 'unused', label: '未使用' },
  { key: 'used', label: '已使用' },
  { key: 'expired', label: '已过期' },
] as const;

type MyStatus = (typeof MY_TABS)[number]['key'];

const myStatusLabels: Record<string, string> = {
  used: '已使用',
  expired: '已过期',
};

const myEmptyText: Record<MyStatus, string> = {
  unused: '暂无可用优惠券',
  used: '暂无已使用的优惠券',
  expired: '暂无已过期的优惠券',
};

/** 我的券（CouponUser）转券模板（Coupon）形状，复用同一张卡片渲染 */
function toCouponView(item: UserCoupon): Coupon {
  return {
    id: item.id,
    name: item.coupon_name,
    type: item.coupon_type,
    value: Number(item.coupon_value),
    min_order_amount: Number(item.min_order_amount),
    max_discount: item.coupon_max_discount ? Number(item.coupon_max_discount) : undefined,
    start_at: item.coupon_start_at,
    end_at: item.coupon_end_at,
    status: item.status,
  };
}

export default function CouponsPage() {
  const navigate = useNavigate();
  const [available, setAvailable] = useState<Coupon[]>([]);
  const [myCoupons, setMyCoupons] = useState<Coupon[]>([]);
  const [myStatus, setMyStatus] = useState<MyStatus>('unused');
  const [loading, setLoading] = useState(true);
  const [claiming, setClaiming] = useState<Set<number>>(new Set());

  const loadMy = async (status: MyStatus) => {
    setMyStatus(status);
    try {
      const res = await couponApi.getMyCoupons({ status });
      setMyCoupons((res.results || []).map(toCouponView));
    } catch {
      setMyCoupons([]);
    }
  };

  useEffect(() => {
    Promise.all([
      couponApi.getList().catch(() => ({ count: 0, results: [] })),
      couponApi.getMyCoupons({ status: 'unused' }).catch(() => ({ count: 0, results: [] })),
    ]).then(([avail, my]) => {
      setAvailable(avail.results || []);
      setMyCoupons((my.results || []).map(toCouponView));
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
        couponApi.getList().catch(() => ({ count: 0, results: [] })),
        couponApi.getMyCoupons({ status: myStatus }).catch(() => ({ count: 0, results: [] })),
      ]);
      setAvailable(avail.results || []);
      setMyCoupons((my.results || []).map(toCouponView));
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
        <div className="h5-coupon-name">
          {coupon.name}
          {isMy && coupon.status && myStatusLabels[coupon.status] && (
            <Tag
              className="h5-coupon-status"
              color={coupon.status === 'used' ? 'primary' : 'default'}
            >
              {myStatusLabels[coupon.status]}
            </Tag>
          )}
        </div>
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
        <div className="h5-coupon-tabs">
          {MY_TABS.map((tab) => (
            <span
              key={tab.key}
              className={`h5-coupon-tab${myStatus === tab.key ? ' active' : ''}`}
              onClick={() => loadMy(tab.key)}
            >
              {tab.label}
            </span>
          ))}
        </div>
        {myCoupons.length === 0 ? (
          <EmptyState description={myEmptyText[myStatus]} />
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
