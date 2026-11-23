import React, { useEffect, useRef, useState } from 'react';
import { Select } from 'antd';
import { apiClient } from '../../services/apiClient';

export type WaterUser = {
  id: number;
  username: string;
  name?: string;
  phone?: string;
};

export const unwrapList = (res: any): { rows: any[]; total: number } => {
  const body = res?.data;
  if (Array.isArray(body)) return { rows: body, total: body.length };
  return { rows: body?.results || [], total: body?.count ?? (body?.results || []).length };
};

export const usePagedList = (
  loader: (params: Record<string, any>) => Promise<any>,
  params: Record<string, any>,
  reloadToken = 0,
) => {
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [nonce, setNonce] = useState(0);
  const paramsKey = JSON.stringify(params);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    setPage(1);
  }, [paramsKey, reloadToken]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    loaderRef.current({ ...params, page })
      .then((res) => {
        if (!alive) return;
        const data = unwrapList(res);
        setRows(data.rows);
        setTotal(data.total);
      })
      .catch(() => {
        if (alive) {
          setRows([]);
          setTotal(0);
        }
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramsKey, page, reloadToken, nonce]);

  return {
    rows,
    total,
    page,
    setPage,
    loading,
    refresh: () => setNonce((value) => value + 1),
  };
};

export const UserSelect: React.FC<{
  value?: number;
  onChange?: (value: number | undefined) => void;
  placeholder?: string;
  allowClear?: boolean;
  style?: React.CSSProperties;
}> = ({ value, onChange, placeholder = '选择用户', allowClear = true, style }) => {
  const [users, setUsers] = useState<WaterUser[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiClient.get('/users/')
      .then((res) => {
        const data = res.data;
        setUsers(Array.isArray(data) ? data : data?.results || []);
      })
      .catch(() => setUsers([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <Select
      showSearch
      allowClear={allowClear}
      loading={loading}
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      style={style || { width: 220 }}
      optionFilterProp="label"
      options={users.map((user) => ({
        value: user.id,
        label: `${user.username}${user.name ? `（${user.name}）` : ''}${user.phone ? ` ${user.phone}` : ''}`,
      }))}
    />
  );
};

export const amountText = (value: any) => `¥${Number(value || 0).toFixed(2)}`;

export const useOptions = (url: string) => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    apiClient.get(url, { page_size: 100 })
      .then((res) => {
        const body = res.data;
        setOptions(Array.isArray(body) ? body : body?.results || []);
      })
      .catch(() => setOptions([]));
  }, [url]);
  return options;
};