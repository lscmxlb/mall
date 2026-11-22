import { useState, useEffect } from 'react';
import { Swiper, Loading } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { h5Api } from '../api/client';
import ProductCard from '../components/ProductCard';
import SearchBar from '../components/SearchBar';
import EmptyState from '../components/EmptyState';
import { type Product } from '../api/product';

interface Slide {
  id: number;
  title: string;
  image_url: string;
  link_url?: string;
}

interface NavItem {
  id: number;
  title: string;
  icon_url?: string;
  link_url?: string;
}

const navIcons = [
  { icon: '📦', label: '全部商品', link: '/h5/products' },
  { icon: '🔥', label: '热门推荐', link: '/h5/products' },
  { icon: '🆕', label: '新品上架', link: '/h5/products' },
  { icon: '🎁', label: '优惠活动', link: '/h5/products' },
];

export default function HomePage() {
  const navigate = useNavigate();
  const [slides, setSlides] = useState<Slide[]>([]);
  const [navItems, setNavItems] = useState<NavItem[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [hasMore, setHasMore] = useState(true);
  const [, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    h5Api.get<Slide[] | { results: Slide[] }>('/api/display/slides/')
      .then((data) => setSlides(Array.isArray(data) ? data : data.results || []))
      .catch(() => {});

    h5Api.get<NavItem[]>('/api/display/quick-nav/')
      .then((data) => setNavItems(Array.isArray(data) ? data : []))
      .catch(() => {});

    loadProducts(1);
  }, []);

  const loadProducts = async (p: number) => {
    try {
      const res = await h5Api.get<{ results: Product[]; count: number }>('/api/products/', { page: p, page_size: 10 });
      const list = res.results || [];
      if (p === 1) {
        setProducts(list);
      } else {
        setProducts((prev) => [...prev, ...list]);
      }
      setHasMore(list.length > 0 && p * 10 < res.count);
      setPage(p);
    } catch {
      setHasMore(false);
    }
    setLoading(false);
  };

  const handleNavClick = (link: string) => {
    navigate(link);
  };

  return (
    <div className="h5-page h5-home">
      {/* Search */}
      <div className="h5-search-header">
        <SearchBar />
      </div>

      {/* Banner */}
      {slides.length > 0 && (
        <div style={{ padding: '8px 12px 0' }}>
          <div className="h5-home-swipe" style={{ borderRadius: 12, overflow: 'hidden' }}>
            <Swiper loop autoplay>
              {slides.map((s) => (
                <Swiper.Item key={s.id}>
                  <img
                    src={s.image_url.startsWith('http') ? s.image_url : `${window.location.origin}${s.image_url}`}
                    alt={s.title}
                    className="h5-home-swipe-img"
                    style={{ borderRadius: 12 }}
                  />
                </Swiper.Item>
              ))}
            </Swiper>
          </div>
        </div>
      )}

      {/* Nav Grid */}
      <div className="h5-nav-grid">
        {navIcons.map((n, i) => (
          <div key={i} className="h5-nav-item" onClick={() => handleNavClick(n.link)}>
            <div className="h5-nav-icon" style={{ background: '#f0f5ff' }}>{n.icon}</div>
            <span>{n.label}</span>
          </div>
        ))}
        {navItems.slice(0, 4).map((item) => (
          <div key={item.id} className="h5-nav-item" onClick={() => handleNavClick(item.link_url || '/h5/products')}>
            <div className="h5-nav-icon" style={{ background: '#f0f5ff' }}>
              {item.icon_url ? (
                <img
                  src={item.icon_url.startsWith('http') ? item.icon_url : `${window.location.origin}${item.icon_url}`}
                  alt={item.title}
                  style={{ width: 24, height: 24 }}
                />
              ) : '📌'}
            </div>
            <span>{item.title}</span>
          </div>
        ))}
      </div>

      {/* Products */}
      <div className="h5-section-header">
        <span>推荐商品</span>
        <span className="h5-section-header-more" onClick={() => navigate('/h5/products')}>查看更多 ›</span>
      </div>

      {loading && products.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 40 }}>
          <Loading />
        </div>
      ) : products.length === 0 ? (
        <EmptyState description="暂无推荐商品" />
      ) : (
        <>
          <div className="h5-home-products">
            {products.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
          <div style={{ textAlign: 'center', padding: 16, color: '#999', fontSize: 12 }}>
            {hasMore ? '上拉加载更多' : '— 已经到底了 —'}
          </div>
        </>
      )}

      {/* Spacer for bottom */}
      <div style={{ height: 60 }} />
    </div>
  );
}
