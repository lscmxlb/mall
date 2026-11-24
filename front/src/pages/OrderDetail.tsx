import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Loading, Button, Steps, Toast } from 'antd-mobile';
import { orderApi, getStatusLabel, type Order, type OrderItem } from '../api/order';
import { mediaUrl } from '../api/client';

// WeixinJSBridge 类型声明（微信浏览器内置对象）
declare const WeixinJSBridge: {
  invoke(action: string, params: Record<string, any>, callback: (res: any) => void): void;
};

// 检测是否在微信浏览器内
function isWechatBrowser(): boolean {
  return /MicroMessenger/i.test(navigator.userAgent);
}

// 调用微信支付
function invokeWechatPay(params: Record<string, string>): Promise<void> {
  return new Promise((resolve, reject) => {
    const bridge = (window as any).WeixinJSBridge;
    if (!bridge) {
      document.addEventListener('WeixinJSBridgeReady', () => {
        (window as any).WeixinJSBridge.invoke(
          'getBrandWCPayRequest',
          params,
          (res: any) => {
            if (res.err_msg === 'get_brand_wcpay_request:ok') {
              resolve();
            } else {
              reject(new Error('支付取消或失败'));
            }
          }
        );
      }, { once: true });
    } else {
      bridge.invoke(
        'getBrandWCPayRequest',
        params,
        (res: any) => {
          if (res.err_msg === 'get_brand_wcpay_request:ok') {
            resolve();
          } else {
            reject(new Error('支付取消或失败'));
          }
        }
      );
    }
  });
}

const statusTimeline: Record<string, string[]> = {
  pending: ['提交订单', '待付款'],
  confirmed: ['提交订单', '已确认'],
  shipped: ['提交订单', '已确认', '已发货'],
  delivered: ['提交订单', '已确认', '已发货', '已送达'],
  cancelled: ['提交订单', '已取消'],
  refunded: ['提交订单', '已退款'],
};

