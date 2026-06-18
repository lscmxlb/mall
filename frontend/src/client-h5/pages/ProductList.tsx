import React, { useState, useEffect } from 'react';
import { SearchBar as AntdSearchBar, Loading, Tag } from 'antd-mobile';
import { useSearchParams, useNavigate } from 'react-router-dom';
import ProductCard from '../components/ProductCard';
import EmptyState from '../components/EmptyState';
import { productApi, type Product } from '../api/product';

export default function ProductListPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialQ = searchParams.get('q') || '';
  const initialCat = searchParams.get('category_id') || '';

  const [products, setProducts] = useState<Product[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [loading, setLoading] = useState(true);
  const [categories, setCategories] = useState<any[]>([]);
  const [keyword, setKeyword] = useState(initialQ);
  const [activeCategory, setActiveCategory] = useState<string>(initialCat);
  const [ordering, setOrdering] = useState('-created_at');

  const orderingOptions = [
    { key: '-created_at', title: '综合' },
    { key: 'price', title: '价格' },
    { key: '-sales', title: '销量' },
    { key: '-created_at', title: '新品' },
  ];

  useEffect(() => {
    productApi.getCategories()
      .then((data) => {
        const arr = Array.isArray(data) ? data : (data as any).results || [];
        const flat: any[] = [];
        for (const cat of arr) {
          flat.push({ id: cat.id, name: cat.name });
          if (cat.children) {
            for (const child of cat.children) {
              flat.push({ id: child.id, name: child.name });
            }
          }
        }
        setCategories(flat);
      })
      .catch(() => {});

    loadProducts(1, initialQ, initialCat, ordering);
  }, []);

  const loadProducts = async (p: number, q?: string, catId?: string, order?: string) => {
    setLoading(true);
    const params: Record<string, any> = { page: p, page_size: 20 };
    if (q) params.q = q;
    if (catId) params.category_id = parseInt(catId);
    if (order) params.ordering = order;

    try {
      const res = await productApi.getList(params);
      const list = res.results || [];
      if (p === 1) setProducts(list);
      else setProducts((prev) => [...prev, ...list]);
      setHasMore(list.length > 0 && p * 20 < res.count);
      setPage(p);
    } catch {
      setHasMore(false);
    }
    setLoading(false);
  };

  const handleSearch = (val: string) => {
    setKeyword(val);
    loadProducts(1, val, activeCategory, ordering);
  };

  const handleCategoryChange = (catId: string) => {
    setActiveCategory(catId);
    loadProducts(1, keyword, catId, ordering);
  };

  const handleOrderChange = (order: string) => {
    setOrdering(order);
    loadProducts(1, keyword, activeCategory, order);
  };

  return (
    <div className="h5-page h5-product-list">
      {/* Search header */}
      <div className="h5-search-header">
        <AntdSearchBar
          value={keyword}
          onChange={setKeyword}
          onSearch={handleSearch}
          placeholder="搜索商品"
          showCancelButton={false}
          style={{ borderRadius: 18 }}
        />
      </div>

      {/* Category tags */}
      {categories.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', padding: '8px 12px', background: '#fff', gap: 4 }}>
          <Tag
            color={activeCategory === '' ? 'primary' : 'default'}
            onClick={() => handleCategoryChange('')}
          >
            全部
          </Tag>
          {categories.slice(0, 8).map((cat) => (
            <Tag
              key={cat.id}
              color={activeCategory === String(cat.id) ? 'primary' : 'default'}
              onClick={() => handleCategoryChange(String(cat.id))}
            >
              {cat.name}
            </Tag>
          ))}
        </div>
      )}

      {/* Sort nav */}
      <div className="h5-sort-nav">
        {orderingOptions.map((opt) => (
          <span
            key={opt.key}
            className={`h5-sort-item ${ordering === opt.key ? 'active' : ''}`}
            onClick={() => handleOrderChange(opt.key)}
          >
            {opt.title}
          </span>
        ))}
      </div>

      {/* Product grid */}
      {loading && products.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Loading /></div>
      ) : products.length === 0 ? (
        <EmptyState description="没有找到商品" />
      ) : (
        <>
          <div className="h5-product-grid">
            {products.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
          <div style={{ textAlign: 'center', padding: 16, color: '#999', fontSize: 12 }}>
            {hasMore ? '上拉加载更多' : '— 已经到底了 —'}
          </div>
        </>
      )}
    </div>
  );
}
