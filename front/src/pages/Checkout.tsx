import React, { useState, useEffect } from 'react';
import { Button, TextArea, Loading, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { message } from 'antd';
import { orderApi, type OrderPreview } from '../api/order';
import { userApi, type UserAddress } from '../api/user';
import { cartApi, type CartItem } from '../api/cart';
import { couponApi, type Coupon } from '../api/coupon';
import { mediaUrl } from '../api/client';
import { refreshCartCount } from '../hooks/useCartCount';

export default function CheckoutPage() {
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [selectedAddress, setSelectedAddress] = useState<UserAddress | null>(null);
  const [cartItems, setCartItems] = useState<CartItem[]>([]);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [notes, setNotes] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('wechat');
  const [myCoupons, setMyCoupons] = useState<Coupon[]>([]);
  const [selectedCoupon, setSelectedCoupon] = useState<Coupon | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    Promise.all([
      userApi.getAddresses().catch(() => ({ results: [] })),
      cartApi.getList({ page: 1, page_size: 50 }).catch(() => ({ results: [] })),
      couponApi.getMyCoupons({ status: 'unused' }).catch(() => ({ results: [] })),
    ]).then(([addrs, cart, coupons]) => {
      const addrList = addrs.results || [];
      setAddresses(addrList);
      const defaultAddr = addrList.find((a: UserAddress) => a.is_default) || addrList[0] || null;
      setSelectedAddress(defaultAddr);
      const cartItems = cart.results || [];
      setCartItems(cartItems);

      // Preview order
      if (cartItems.length > 0) {
        orderApi.preview({
          items: cartItems.map((i: CartItem) => ({ product_id: i.product_id, sku_id: i.sku_id, quantity: i.quantity })),
        })
          .then((p) => setPreview(p))
          .catch(() => {});
      }

      setMyCoupons(coupons.results || []);
      setLoading(false);
    });
  }, []);

  const handleSubmit = async () => {
    if (!selectedAddress) {
      message.warning('请选择收货地址');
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
        receiver: {
          name: selectedAddress.name,
          phone: selectedAddress.phone,
          province: selectedAddress.province,
          city: selectedAddress.city,
          district: selectedAddress.district,
          detail: selectedAddress.detail,
        },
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
      {/* Address */}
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
      {myCoupons.length > 0 && (
        <div className="h5-checkout-section">
          <div className="h5-checkout-section-title">优惠券</div>
          <div
            className="h5-checkout-coupon"
            onClick={() => {
              if (selectedCoupon) {
                setSelectedCoupon(null);
              } else if (myCoupons.length > 0) {
                setSelectedCoupon(myCoupons[0]);
              }
            }}
          >
            {selectedCoupon ? (
              <span>{selectedCoupon.name} (-¥{selectedCoupon.value || selectedCoupon.discount || 0})</span>
            ) : (
              <span>{myCoupons.length} 张可用优惠券 ›</span>
            )}
            <span className="h5-checkout-arrow">›</span>
          </div>
        </div>
      )}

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
          <div className="h5-checkout-summary-row h5-checkout-summary-total">
            <span>应付总额</span>
            <span>¥{preview.final_amount.toFixed(2)}</span>
          </div>
        </div>
      )}

      {/* Bottom bar */}
      <div className="h5-checkout-bottom">
        <div className="h5-checkout-total">
          应付: <span>¥{preview?.final_amount.toFixed(2) || '0.00'}</span>
        </div>
        <Button color="primary" onClick={handleSubmit} loading={submitting} disabled={!selectedAddress}>
          提交订单
        </Button>
      </div>
    </div>
  );
}
