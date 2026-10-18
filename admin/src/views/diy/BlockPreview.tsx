import React from 'react';
import { Carousel } from 'antd';
import { COMPONENT_META, type DiyComponent } from './types';
import { assetUrl, formatCountdown } from './utils';
import { couponValueText, productOriginalPrice, productSpecText, type RefCategory, type RefCoupon, type RefProduct } from './reference';

interface BlockPreviewProps {
  component: DiyComponent;
  products: Map<number, RefProduct>;
  categories: RefCategory[];
  coupons: Map<number, RefCoupon>;
  now: number;
}

const Placeholder: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      minHeight: 64,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      color: '#bbb',
      fontSize: 12,
      background: '#fafafa',
      border: '1px dashed #e5e5e5',
    }}
  >
    {text}
  </div>
);

const BlockPreview: React.FC<BlockPreviewProps> = ({ component, products, categories, coupons, now }) => {
  const { type, props } = component;
  const [activeMenuIndex, setActiveMenuIndex] = React.useState(0);

  if (type === 'banner') {
    const items = (props.items || []).filter((item: any) => item.image);
    const height = Number(props.height) || 160;
    if (!items.length) return <Placeholder text="轮播图：请添加图片" />;
    return (
      <div
        style={{
          height,
          borderRadius: Number(props.radius) || 0,
          overflow: 'hidden',
          background: '#f0f0f0',
        }}
      >
        <Carousel autoplay dots>
          {items.map((item: any, index: number) => (
            <div key={index} style={{ height }}>
              <img
                src={assetUrl(item.image)}
                alt={item.title}
                style={{ width: '100%', height, objectFit: 'cover', display: 'block' }}
              />
            </div>
          ))}
        </Carousel>
      </div>
    );
  }

  if (type === 'image') {
    if (!props.image) return <Placeholder text="单图：请上传图片" />;
    return (
      <div style={{ background: props.bg_color || undefined }}>
        <img
          src={assetUrl(props.image)}
          alt={props.alt}
          style={{ width: '100%', display: 'block' }}
        />
      </div>
    );
  }

  if (type === 'text') {
    return (
      <div
        style={{
          padding: Number(props.padding) || 0,
          background: props.bg_color || undefined,
          color: props.color || '#333',
          fontSize: Number(props.font_size) || 16,
          textAlign: (props.align || 'left') as any,
          whiteSpace: 'pre-wrap',
          wordBreak: 'break-word',
        }}
      >
        {props.content}
      </div>
    );
  }

  if (type === 'nav') {
    const items = props.items || [];
    const columns = Number(props.columns) || 4;
    if (!items.length) return <Placeholder text="图标导航：请添加导航项" />;
    return (
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: `repeat(${columns}, 1fr)`,
          gap: 8,
          padding: '10px 6px',
          background: props.bg_color || '#fff',
        }}
      >
        {items.map((item: any, index: number) => {
          const isImage = item.icon && (item.icon.startsWith('http') || item.icon.startsWith('/'));
          return (
            <div key={index} style={{ textAlign: 'center', minWidth: 0 }}>
              <div
                style={{
                  width: 36,
                  height: 36,
                  margin: '0 auto 4px',
                  borderRadius: '50%',
                  background: '#f0f5ff',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: 18,
                  overflow: 'hidden',
                }}
              >
                {isImage ? (
                  <img
                    src={assetUrl(item.icon)}
                    alt=""
                    style={{ width: 24, height: 24, objectFit: 'contain' }}
                  />
                ) : (
                  item.icon || '📌'
                )}
              </div>
              <div
                style={{
                  fontSize: 11,
                  color: '#333',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                }}
              >
                {item.title}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  if (type === 'product_grid') {
    const ids: number[] = props.product_ids || [];
    const columns = Number(props.columns) || 2;
    return (
      <div style={{ padding: '10px 8px', background: '#f7f8fa' }}>
        {props.title && (
          <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>{props.title}</div>
        )}
        {!ids.length ? (
          <Placeholder text="商品橱窗：请选择商品" />
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${columns}, 1fr)`, gap: 8 }}>
            {ids.map((id) => {
              const product = products.get(id);
              return (
                <div key={id} style={{ background: '#fff', borderRadius: 8, overflow: 'hidden' }}>
                  {product?.featured_image?.url ? (
                    <img
                      src={assetUrl(product.featured_image.url)}
                      alt={product.title}
                      style={{ width: '100%', height: 90, objectFit: 'cover', display: 'block' }}
                    />
                  ) : (
                    <div
                      style={{
                        height: 90,
                        background: '#f5f5f5',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: '#ccc',
                      }}
                    >
                      📦
                    </div>
                  )}
                  <div style={{ padding: '6px 8px 8px' }}>
                    <div
                      style={{
                        fontSize: 12,
                        lineHeight: '16px',
                        height: 32,
                        overflow: 'hidden',
                        color: '#333',
                      }}
                    >
                      {product?.title || `商品 #${id}`}
                    </div>
                    {props.show_price !== false && (
                      <div style={{ color: '#ff4d4f', fontSize: 13, fontWeight: 600, marginTop: 4 }}>
                        ¥{Number(product?.price_min || 0).toFixed(2)}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  if (type === 'category_nav') {
    const ids: number[] = props.category_ids || [];
    const topLevel = categories.filter((item) => !item.parent_id);
    const selected = ids.length
      ? ids.map((id) => categories.find((item) => item.id === id)).filter(Boolean)
      : topLevel;
    const items = (selected.length ? selected : topLevel).slice(0, 10) as RefCategory[];
    const columns = Number(props.columns) || 4;
    return (
      <div style={{ padding: '10px 8px', background: '#fff' }}>
        {props.title && (
          <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>{props.title}</div>
        )}
        {!items.length ? (
          <Placeholder text="分类导航：暂无分类" />
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${columns}, 1fr)`, gap: 8 }}>
            {items.map((item) => (
              <div key={item.id} style={{ textAlign: 'center' }}>
                <div
                  style={{
                    width: 40,
                    height: 40,
                    margin: '0 auto 4px',
                    borderRadius: '50%',
                    background: '#e6f4ff',
                    color: '#1677ff',
                    fontSize: 15,
                    fontWeight: 600,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {item.name.slice(0, 1)}
                </div>
                <div
                  style={{
                    fontSize: 11,
                    color: '#333',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {item.name}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (type === 'menu_products') {
    const configuredGroups = (props.groups || []).filter(
      (group: any) => (group.product_ids || []).length > 0,
    );
    if (!configuredGroups.length) {
      return <Placeholder text="分类点单：请为分类分组选择商品" />;
    }
    const active = configuredGroups[Math.min(activeMenuIndex, configuredGroups.length - 1)];
    const activeProducts = (active.product_ids || [])
      .map((id: number) => products.get(id))
      .filter(Boolean) as RefProduct[];
    return (
      <div
        className="diy-menu-preview"
        style={{
          height: Number(props.height) || 520,
          background: props.bg_color || '#f5f6f7',
        }}
      >
        <div className="diy-menu-preview-rail">
          {configuredGroups.map((group: any, index: number) => {
            const isImage =
              group.icon && (group.icon.startsWith('http') || group.icon.startsWith('/'));
            return (
              <button
                type="button"
                key={index}
                className={`diy-menu-preview-cat${
                  index === Math.min(activeMenuIndex, configuredGroups.length - 1)
                    ? ' is-active'
                    : ''
                }`}
                onClick={() => setActiveMenuIndex(index)}
              >
                <span className="diy-menu-preview-cat-label">
                  {isImage ? (
                    <img src={assetUrl(group.icon)} alt="" />
                  ) : group.icon ? (
                    <span>{group.icon}</span>
                  ) : null}
                  <span>{group.title}</span>
                </span>
                {group.badge && <span className="diy-menu-preview-badge">{group.badge}</span>}
              </button>
            );
          })}
        </div>
        <div className="diy-menu-preview-main">
          <div className="diy-menu-preview-head">
            <div className="diy-menu-preview-title">{active.title}</div>
            {active.subtitle && (
              <div className="diy-menu-preview-subtitle">{active.subtitle}</div>
            )}
          </div>
          <div className="diy-menu-preview-list">
            {activeProducts.length === 0 ? (
              <Placeholder text="该分类暂无在售商品" />
            ) : (
              activeProducts.map((product) => {
                const price = Number(product.price_min || 0);
                const originalPrice = productOriginalPrice(product);
                return (
                  <div className="diy-menu-preview-card" key={product.id}>
                    <div className="diy-menu-preview-img">
                      {product.featured_image?.url ? (
                        <img
                          src={assetUrl(product.featured_image.url)}
                          alt={product.title}
                        />
                      ) : (
                        <span>📦</span>
                      )}
                    </div>
                    <div className="diy-menu-preview-info">
                      <div className="diy-menu-preview-name">{product.title}</div>
                      {props.show_tags !== false && !!product.tags?.length && (
                        <div className="diy-menu-preview-chips">
                          {product.tags.slice(0, 3).map((tag) => (
                            <span className="diy-menu-preview-chip" key={tag.id}>
                              {tag.name}
                            </span>
                          ))}
                        </div>
                      )}
                      {props.show_description !== false && product.summary && (
                        <div className="diy-menu-preview-desc">{product.summary}</div>
                      )}
                      <div className="diy-menu-preview-spec">
                        {productSpecText(product) || '默认规格'}
                      </div>
                      <div className="diy-menu-preview-bottom">
                        <span className="diy-menu-preview-price">¥{price.toFixed(2)}</span>
                        {props.show_original_price !== false && originalPrice > price && (
                          <span className="diy-menu-preview-original">
                            ¥{originalPrice.toFixed(2)}
                          </span>
                        )}
                        <span className="diy-menu-preview-plus">＋</span>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    );
  }

  if (type === 'spacer') {
    return (
      <div
        style={{
          height: Number(props.height) || 20,
          background:
            props.bg_color ||
            'repeating-linear-gradient(45deg, #fafafa, #fafafa 6px, #f3f3f3 6px, #f3f3f3 12px)',
        }}
      />
    );
  }

  if (type === 'notice') {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          padding: '8px 12px',
          background: props.bg_color || '#fff7e6',
          color: props.color || '#fa8c16',
          fontSize: 12,
        }}
      >
        <span style={{ flexShrink: 0 }}>{props.icon || '📢'}</span>
        <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {props.text}
        </span>
        {props.link && <span>›</span>}
      </div>
    );
  }

  if (type === 'countdown') {
    const end = new Date(props.end_time).getTime();
    const remain = Number.isFinite(end) ? end - now : 0;
    return (
      <div
        style={{
          padding: '12px 10px',
          background: props.bg_color || '#ff4d4f',
          color: props.text_color || '#fff',
          textAlign: 'center',
        }}
      >
        {props.title && <div style={{ fontSize: 13, marginBottom: 6 }}>{props.title}</div>}
        <div style={{ fontSize: 20, fontWeight: 700, letterSpacing: 1, fontVariantNumeric: 'tabular-nums' }}>
          {formatCountdown(remain)}
        </div>
      </div>
    );
  }

  if (type === 'video') {
    return (
      <div>
        <div
          style={{
            position: 'relative',
            height: 180,
            background: props.poster ? '#000' : 'linear-gradient(135deg, #1f1f1f, #434343)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          {props.poster && (
            <img
              src={assetUrl(props.poster)}
              alt=""
              style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', opacity: 0.7 }}
            />
          )}
          <div
            style={{
              position: 'relative',
              width: 44,
              height: 44,
              borderRadius: '50%',
              background: 'rgba(0,0,0,0.55)',
              color: '#fff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 18,
            }}
          >
            ▶
          </div>
        </div>
        {props.title && (
          <div style={{ padding: '6px 10px', fontSize: 12, color: '#333' }}>{props.title}</div>
        )}
      </div>
    );
  }

  if (type === 'coupon') {
    const ids: number[] = props.coupon_ids || [];
    const list = ids.length
      ? ids.map((id) => coupons.get(id)).filter(Boolean)
      : Array.from(coupons.values()).slice(0, 4);
    const columns = Number(props.columns) || 1;
    return (
      <div style={{ padding: '10px 8px', background: '#fff' }}>
        {props.title && (
          <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>{props.title}</div>
        )}
        {!list.length ? (
          <Placeholder text="优惠券：暂无可领取优惠券" />
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${columns}, 1fr)`, gap: 8 }}>
            {(list as RefCoupon[]).map((coupon) => (
              <div
                key={coupon.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  border: '1px solid #ffe1b8',
                  background: '#fff8f0',
                  borderRadius: 6,
                  padding: '8px 10px',
                }}
              >
                <div style={{ color: '#ff4d4f', fontWeight: 700, fontSize: 18, minWidth: 46 }}>
                  {couponValueText(coupon)}
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12, color: '#333', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {coupon.name}
                  </div>
                  <div style={{ fontSize: 11, color: '#999' }}>
                    {Number(coupon.min_order_amount) > 0
                      ? `满¥${Number(coupon.min_order_amount)}可用`
                      : '无门槛'}
                  </div>
                </div>
                <div
                  style={{
                    background: '#ff4d4f',
                    color: '#fff',
                    borderRadius: 20,
                    fontSize: 11,
                    padding: '2px 10px',
                    flexShrink: 0,
                  }}
                >
                  领取
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (type === 'rich_text') {
    return (
      <iframe
        title={`richtext-${component.id}`}
        sandbox=""
        srcDoc={`<style>body{margin:0;padding:10px;font-family:-apple-system,sans-serif;font-size:14px;color:#333;line-height:1.7;word-break:break-word}img{max-width:100%}</style>${props.html || ''}`}
        style={{ width: '100%', height: 220, border: 'none', background: '#fff', display: 'block' }}
      />
    );
  }

  const meta = (COMPONENT_META as Record<string, { label: string }>)[type];
  return <Placeholder text={`${meta?.label || type}：暂不支持预览`} />;
};

export default BlockPreview;
