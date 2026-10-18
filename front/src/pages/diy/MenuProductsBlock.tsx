import { useState } from 'react';
import { mediaUrl } from '../../api/client';

interface MenuProductsBlockProps {
  props: Record<string, any>;
  onOpenProduct: (id: number) => void;
}

export default function MenuProductsBlock({ props, onOpenProduct }: MenuProductsBlockProps) {
  const groups = (props.groups || []).filter(
    (group: any) => (group.products || []).length > 0,
  );
  const [activeIndex, setActiveIndex] = useState(0);
  if (!groups.length) return null;

  const currentIndex = Math.min(activeIndex, groups.length - 1);
  const active = groups[currentIndex];
  const height = Number(props.height) || 520;

  return (
    <div
      className="diy-block diy-menu-block"
      style={{ height, background: props.bg_color || '#f5f6f7' }}
    >
      <div className="diy-menu-rail">
        {groups.map((group: any, index: number) => {
          const isImage =
            group.icon && (group.icon.startsWith('http') || group.icon.startsWith('/'));
          return (
            <button
              type="button"
              key={`${group.title}-${index}`}
              className={`diy-menu-rail-item${index === currentIndex ? ' is-active' : ''}`}
              onClick={() => setActiveIndex(index)}
            >
              <span className="diy-menu-rail-label">
                {isImage ? (
                  <img src={mediaUrl(group.icon)} alt="" />
                ) : group.icon ? (
                  <span className="diy-menu-rail-emoji">{group.icon}</span>
                ) : null}
                <span className="diy-menu-rail-text">{group.title}</span>
              </span>
              {group.badge && <span className="diy-menu-rail-badge">{group.badge}</span>}
            </button>
          );
        })}
      </div>
      <div className="diy-menu-main">
        <div className="diy-menu-head">
          <div className="diy-menu-title">{active.title}</div>
          {active.subtitle && <div className="diy-menu-subtitle">{active.subtitle}</div>}
        </div>
        <div className="diy-menu-list">
          {(active.products || []).map((product: any) => {
            const price = Number(product.price_min || 0);
            const originalPrice = Number(product.original_price || 0);
            return (
              <div
                className="diy-menu-card"
                key={product.id}
                onClick={() => onOpenProduct(product.id)}
              >
                <div className="diy-menu-card-img">
                  {product.featured_image?.url ? (
                    <img
                      src={mediaUrl(product.featured_image.url)}
                      alt={product.title}
                    />
                  ) : (
                    <span>📦</span>
                  )}
                </div>
                <div className="diy-menu-card-info">
                  <div className="diy-menu-card-title">{product.title}</div>
                  {props.show_tags !== false && !!product.tags?.length && (
                    <div className="diy-menu-chips">
                      {product.tags.slice(0, 4).map((tag: string, tagIndex: number) => (
                        <span
                          key={`${tag}-${tagIndex}`}
                          className={`diy-menu-chip${tagIndex % 2 ? ' is-warm' : ''}`}
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                  {props.show_description !== false && product.summary && (
                    <div className="diy-menu-desc">{product.summary}</div>
                  )}
                  <div className="diy-menu-spec">
                    规格：{product.spec_display || '默认规格'}
                  </div>
                  <div className="diy-menu-card-bottom">
                    <span className="diy-menu-price">¥{price.toFixed(2)}</span>
                    {props.show_original_price !== false && originalPrice > price && (
                      <span className="diy-menu-original">¥{originalPrice.toFixed(2)}</span>
                    )}
                    <button
                      type="button"
                      className="diy-menu-add"
                      aria-label="查看商品"
                      onClick={(event) => {
                        event.stopPropagation();
                        onOpenProduct(product.id);
                      }}
                    >
                      ＋
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
