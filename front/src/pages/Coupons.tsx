import { useState, useEffect } from 'react';
import { Button, Tag, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { couponApi, type Coupon, type UserCoupon } from '../api/coupon';
import EmptyState from '../components/EmptyState';

const typeLabels: Record<string, string> = {
  discount: '满减',
  percentage: '折扣',
  free_shipping: '包邮',
  gift_buckets: '赠桶',
  new_user: '新人券',
  share: '分享券',
};

type MyCouponView = Coupon & {
  couponUserId: number;
  giftBuckets: number;
  shareEnabled: boolean;
  shareRewardPoints: number;
  shareCode: string;
  locked: boolean;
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
function toCouponView(item: UserCoupon): MyCouponView {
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
    couponUserId: item.id,
    giftBuckets: item.coupon_gift_buckets || 0,
    shareEnabled: !!item.coupon_share_enabled,
    shareRewardPoints: item.coupon_share_reward_points || 0,
    shareCode: item.share_code || '',
    locked: !!item.is_locked,
  };
}

export default function CouponsPage() {
  const navigate = useNavigate();
  const [available, setAvailable] = useState<Coupon[]>([]);
  const [myCoupons, setMyCoupons] = useState<MyCouponView[]>([]);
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

  const copyShareLink = async (shareCode: string) => {
    const link = `${window.location.origin}/h5/coupons/share/${shareCode}`;
    try {
      await navigator.clipboard.writeText(link);
      Toast.show({ icon: 'success', content: '分享链接已复制' });
    } catch {
      Toast.show({ content: link });
    }
  };

  const handleShare = async (coupon: MyCouponView) => {
    try {
      let code = coupon.shareCode;
      if (!code) {
        const res = await couponApi.createShare(coupon.couponUserId);
        code = res.code;
      }
      await copyShareLink(code);
      loadMy(myStatus);
    } catch (error: any) {
      Toast.show({ content: error?.message || '分享失败' });
    }
  };

  const handleGift = async (coupon: MyCouponView) => {
    try {
      await couponApi.redeemGift(coupon.couponUserId);
      Toast.show({ icon: 'success', content: '赠桶已到账' });
      loadMy(myStatus);
    } catch (error: any) {
      Toast.show({ content: error?.message || '兑换失败' });
    }
  };

  const renderCoupon = (coupon: Coupon, isMy: boolean, myCoupon?: MyCouponView) => (
    <div key={coupon.id} className="h5-coupon-card">
      <div className="h5-coupon-left">
        <div className="h5-coupon-value">
          {coupon.type === 'percentage'
            ? `${(coupon.value * 10).toFixed(1)}折`
            : coupon.type === 'free_shipping'
              ? '包邮'
              : coupon.type === 'gift_buckets'
                ? `${myCoupon?.giftBuckets || 0}桶`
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
          {isMy && myCoupon?.locked && (
            <Tag className="h5-coupon-status" color="default">未解锁</Tag>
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
        {isMy && myCoupon && coupon.status === 'unused' && !myCoupon.locked && (
          <div style={{ display: 'flex', gap: 6, marginTop: 6, flexWrap: 'wrap' }}>
            {myCoupon.shareEnabled && (
              <Button size="mini" fill="outline" color="primary" onClick={() => handleShare(myCoupon)}>
                {myCoupon.shareCode ? '复制分享链接' : '分享'}
                {myCoupon.shareRewardPoints > 0 ? ` +${myCoupon.shareRewardPoints}积分` : ''}
              </Button>
            )}
            {myCoupon.giftBuckets > 0 && (
              <Button size="mini" fill="outline" color="success" onClick={() => handleGift(myCoupon)}>
                兑换 {myCoupon.giftBuckets} 桶
              </Button>
            )}
          </div>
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
          myCoupons.map((c) => renderCoupon(c, true, c))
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
