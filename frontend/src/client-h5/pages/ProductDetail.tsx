import React, { useState, useEffect } from 'react';
import { Swiper, Loading, Toast } from 'antd-mobile';
import { message } from 'antd';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi, mediaUrl, type Product, type ProductImage } from '../api/product';
import { cartApi } from '../api/cart';
import { orderApi } from '../api/order';
import { useAuth } from '../hooks/useAuth';
import { refreshCartCount } from '../hooks/useCartCount';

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

export default function ProductDetailPage() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const { authenticated: isAuthenticated, user } = useAuth();

  const [product, setProduct] = useState<Product | null>(null);
  const [images, setImages] = useState<ProductImage[]>([]);
  const [quantity, setQuantity] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    const pid = Number(id);
    Promise.all([
      productApi.getDetail(pid).catch(() => null),
      productApi.getImages(pid).catch(() => []),
    ]).then(([prod, imgs]) => {
      if (!prod) {
        message.error('商品不存在');
        navigate('/h5/products');
        return;
      }
      setProduct(prod);
      setImages(Array.isArray(imgs) ? imgs : (imgs as any).results || []);
      setLoading(false);
    });
  }, [id]);

  const handleAddToCart = async () => {
    if (!isAuthenticated) {
      navigate('/h5/login');
      return;
    }
    if (!product) return;
    try {
      await cartApi.add(product.id, null, quantity);
      await refreshCartCount();
      Toast.show({ icon: 'success', content: '已加入购物车' });
    } catch (err: any) {
      if (err?.message?.includes('401') || err?.message?.includes('auth_required')) {
        navigate('/h5/login');
      } else {
        message.error('加入购物车失败');
      }
    }
  };

  const handleBuyNow = async () => {
    if (!isAuthenticated) {
      navigate('/h5/login');
      return;
    }
    if (!product) return;
    try {
      await cartApi.add(product.id, null, quantity);
      await refreshCartCount();
      navigate('/h5/checkout');
    } catch (err: any) {
      if (err?.message?.includes('401') || err?.message?.includes('auth_required')) {
        navigate('/h5/login');
      } else {
        message.error('操作失败');
      }
    }
  };

  const handlePay = async () => {
    if (!product) return;
    try {
      const result = await orderApi.pay(product.id, 'wechat');

      if (result.pay_params) {
        if (isWechatBrowser()) {
          await invokeWechatPay(result.pay_params);
        } else if (result.mweb_url) {
          window.location.href = result.mweb_url;
          return;
        }
        await confirmPaymentSuccess();
      } else {
        Toast.show({ icon: 'success', content: result.message || '支付成功' });
        const o = await orderApi.getDetail(product.id);
        setProduct(o);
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
    if (!product) return;
    try {
      const result = await orderApi.confirmPay(product.id);
      Toast.show({ icon: 'success', content: result.message || '支付成功' });
      const o = await orderApi.getDetail(product.id);
      setProduct(o);
    } catch (err: any) {
      alert(err.message || '确认支付失败');
    }
  };

  if (loading || !product) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  return (
    <div className="h5-page h5-product-detail">
      {/* Image Swiper */}
      {images.length > 1 ? (
        <div className="h5-product-images">
          <Swiper loop autoplay>
            {images.map((img) => {
              const imgUrl = img.image?.url ? mediaUrl(img.image.url) : '';
              return (
                <Swiper.Item key={img.id}>
                  {imgUrl && <img src={imgUrl} alt={product.title} className="h5-product-image" />}
                </Swiper.Item>
              );
            })}
          </Swiper>
        </div>
      ) : product.featured_image ? (
        <div className="h5-product-images">
          <img src={mediaUrl(product.featured_image.url)} alt={product.title} className="h5-product-image" />
        </div>
      ) : null}

      {/* Product Info */}
      <div className="h5-product-info">
        <div className="h5-product-price">
          ¥{Number(product.price).toFixed(2)}
        </div>
        <div className="h5-product-title">{product.title}</div>
        {product.summary && (
          <div className="h5-product-summary">{product.summary}</div>
        )}
      </div>

      {/* Product Detail Content */}
      {product.content && (
        <div className="h5-product-detail-content">
          <div className="h5-product-detail-title">商品详情</div>
          <div
            className="h5-product-detail-body"
            dangerouslySetInnerHTML={{ __html: product.content }}
          />
        </div>
      )}

      {/* Quantity */}
      <div className="h5-product-quantity">
        <div className="h5-quantity-label">数量</div>
        <div className="h5-qty-stepper">
          <button className="h5-qty-btn" disabled={quantity <= 1} onClick={() => setQuantity((q) => Math.max(1, q - 1))}>−</button>
          <span className="h5-qty-val">{quantity}</span>
          <button className="h5-qty-btn" onClick={() => setQuantity((q) => q + 1)}>+</button>
        </div>
      </div>

      {/* Bottom Bar */}
      <div className="h5-bottom-bar">
        <div className="h5-bottom-bar-icon" onClick={() => navigate('/h5')}>
          <span>🏠</span>
          <span>首页</span>
        </div>
        <div className="h5-bottom-bar-icon" onClick={() => navigate('/h5/cart')}>
          <span>🛒</span>
          <span>购物车</span>
        </div>
        <div className="h5-bottom-bar-icon">
          <span>♡</span>
          <span>收藏</span>
        </div>
        <button className="h5-bottom-bar-btn h5-bottom-bar-btn-add" onClick={handleAddToCart}>
          加入购物车
        </button>
        <button className="h5-bottom-bar-btn h5-bottom-bar-btn-buy" onClick={handleBuyNow}>
          立即购买
        </button>
      </div>
    </div>
  );
}
