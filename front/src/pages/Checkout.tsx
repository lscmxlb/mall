import { useState, useEffect, useRef } from 'react';
import { ActionSheet, Button, TextArea, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { message } from 'antd';
import { orderApi, type CouponCandidate, type OrderPreview, type WaterQuote } from '../api/order';
import { userApi, type UserAddress } from '../api/user';
import { cartApi, type CartItem } from '../api/cart';
import { storeApi, type PickupStore } from '../api/store';
import { mediaUrl } from '../api/client';
import { refreshCartCount } from '../hooks/useCartCount';

export default function CheckoutPage() {
  const navigate = useNavigate();
  const [, setAddresses] = useState<UserAddress[]>([]);
  const [selectedAddress, setSelectedAddress] = useState<UserAddress | null>(null);
  const [cartItems, setCartItems] = useState<CartItem[]>([]);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [notes, setNotes] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('wechat');
  const [couponCandidates, setCouponCandidates] = useState<CouponCandidate[]>([]);
  const [selectedCoupon, setSelectedCoupon] = useState<CouponCandidate | null>(null);
  const [couponVisible, setCouponVisible] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [deliveryType, setDeliveryType] = useState(2);
  const [pickupStores, setPickupStores] = useState<PickupStore[]>([]);
  const [pickupStoreId, setPickupStoreId] = useState<number | null>(null);
  const [depositCount, setDepositCount] = useState(0);
  const [water, setWater] = useState<WaterQuote | null>(null);
  const autoCouponApplied = useRef(false);

  const buildItems = (items: CartItem[]) =>
    items.map((i: CartItem) => ({
      product_id: i.product_id,
      sku_id: i.sku_id,
      quantity: i.quantity,
    }));

  const runPreview = async (
    items: CartItem[],
    opts: { couponId?: number | null; nextDeliveryType?: number; nextDepositCount?: number } = {},
  ) => {
    const p = await orderApi.preview({
      items: buildItems(items),
      delivery_type: opts.nextDeliveryType ?? deliveryType,
      ...(opts.nextDepositCount !== undefined ? { deposit_count: opts.nextDepositCount } : {}),
      ...(opts.couponId ? { coupon_user_id: opts.couponId } : {}),
    });
    setPreview(p);
    setWater(p.water ?? null);
    setDepositCount(p.water?.deposit_count ?? 0);
    return p;
  };

  const loadPickupStores = async (city?: string) => {
    try {
      const res = await storeApi.pickupList(city ? { city } : undefined);
      const list = res.results || [];
      setPickupStores(list);
      setPickupStoreId((current) => current ?? list[0]?.id ?? null);
    } catch {
      setPickupStores([]);
    }
  };

  useEffect(() => {
    Promise.all([
      userApi.getAddresses().catch(() => ({ results: [] })),
      cartApi.getList({ page: 1, page_size: 50 }).catch(() => ({ results: [] })),
    ]).then(async ([addrs, cart]) => {
      const addrList = addrs.results || [];
      setAddresses(addrList);
      const defaultAddr = addrList.find((a: UserAddress) => a.is_default) || addrList[0] || null;
      setSelectedAddress(defaultAddr);
      const items = cart.results || [];
      setCartItems(items);

      // 预览：自动匹配最优券并二次试算（与 uniapp 同规则，金额联动）
      if (items.length > 0) {
        try {
          const p = await runPreview(items, { nextDeliveryType: 2 });
          const candidates = p.coupon_candidates || [];
          setCouponCandidates(candidates);
          if (!autoCouponApplied.current && p.auto_coupon_id) {
            autoCouponApplied.current = true;
            const best = candidates.find((c) => c.id === p.auto_coupon_id) || null;
            const priced = await runPreview(items, {
              couponId: p.auto_coupon_id,
              nextDeliveryType: 2,
              nextDepositCount: p.water?.deposit_count,
            });
            setCouponCandidates(priced.coupon_candidates || []);
            setSelectedCoupon(
              (priced.coupon_candidates || []).find((c) => c.id === p.auto_coupon_id) || best,
            );
          }
          if (p.water?.allow_pickup) {
            void loadPickupStores(defaultAddr?.city);
          }
        } catch (err: any) {
          const text = err?.data?.errors?.[0] || err?.message;
          if (text) message.error(text);
        }
      }

      setLoading(false);
    });
  }, []);

  const selectCoupon = async (couponId: number | null) => {
    const target = couponId
      ? couponCandidates.find((c) => c.id === couponId) || null
      : null;
    setSelectedCoupon(target);
    try {
      const p = await runPreview(cartItems, {
        couponId,
        nextDepositCount: deliveryType === 2 ? depositCount : 0,
      });
      setCouponCandidates(p.coupon_candidates || []);
    } catch (err: any) {
      message.error(err?.data?.errors?.[0] || err?.message || '优惠券试算失败');
    }
  };

  const changeDeliveryType = async (next: number) => {
    if (next === deliveryType) return;
    setDeliveryType(next);
    try {
      await runPreview(cartItems, {
        nextDeliveryType: next,
        nextDepositCount: next === 1 ? 0 : undefined,
      });
      if (next === 1 && pickupStores.length === 0) {
        await loadPickupStores(selectedAddress?.city);
      }
    } catch (err: any) {
      message.error(err?.data?.errors?.[0] || err?.message || '配送方式试算失败');
    }
  };

  const changeDepositCount = async (next: number) => {
    if (!water) return;
    const bounded = Math.max(0, Math.min(next, water.needed_deposit_buckets));
    setDepositCount(bounded);
    try {
      await runPreview(cartItems, {
        nextDepositCount: bounded,
        nextDeliveryType: deliveryType,
      });
    } catch (err: any) {
      message.error(err?.data?.errors?.[0] || err?.message || '押金试算失败');
    }
  };

  const handleSubmit = async () => {
    const isWater = !!water?.is_water;
    const isPickup = isWater && deliveryType === 1;
    if (!isPickup && !selectedAddress) {
      message.warning('请选择收货地址');
      return;
    }
    if (isPickup && !pickupStoreId) {
      message.warning('请选择自提网点');
      return;
    }
    if (!preview) {
      message.warning('无法计算订单金额');
      return;
    }
    setSubmitting(true);
    try {
      await orderApi.create({
        order_type: 'product',
        payment_method: paymentMethod,
        notes: notes || undefined,
        coupon_user_id: selectedCoupon?.id,
        delivery_type: deliveryType,
        deposit_count: isWater ? depositCount : 0,
        pickup_store_id: isPickup ? pickupStoreId : null,
        ...(isPickup || !selectedAddress ? {} : {
          receiver: {
            name: selectedAddress.name,
            phone: selectedAddress.phone,
            province: selectedAddress.province,
            city: selectedAddress.city,
            district: selectedAddress.district,
            detail: selectedAddress.detail,
          },
        }),
        items: cartItems.map((i: CartItem) => ({
          product_id: i.product_id,
          sku_id: i.sku_id,
          quantity: i.quantity,
        })),
      });

      // Clear cart items that were ordered
      const itemIds = cartItems.map((i: CartItem) => i.id);
      if (itemIds.length > 0) {
        await cartApi.removeBatch(itemIds);
        await refreshCartCount();
      }

      Toast.show({ icon: 'success', content: '订单创建成功' });
      navigate('/h5/orders');
    } catch (err: any) {
      message.error(err.message || '下单失败');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  return (
    <div className="h5-page h5-checkout">
      {water?.is_water && (
        <div className="h5-checkout-section">
          <div className="h5-checkout-section-title">履约方式</div>
          <div style={{ display: 'flex', gap: 10 }}>
            <div
              onClick={() => void changeDeliveryType(2)}
              style={{
                flex: 1, padding: 10, textAlign: 'center', borderRadius: 6, cursor: 'pointer',
                border: deliveryType === 2 ? '1px solid #ff5000' : '1px solid #ddd',
                background: deliveryType === 2 ? '#fff2ee' : '#fff',
              }}
            >
              配送上门
            </div>
            <div
              onClick={() => water.allow_pickup && void changeDeliveryType(1)}
              style={{
                flex: 1, padding: 10, textAlign: 'center', borderRadius: 6,
                cursor: water.allow_pickup ? 'pointer' : 'not-allowed',
                color: water.allow_pickup ? undefined : '#bbb',
                border: deliveryType === 1 ? '1px solid #ff5000' : '1px solid #ddd',
                background: deliveryType === 1 ? '#fff2ee' : '#fff',
              }}
            >
              网点自提
            </div>
          </div>
        </div>
      )}

      {/* Address / Pickup store */}
      {(!water?.is_water || deliveryType === 2) ? (
        <div className="h5-checkout-section">
          <div className="h5-checkout-section-title">收货地址</div>
          {selectedAddress ? (
            <div className="h5-checkout-address" onClick={() => navigate('/h5/addresses')}>
              <div className="h5-checkout-address-name">
                {selectedAddress.name} <span>{selectedAddress.phone}</span>
              </div>
              <div className="h5-checkout-address-detail">
                {selectedAddress.province} {selectedAddress.city} {selectedAddress.district} {selectedAddress.detail}
              </div>
            </div>
          ) : (
            <div className="h5-checkout-address-add" onClick={() => navigate('/h5/addresses')}>
              + 新增收货地址
            </div>
          )}
        </div>
      ) : (
        <div className="h5-checkout-section">
          <div className="h5-checkout-section-title">自提网点</div>
          {pickupStores.length > 0 ? pickupStores.map((store) => (
            <div
              key={store.id}
              onClick={() => setPickupStoreId(store.id)}
              style={{
                padding: '10px 0', borderBottom: '1px solid #f2f2f2', cursor: 'pointer',
                color: pickupStoreId === store.id ? '#ff5000' : undefined,
              }}
            >
              <div style={{ fontWeight: 500 }}>{store.name}</div>
              <div style={{ fontSize: 12, color: '#888' }}>{store.full_address}</div>
            </div>
          )) : (
            <div style={{ color: '#999', fontSize: 13 }}>暂无可用自提网点</div>
          )}
        </div>
      )}

      {/* Items */}
      <div className="h5-checkout-section">
        <div className="h5-checkout-section-title">商品清单</div>
        {cartItems.map((item) => (
          <div key={item.id} className="h5-checkout-item">
            <img src={item.product_image ? mediaUrl(item.product_image) : ''} alt="" className="h5-checkout-item-img" />
            <div className="h5-checkout-item-info">
              <div className="h5-checkout-item-name">{item.product_name}</div>
              <div className="h5-checkout-item-meta">
                <span>×{item.quantity}</span>
                <span>¥{Number(item.subtotal).toFixed(2)}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {water?.is_water && deliveryType === 2 && water.needed_deposit_buckets > 0 && (
        <div className="h5-checkout-section">
          <div className="h5-checkout-section-title">循环桶押金</div>
          <div style={{ fontSize: 13, color: '#666', marginBottom: 8 }}>
            本单共 {water.total_buckets} 桶，已有押金 {water.paid_deposit_buckets} 桶，需补 {water.needed_deposit_buckets} 桶
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div>
              <div style={{ fontSize: 13 }}>缴纳数量</div>
              <div style={{ fontSize: 12, color: '#999' }}>
                ¥{Number(water.deposit_price).toFixed(2)}/桶，可少缴或暂不缴
              </div>
            </div>
            <div className="h5-qty-stepper">
              <button
                className="h5-qty-btn"
                disabled={depositCount <= 0}
                onClick={() => void changeDepositCount(depositCount - 1)}
              >−</button>
              <span className="h5-qty-val">{depositCount}</span>
              <button
                className="h5-qty-btn"
                disabled={depositCount >= water.needed_deposit_buckets}
                onClick={() => void changeDepositCount(depositCount + 1)}
              >+</button>
            </div>
          </div>
        </div>
      )}

      {/* Buyer notes */}
      <div className="h5-checkout-section">
        <div className="h5-checkout-section-title">买家留言</div>
        <TextArea
          value={notes}
          onChange={setNotes}
          placeholder="选填：给卖家留言"
          maxLength={200}
          showCount
          autoSize={{ minRows: 2, maxRows: 4 }}
        />
      </div>

      {/* Coupon */}
      <div className="h5-checkout-section">
        <div className="h5-checkout-section-title">优惠券</div>
        <div className="h5-checkout-coupon" onClick={() => couponCandidates.length && setCouponVisible(true)}>
          {selectedCoupon ? (
            <span>
              {selectedCoupon.name} (-¥{selectedCoupon.discount.toFixed(2)})
            </span>
          ) : couponCandidates.length > 0 ? (
            <span>{couponCandidates.length} 张可用优惠券 ›</span>
          ) : (
            <span style={{ color: '#999' }}>暂无可用优惠券</span>
          )}
          <span className="h5-checkout-arrow">›</span>
        </div>
      </div>

      <ActionSheet
        visible={couponVisible}
        actions={[
          { text: '不使用优惠券', key: 'none' },
          ...couponCandidates.map((c) => ({
            text: `${c.name}（-¥${c.discount.toFixed(2)}）`,
            key: String(c.id),
          })),
        ]}
        cancelText="取消"
        onClose={() => setCouponVisible(false)}
        onAction={(action) => {
          setCouponVisible(false);
          const id = action.key === 'none' ? null : Number(action.key);
          void selectCoupon(id);
        }}
      />

      {/* Payment method */}
      <div className="h5-checkout-section">
        <div className="h5-checkout-section-title">支付方式</div>
        <div className="h5-checkout-payment">
          {[
            { key: 'wechat', label: '微信支付' },
            { key: 'alipay', label: '支付宝' },
            { key: 'cod', label: '货到付款' },
          ].map((pm) => (
            <div
              key={pm.key}
              className={`h5-checkout-payment-item ${paymentMethod === pm.key ? 'selected' : ''}`}
              onClick={() => setPaymentMethod(pm.key)}
            >
              {pm.label}
            </div>
          ))}
        </div>
      </div>

      {/* Summary */}
      {preview && (
        <div className="h5-checkout-summary">
          <div className="h5-checkout-summary-row">
            <span>商品总额</span>
            <span>¥{preview.total_amount.toFixed(2)}</span>
          </div>
          {preview.discount_amount > 0 && (
            <div className="h5-checkout-summary-row">
              <span>优惠金额</span>
              <span style={{ color: '#f50' }}>-¥{preview.discount_amount.toFixed(2)}</span>
            </div>
          )}
          {Number(preview.delivery_fee) > 0 && (
            <div className="h5-checkout-summary-row">
              <span>配送费</span>
              <span>¥{Number(preview.delivery_fee).toFixed(2)}</span>
            </div>
          )}
          {Number(preview.deposit_amount) > 0 && (
            <div className="h5-checkout-summary-row">
              <span>桶押金</span>
              <span>¥{Number(preview.deposit_amount).toFixed(2)}</span>
            </div>
          )}
          <div className="h5-checkout-summary-row h5-checkout-summary-total">
            <span>应付总额</span>
            <span>¥{Number(preview.pay_amount ?? preview.final_amount).toFixed(2)}</span>
          </div>
        </div>
      )}

      {/* Bottom bar */}
      <div className="h5-checkout-bottom">
        <div className="h5-checkout-total">
          应付: <span>¥{Number(preview?.pay_amount ?? preview?.final_amount ?? 0).toFixed(2)}</span>
        </div>
        <Button
          color="primary"
          onClick={handleSubmit}
          loading={submitting}
          disabled={(!water?.is_water || deliveryType === 2) ? !selectedAddress : !pickupStoreId}
        >
          提交订单
        </Button>
      </div>
    </div>
  );
}
