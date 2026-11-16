import React, { useEffect, useRef, useState } from 'react';
import { Select, Tag } from 'antd';
import { productApi, warehouseApi } from '../../services/api';

export interface SkuOption { label: string; value: number; sku: any }

/** 商品/SKU 远程搜索选择器（按商品分组） */
export const SkuSelect: React.FC<{
  value?: number;
  onChange?: (v: number, opt: SkuOption) => void;
  seedOptions?: { label: string; options: SkuOption[] }[];
  placeholder?: string;
}> = ({ value, onChange, seedOptions = [], placeholder = '搜索商品/SKU' }) => {
  const [groups, setGroups] = useState<{ label: string; options: SkuOption[] }[]>(seedOptions);
  const [fetching, setFetching] = useState(false);
  const timer = useRef<any>();

  useEffect(() => { setGroups(seedOptions); }, [seedOptions]);

  const doSearch = async (kw: string) => {
    setFetching(true);
    try {
      const res = await productApi.list({ q: kw, page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || [])
          .filter((s: any) => s.is_active)
          .map((s: any) => ({ label: `${s.spec_display || s.code}（¥${s.price}）`, value: s.id, sku: s })),
      })).filter((g: any) => g.options.length);
      setGroups(list.length ? list : seedOptions);
    } catch {
      setGroups(seedOptions);
    }
    setFetching(false);
  };

  const handleSearch = (kw: string) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => doSearch(kw), 300);
  };

  return (
    <Select
      showSearch
      allowClear
      placeholder={placeholder}
      value={value}
      options={groups}
      loading={fetching}
      filterOption={false}
      onSearch={handleSearch}
      onFocus={() => { if (groups.length === 0) doSearch(''); }}
      onChange={(v, opt: any) => onChange?.(v, opt)}
      style={{ width: '100%' }}
    />
  );
};

const DOC_STATUS_META: Record<string, { label: string; color: string }> = {
  DR: { label: '草稿', color: 'default' },
  IP: { label: '处理中', color: 'blue' },
  CO: { label: '已完成', color: 'green' },
  CL: { label: '已关闭', color: 'default' },
  VO: { label: '已作废', color: 'red' },
  RE: { label: '已冲销', color: 'magenta' },
  NA: { label: '未开始', color: 'default' },
};

export const DocStatusTag: React.FC<{ status: string; display?: string }> = ({ status, display }) => {
  const meta = DOC_STATUS_META[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

/** 仓库下拉数据 */
export const useWarehouses = () => {
  const [warehouses, setWarehouses] = useState<any[]>([]);
  useEffect(() => {
    warehouseApi.list().then((res) => setWarehouses(res.data?.results || [])).catch(() => {});
  }, []);
  return warehouses;
};

export const fmtMoney = (value: any) => {
  const n = Number(value);
  if (Number.isNaN(n)) return value ?? '-';
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};
