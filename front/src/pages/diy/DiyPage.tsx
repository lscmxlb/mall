import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Loading, Swiper, Toast } from 'antd-mobile';
import { h5Api, mediaUrl } from '../../api/client';
import { couponApi } from '../../api/coupon';
import { useAuth } from '../../hooks/useAuth';
import MenuProductsBlock from './MenuProductsBlock';
import './diy.css';

interface DiyComponentData {
  id: string;
  type: string;
  props: Record<string, any>;
}

interface DiyPageData {
  id: number;
  name: string;
  page_code: string;
  page_type: string;
  components: DiyComponentData[];
}

function formatCountdown(ms: number): string {
  if (ms <= 0) return '00:00:00';
  const total = Math.floor(ms / 1000);
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const clock = [hours, minutes, seconds].map((n) => String(n).padStart(2, '0')).join(':');
  return days > 0 ? `${days}天 ${clock}` : clock;
}

function couponValueText(coupon: any): { main: string; sub?: string } {
  if (coupon.type === 'percentage') {
    return { main: `${(Number(coupon.value) * 10).toFixed(1)}折` };
  }
  if (coupon.type === 'free_shipping') {
    return { main: '包邮' };
  }
  return { main: `¥${Number(coupon.value)}` };
}

export default function DiyPage() {
  const { pageCode } = useParams();
  const navigate = useNavigate();
  const { authenticated } = useAuth();
  const [page, setPage] = useState<DiyPageData | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [now, setNow] = useState(Date.now());
  const [serverOffset, setServerOffset] = useState(0);
  const [claimed, setClaimed] = useState<Set<number>>(new Set());
  const [claiming, setClaiming] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setNotFound(false);
    h5Api
      .get<DiyPageData>(`/api/diy/pages/${pageCode}/`)
      .then((data) => {
        if (cancelled) return;
        setPage(data);
        document.title = data.name;
        const countdown = (data.components || []).find((item) => item.type === 'countdown');
        if (countdown?.props?.server_time) {
          setServerOffset(new Date(countdown.props.server_time).getTime() - Date.now());
        }
      })
      .catch(() => {
        if (!cancelled) setNotFound(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [pageCode]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!authenticated) {
      setClaimed(new Set());
      return;
    }
    let cancelled = false;
    couponApi
      .getMyCoupons({ status: 'unused', page_size: 200 })
      .then((data) => {
        if (cancelled) return;
        const ids = (data.results || []).map((item: any) => Number(item.coupon));
        setClaimed(new Set(ids.filter((id) => Number.isFinite(id))));
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [authenticated]);

  const openLink = (link?: string) => {
    if (!link) return;
    if (link.startsWith('//') || /^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(link)) {
      window.location.href = link;
      return;
    }
    navigate(link);
  };

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/h5');
    }
  };

  const handleClaim = async (couponId: number) => {
    if (!authenticated) {
      Toast.show({ content: '请先登录后再领取' });
      navigate('/h5/login');
      return;
    }
    setClaiming(couponId);
    try {
      await couponApi.claim(couponId);
      Toast.show({ icon: 'success', content: '领取成功' });
      setClaimed((prev) => new Set(prev).add(couponId));
    } catch (err: any) {
      Toast.show({ content: err?.message || '领取失败' });
    } finally {
      setClaiming(null);
    }
  };

  const renderComponent = (component: DiyComponentData) => {
    const { type, props } = component;

    if (type === 'banner') {
      const items = (props.items || []).filter((item: any) => item.image);
      if (!items.length) return null;
      const height = Number(props.height) || 160;
      return (
        <div
          className="diy-block diy-banner"
          style={{ height, borderRadius: Number(props.radius) || 0 }}
        >
          <Swiper loop autoplay style={{ height }}>
            {items.map((item: any, index: number) => (
              <Swiper.Item key={index}>
                <img
                  src={mediaUrl(item.image)}
                  alt={item.title || ''}
                  style={{ height, width: '100%', objectFit: 'cover' }}
                  onClick={() => openLink(item.link)}
                />
              </Swiper.Item>
            ))}
          </Swiper>
        </div>
      );
    }

    if (type === 'image') {
      if (!props.image) return null;
      return (
        <div className="diy-block" style={{ background: props.bg_color || undefined }}>
          <img
            src={mediaUrl(props.image)}
            alt={props.alt || ''}
            style={{ width: '100%', display: 'block' }}
            onClick={() => openLink(props.link)}
          />
        </div>
      );
    }

    if (type === 'text') {
      return (
        <div
          className="diy-block diy-text"
          style={{
            padding: Number(props.padding) || 0,
            background: props.bg_color || undefined,
            color: props.color || '#333',
            fontSize: Number(props.font_size) || 16,
            textAlign: (props.align || 'left') as any,
          }}
        >
          {props.content}
        </div>
      );
    }

    if (type === 'nav') {
      const items = props.items || [];
      if (!items.length) return null;
      return (
        <div
          className="diy-block diy-nav"
          style={{
            gridTemplateColumns: `repeat(${Number(props.columns) || 4}, 1fr)`,
            background: props.bg_color || '#fff',
          }}
        >
          {items.map((item: any, index: number) => {
            const isImage = item.icon && (item.icon.startsWith('http') || item.icon.startsWith('/'));
            return (
              <div className="diy-nav-item" key={index} onClick={() => openLink(item.link)}>
                <div className="diy-nav-icon">
                  {isImage ? <img src={mediaUrl(item.icon)} alt="" /> : item.icon || '📌'}
                </div>
                <div className="diy-nav-title">{item.title}</div>
              </div>
            );
          })}
        </div>
      );
    }

    if (type === 'product_grid') {
      const products = props.products || [];
      return (
        <div className="diy-block diy-section">
          {props.title && <div className="diy-section-title">{props.title}</div>}
          {products.length === 0 ? (
            <div style={{ color: '#bbb', fontSize: 12, padding: '12px 0' }}>暂无商品</div>
          ) : (
            <div
              className="diy-products"
              style={{ gridTemplateColumns: `repeat(${Number(props.columns) || 2}, 1fr)` }}
            >
              {products.map((product: any) => (
                <div
                  className="h5-product-card"
                  key={product.id}
                  onClick={() => navigate(`/h5/products/${product.id}`)}
                >
                  <div className="h5-product-card-img">
                    {product.featured_image?.url ? (
                      <img src={mediaUrl(product.featured_image.url)} alt={product.title} />
                    ) : (
                      <div className="h5-product-card-placeholder">📦</div>
                    )}
                  </div>
                  <div className="h5-product-card-info">
                    <div className="h5-product-card-title">{product.title}</div>
                    {props.show_price !== false && (
                      <div className="h5-product-card-bottom">
                        <span className="h5-product-card-price">
                          ¥{Number(product.price_min || 0).toFixed(2)}
                          {Number(product.price_max) > Number(product.price_min) && ' 起'}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      );
    }

    if (type === 'category_nav') {
      const categories = (props.categories || []).slice(0, 10);
      if (!categories.length) return null;
      return (
        <div className="diy-block diy-section">
          {props.title && <div className="diy-section-title">{props.title}</div>}
          <div
            className="diy-categories"
            style={{ gridTemplateColumns: `repeat(${Number(props.columns) || 4}, 1fr)` }}
          >
            {categories.map((category: any) => (
              <div
                className="diy-category-item"
                key={category.id}
                onClick={() => navigate(`/h5/products?category_id=${category.id}`)}
              >
                <div className="diy-category-avatar">{category.name.slice(0, 1)}</div>
                <div className="diy-category-name">{category.name}</div>
              </div>
            ))}
          </div>
        </div>
      );
    }

    if (type === 'menu_products') {
      return (
        <MenuProductsBlock
          props={props}
          onOpenProduct={(id) => navigate(`/h5/products/${id}`)}
        />
      );
    }

    if (type === 'spacer') {
      return (
        <div
          className="diy-block"
          style={{ height: Number(props.height) || 20, background: props.bg_color || undefined }}
        />
      );
    }

    if (type === 'notice') {
      return (
        <div
          className="diy-block diy-notice"
          style={{ background: props.bg_color || '#fff7e6', color: props.color || '#fa8c16' }}
          onClick={() => openLink(props.link)}
        >
          <span style={{ flexShrink: 0 }}>{props.icon || '📢'}</span>
          <span className="diy-notice-text">{props.text}</span>
          {props.link && <span>›</span>}
        </div>
      );
    }

    if (type === 'countdown') {
      const end = new Date(props.end_time).getTime();
      const remain = Number.isFinite(end) ? end - (now + serverOffset) : 0;
      return (
        <div
          className="diy-block diy-countdown"
          style={{ background: props.bg_color || '#ff4d4f', color: props.text_color || '#fff' }}
        >
          {props.title && <div className="diy-countdown-title">{props.title}</div>}
          <div className="diy-countdown-clock">{formatCountdown(remain)}</div>
        </div>
      );
    }

    if (type === 'video') {
      if (!props.url) return null;
      return (
        <div className="diy-block diy-video">
          <video src={mediaUrl(props.url)} poster={props.poster ? mediaUrl(props.poster) : undefined} controls playsInline />
          {props.title && <div className="diy-video-title">{props.title}</div>}
        </div>
      );
    }

    if (type === 'coupon') {
      const coupons = (props.coupons || []).slice(0, 10);
      if (!coupons.length) return null;
      return (
        <div className="diy-block diy-section">
          {props.title && <div className="diy-section-title">{props.title}</div>}
          <div
            className="diy-coupons"
            style={{ gridTemplateColumns: `repeat(${Number(props.columns) || 1}, 1fr)` }}
          >
            {coupons.map((coupon: any) => {
              const value = couponValueText(coupon);
              const isClaimed = claimed.has(coupon.id);
              return (
                <div className="diy-coupon" key={coupon.id}>
                  <div className="diy-coupon-value">
                    {value.main}
                    {coupon.description && <small>{coupon.description}</small>}
                  </div>
                  <div className="diy-coupon-info">
                    <div className="diy-coupon-name">{coupon.name}</div>
                    <div className="diy-coupon-desc">
                      {Number(coupon.min_order_amount) > 0
                        ? `满¥${Number(coupon.min_order_amount)}可用`
                        : '无门槛'}
                      {coupon.end_at
                        ? ` · ${new Date(coupon.end_at).toLocaleDateString('zh-CN')} 到期`
                        : ''}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="diy-coupon-claim"
                    disabled={isClaimed || claiming === coupon.id}
                    onClick={() => handleClaim(coupon.id)}
                  >
                    {isClaimed ? '已领取' : claiming === coupon.id ? '领取中' : '领取'}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      );
    }

    if (type === 'rich_text') {
      if (!props.html) return null;
      // 发布时已由服务端按白名单清洗
      return (
        <div
          className="diy-block diy-rich-text"
          dangerouslySetInnerHTML={{ __html: props.html }}
        />
      );
    }

    return null;
  };

  if (loading) {
    return (
      <div className="diy-loading">
        <Loading color="#1677ff" />
      </div>
    );
  }

  if (notFound || !page) {
    return (
      <div className="diy-empty-state">
        <div style={{ fontSize: 48 }}>🏚️</div>
        <div style={{ marginTop: 12 }}>页面不存在或尚未发布</div>
        <button type="button" onClick={() => navigate('/h5')}>
          返回首页
        </button>
      </div>
    );
  }

  return (
    <div className="h5-page diy-page">
      <div className="diy-topbar">
        <span className="diy-topbar-back" onClick={handleBack}>
          ←
        </span>
        <span className="diy-topbar-title">{page.name}</span>
        <span className="diy-topbar-tag">DIY</span>
      </div>
      {page.components.map((component) => (
        <React.Fragment key={component.id}>{renderComponent(component)}</React.Fragment>
      ))}
    </div>
  );
}