export default function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [order, setOrder] = useState<Order | null>(null);
  const [items, setItems] = useState<OrderItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    const oid = parseInt(id);
    orderApi.getDetail(oid).catch(() => null).then((o) => {
      setOrder(o);
      setItems(o?.items || []);
      setLoading(false);
    });
  }, [id]);

  const handleCancel = async () => {
    if (!order) return;
    try {
      await orderApi.cancel(order.id);
      const o = await orderApi.getDetail(order.id);
      setOrder(o);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleConfirm = async () => {
    if (!order) return;
    try {
      await orderApi.confirm(order.id);
      const o = await orderApi.getDetail(order.id);
      setOrder(o);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handlePay = async () => {
    if (!order) return;
    try {
      const result = await orderApi.pay(order.id, 'wechat');

      // 微信支付：有 pay_params 说明需要调起支付
      if (result.pay_params) {
        if (isWechatBrowser()) {
          // 微信内：通过 WeixinJSBridge 调起支付
          await invokeWechatPay(result.pay_params);
        } else if (result.mweb_url) {
          // 外部浏览器：跳转微信 H5 支付
          window.location.href = result.mweb_url;
          return;
        }

        // 开发模式或支付返回后，确认支付完成
        await confirmPaymentSuccess();
      } else {
        // 非微信支付或无 pay_params，走原有逻辑
        Toast.show({ icon: 'success', content: result.message || '支付成功' });
        const o = await orderApi.getDetail(order.id);
        setOrder(o);
      }
    } catch (err: any) {
      if (err.message === '支付取消或失败') {
        Toast.show({ icon: 'fail', content: '支付已取消' });
      } else {
        alert(err.message || '支付失败');
      }
    }
  };

  const confirmPaymentSuccess = async () => {
    if (!order) return;
    try {
      const result = await orderApi.confirmPay(order.id);
      Toast.show({ icon: 'success', content: result.message || '支付成功' });
      const o = await orderApi.getDetail(order.id);
      setOrder(o);
    } catch (err: any) {
      alert(err.message || '确认支付失败');
    }
  };

  if (loading) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  if (!order) {
    return (
      <div className="h5-page">
        <div style={{ padding: 16, textAlign: 'center' }}>订单不存在</div>
      </div>
    );
  }

  const timeline = statusTimeline[order.status] || ['提交订单'];

  return (
    <div className="h5-page h5-order-detail">
      {/* Header */}
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>订单详情</span>
        <div style={{ width: 20 }} />
      </div>

      {/* Status */}
      <div className="h5-order-detail-status">
        <div className={`h5-order-status-badge h5-order-status-${order.status}`}>
          {getStatusLabel(order.status)}
        </div>
        <Steps
          direction="vertical"
          current={timeline.length - 1}
          style={{ marginTop: 16 }}
        >
          {timeline.map((s, i) => (
            <Steps.Step key={i} title={s} />
          ))}
        </Steps>
      </div>

      {/* Items */}
      <div className="h5-order-detail-section">
        <div className="h5-order-detail-section-title">商品信息</div>
        {items.map((item) => (
          <div key={item.id} className="h5-order-detail-item">
            {item.product_image && (
              <img src={mediaUrl(item.product_image)} alt="" className="h5-order-detail-item-img" />
            )}
            <div className="h5-order-detail-item-info">
              <div>{item.product_name}</div>
              {item.specs_snapshot && item.specs_snapshot.length > 0 && (
                <div style={{ fontSize: 12, color: '#999' }}>
                  {item.specs_snapshot.map((s) => s.value).join(' / ')}
                </div>
              )}
              <div className="h5-order-detail-item-meta">
                <span>×{item.quantity}</span>
                <span>¥{Number(item.total_price || item.unit_price).toFixed(2)}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Order info */}
      <div className="h5-order-detail-section">
        <div className="h5-order-detail-section-title">订单信息</div>
        <div className="h5-order-detail-info-row">
          <span>订单编号</span>
          <span>{order.order_number}</span>
        </div>
        <div className="h5-order-detail-info-row">
          <span>创建时间</span>
          <span>{new Date(order.created_at).toLocaleString('zh-CN')}</span>
        </div>
        {order.receiver ? (
          <div className="h5-order-detail-info-row">
            <span>收货信息</span>
            <span>
              {order.receiver.name} {order.receiver.phone}
              <br />
              {order.receiver.full_address}
            </span>
          </div>
        ) : order.shipping_address ? (
          <div className="h5-order-detail-info-row">
            <span>收货地址</span>
            <span>{order.shipping_address}</span>
          </div>
        ) : null}
        <div className="h5-order-detail-info-row">
          <span>商品总额</span>
          <span>¥{Number(order.total_amount).toFixed(2)}</span>
        </div>
        {Number(order.discount_amount) > 0 && (
          <div className="h5-order-detail-info-row">
            <span>优惠金额</span>
            <span style={{ color: '#f50' }}>-¥{Number(order.discount_amount).toFixed(2)}</span>
          </div>
        )}
        {Number(order.delivery_fee) > 0 && (
          <div className="h5-order-detail-info-row">
            <span>配送费</span>
            <span>¥{Number(order.delivery_fee).toFixed(2)}</span>
          </div>
        )}
        {Number(order.deposit_amount) > 0 && (
          <div className="h5-order-detail-info-row">
            <span>桶押金</span>
            <span>¥{Number(order.deposit_amount).toFixed(2)}</span>
          </div>
        )}
        <div className="h5-order-detail-info-row h5-order-detail-info-total">
          <span>实付金额</span>
          <span>¥{Number(order.final_amount).toFixed(2)}</span>
        </div>
        {order.notes && (
          <div className="h5-order-detail-info-row">
            <span>买家留言</span>
            <span>{order.notes}</span>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="h5-order-detail-actions">
        {order.status === 'pending' && (
          <>
            <Button color="primary" onClick={handlePay}>去支付</Button>
            <Button color="default" fill="outline" onClick={handleCancel}>取消订单</Button>
          </>
        )}
        {order.status === 'shipped' && (
          <Button color="primary" onClick={handleConfirm}>确认收货</Button>
        )}
      </div>
    </div>
  );
}
