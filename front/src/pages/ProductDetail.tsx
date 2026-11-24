import { useState, useEffect } from 'react';
import { Swiper, Loading, Toast } from 'antd-mobile';
import { message } from 'antd';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi, mediaUrl, type Product, type ProductImage, type Sku } from '../api/product';
import { cartApi } from '../api/cart';
import { couponApi } from '../api/coupon';
import { reviewApi, type Review } from '../api/review';
import { useAuth } from '../hooks/useAuth';
import { refreshCartCount } from '../hooks/useCartCount';

interface ReviewSummary {
  avg_rating: number;
  total_reviews: number;
  with_image_count: number;
  recent: Review[];
}

export default function ProductDetailPage() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const { authenticated: isAuthenticated } = useAuth();

  const [product, setProduct] = useState<Product | null>(null);
  const [images, setImages] = useState<ProductImage[]>([]);
  const [selectedSkuId, setSelectedSkuId] = useState<number | null>(null);
  const [quantity, setQuantity] = useState(1);
  const [couponCount, setCouponCount] = useState(0);
  const [reviewSummary, setReviewSummary] = useState<ReviewSummary | null>(null);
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
      const activeSkus = (prod.skus || []).filter((s: Sku) => s.is_active);
      if (activeSkus.length === 1) {
        setSelectedSkuId(activeSkus[0].id);
      }
      setImages(Array.isArray(imgs) ? imgs : (imgs as any).results || []);
      setLoading(false);
    });
    reviewApi
      .getProductSummary(pid)
      .then((data) => setReviewSummary(data))
      .catch(() => setReviewSummary(null));
  }, [id]);

  // 领券入口：仅登录态拉取可领券数量，失败静默
  useEffect(() => {
    if (!isAuthenticated) {
      setCouponCount(0);
      return;
    }
    let cancelled = false;
    couponApi
      .getList()
      .then((data) => {
        if (!cancelled) setCouponCount(data.count || data.results?.length || 0);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated]);

  const activeSkus = (product?.skus || []).filter((s: Sku) => s.is_active);
  const selectedSku = activeSkus.find((s: Sku) => s.id === selectedSkuId) || null;
  const needSelectSku = activeSkus.length > 1;
  const displayStock = selectedSku ? selectedSku.stock : (product?.stock ?? 0);
  const soldOut = selectedSku ? selectedSku.stock <= 0 : false;

  const addWithSku = async (): Promise<boolean> => {
    if (!isAuthenticated) {
      navigate('/h5/login');
      return false;
    }
    if (!product) return false;
    if (needSelectSku && !selectedSku) {
      message.warning('请选择商品规格');
      return false;
    }
    try {
      await cartApi.add(product.id, selectedSku?.id ?? null, quantity);
      await refreshCartCount();
      return true;
    } catch (err: any) {
      if (err?.message?.includes('401') || err?.message?.includes('auth_required')) {
        navigate('/h5/login');
      } else {
        message.error(err?.message || '操作失败');
      }
      return false;
    }
  };

  const handleAddToCart = async () => {
    if (await addWithSku()) {
      Toast.show({ icon: 'success', content: '已加入购物车' });
    }
  };

  const handleBuyNow = async () => {
    if (await addWithSku()) {
      navigate('/h5/checkout');
    }
  };

  if (loading || !product) {
    return (
      <div className="h5-page" style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
        <Loading />
      </div>
    );
  }

  // §5.5 参数表合并顺序：系统字段在前，自定义参数按后台排序，空值跳过
  const paramRows: { label: string; value: string }[] = [];
  const pushParam = (label: string, value?: string | number | null) => {
    const text = value === undefined || value === null ? '' : String(value).trim();
    if (text) paramRows.push({ label, value: text });
  };
  pushParam('产地', product.origin);
  pushParam('生产厂家', product.manufacturer);
  pushParam('批准文号', product.approval_number);
  pushParam('批号', product.batch_number);
  pushParam('重量', product.weight ? `${product.weight} kg` : '');
  pushParam('尺寸', product.dimensions);
  pushParam('计量单位', product.uom_name);
  if (Number(product.min_order_quantity) > 1) {
    pushParam('起购数量', product.min_order_quantity);
  }
  (product.params || []).forEach((p) => pushParam(p.name, p.value));

  const serviceTags = (product.service_tags || []).filter((t) => t && t.trim());
  const waterConfig = product.water_config?.status ? product.water_config : null;
  const waterTotalBuckets = waterConfig
    ? (waterConfig.total_buckets || waterConfig.buy_count + waterConfig.give_buckets)
    : 0;
  const featuredImageUrl = product.featured_image?.url ? mediaUrl(product.featured_image.url) : '';
  const firstImageUrl =
    featuredImageUrl ||
    (images[0]?.image?.url ? mediaUrl(images[0].image.url) : '');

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
      ) : featuredImageUrl ? (
        <div className="h5-product-images">
          <img src={featuredImageUrl} alt={product.title} className="h5-product-image" />
        </div>
      ) : null}

      {/* 商品视频：有值时展示在图集下方 */}
      {product.video_url && (
        <div className="h5-product-video">
          <video controls preload="metadata" poster={firstImageUrl || undefined} src={product.video_url} />
        </div>
      )}

      {/* Product Info */}
      <div className="h5-product-info">
        <div className="h5-product-price">
          {selectedSku ? (
            <>
              ¥{Number(selectedSku.price).toFixed(2)}
              {selectedSku.original_price && Number(selectedSku.original_price) > Number(selectedSku.price) && (
                <span style={{ marginLeft: 8, fontSize: 13, color: '#999', textDecoration: 'line-through' }}>
                  ¥{Number(selectedSku.original_price).toFixed(2)}
                </span>
              )}
            </>
          ) : Number(product.price_max) > Number(product.price_min) ? (
            <>¥{Number(product.price_min).toFixed(2)} ~ ¥{Number(product.price_max).toFixed(2)}</>
          ) : (
            <>¥{Number(product.price_min).toFixed(2)}</>
          )}
        </div>
        <div className="h5-product-title">{product.title}</div>
        {product.summary && (
          <div className="h5-product-summary">{product.summary}</div>
        )}
      </div>

      {/* 水业务权益 */}
      {waterConfig && waterConfig.water_type > 0 && (
        <div className="h5-product-water" style={{ margin: '8px 12px', padding: 12, background: '#fff', borderRadius: 8 }}>
          <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 8 }}>
            {waterConfig.water_type === 1 ? '水票套餐' : waterConfig.water_type === 2 ? '促销套餐' : '配送费商品'}
          </div>
          {(waterConfig.buy_count > 0 || waterConfig.give_buckets > 0) && (
            <div style={{ fontSize: 13, color: '#333', marginBottom: 6 }}>
              买 {waterConfig.buy_count} 赠 {waterConfig.give_buckets} · 共 {waterTotalBuckets} 桶
            </div>
          )}
          {waterConfig.expire_days > 0 && (
            <div style={{ fontSize: 12, color: '#888', marginBottom: 4 }}>
              水票有效期 {waterConfig.expire_days} 天
            </div>
          )}
          {waterConfig.is_bucket_deposit && Number(waterConfig.deposit_price) > 0 && (
            <div style={{ fontSize: 12, color: '#888', marginBottom: 4 }}>
              循环桶押金 ¥{Number(waterConfig.deposit_price).toFixed(2)}/桶，可退
            </div>
          )}
          <div style={{ fontSize: 12, color: '#888' }}>
            {Number(waterConfig.delivery_fee) > 0
              ? `配送费 ¥${Number(waterConfig.delivery_fee).toFixed(2)}/单`
              : '免配送费'}
            {waterConfig.min_delivery_buckets > 0 ? ` · ${waterConfig.min_delivery_buckets} 桶起送` : ''}
            {waterConfig.allow_pickup ? ' · 支持网点自提' : ''}
          </div>
        </div>
      )}

      {/* 服务保障 */}
      {serviceTags.length > 0 && (
        <div className="h5-product-services">
          {serviceTags.map((tag) => (
            <span key={tag} className="h5-product-service-tag">✓ {tag}</span>
          ))}
        </div>
      )}

      {/* 领券入口 */}
      {couponCount > 0 && (
        <div className="h5-product-coupon" onClick={() => navigate('/h5/coupons')}>
          <span>🎫 {couponCount} 张优惠券可领</span>
          <span style={{ color: '#f50' }}>去领取 ›</span>
        </div>
      )}

      {/* SKU Selector */}
      {needSelectSku && (
        <div className="h5-product-skus" style={{ padding: '0 12px 8px' }}>
          <div style={{ fontSize: 14, color: '#666', margin: '8px 0' }}>
            规格{selectedSku ? `：${selectedSku.spec_display}` : ''}
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {activeSkus.map((s) => {
              const disabled = s.stock <= 0;
              const active = s.id === selectedSkuId;
              return (
                <button
                  key={s.id}
                  disabled={disabled}
                  onClick={() => setSelectedSkuId(s.id)}
                  style={{
                    padding: '6px 12px',
                    borderRadius: 4,
                    fontSize: 13,
                    cursor: disabled ? 'not-allowed' : 'pointer',
                    border: active ? '1px solid #ff5000' : '1px solid #ddd',
                    background: active ? '#fff2ee' : disabled ? '#f5f5f5' : '#fff',
                    color: disabled ? '#bbb' : active ? '#ff5000' : '#333',
                  }}
                >
                  {s.spec_display || s.code || `规格#${s.id}`}
                  {disabled && '（无货）'}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Quantity */}
      <div className="h5-product-quantity">
        <div className="h5-quantity-label">数量（库存 {displayStock} 件）</div>
        <div className="h5-qty-stepper">
          <button className="h5-qty-btn" disabled={quantity <= 1} onClick={() => setQuantity((q) => Math.max(1, q - 1))}>−</button>
          <span className="h5-qty-val">{quantity}</span>
          <button className="h5-qty-btn" disabled={soldOut || quantity >= displayStock} onClick={() => setQuantity((q) => q + 1)}>+</button>
        </div>
      </div>

      {/* 商品参数 */}
      {paramRows.length > 0 && (
        <div className="h5-product-params">
          <div className="h5-product-detail-title">商品参数</div>
          {paramRows.map((row, index) => (
            <div
              key={`${row.label}-${index}`}
              className={`h5-product-param-row${index % 2 === 1 ? ' h5-product-param-row-alt' : ''}`}
            >
              <span className="h5-product-param-label">{row.label}</span>
              <span className="h5-product-param-value">{row.value}</span>
            </div>
          ))}
        </div>
      )}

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

      {/* 评价摘要 */}
      {reviewSummary && (
        <div className="h5-product-reviews">
          <div className="h5-product-reviews-head">
            <span>商品评价（{reviewSummary.total_reviews}）</span>
            {reviewSummary.total_reviews > 0 && (
              <span className="h5-product-reviews-score">
                {reviewSummary.avg_rating.toFixed(1)} 分 · {reviewSummary.with_image_count} 条带图
              </span>
            )}
          </div>
          {reviewSummary.total_reviews === 0 ? (
            <div className="h5-product-reviews-empty">暂无评价，购买后可发表评价</div>
          ) : (
            (reviewSummary.recent || []).slice(0, 2).map((item) => (
              <div key={item.id} className="h5-product-review-item">
                <div className="h5-product-review-user">
                  {item.user_name || '匿名用户'}
                  <span className="h5-product-review-stars">{'★'.repeat(item.rating)}{'☆'.repeat(Math.max(0, 5 - item.rating))}</span>
                </div>
                <div className="h5-product-review-text">{item.content || '用户未填写评价内容'}</div>
              </div>
            ))
          )}
        </div>
      )}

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
        <button
          className="h5-bottom-bar-btn h5-bottom-bar-btn-add"
          onClick={handleAddToCart}
          disabled={soldOut}
          style={soldOut ? { opacity: 0.5 } : undefined}
        >
          加入购物车
        </button>
        <button
          className="h5-bottom-bar-btn h5-bottom-bar-btn-buy"
          onClick={handleBuyNow}
          disabled={soldOut}
          style={soldOut ? { opacity: 0.5 } : undefined}
        >
          立即购买
        </button>
      </div>
    </div>
  );
}