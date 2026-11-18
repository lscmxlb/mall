// M3 前端共享选择器与格式化工具
import React, { useEffect, useState } from 'react';
import { Select, Tag } from 'antd';
import {
  categoryApi, currencyApi, partnerApi, userApi,
} from '../../services/api';
import { pricingApi, paymentTermApi, posApi } from '../../services/m3Api';

export const money = (value: any) => {
  const n = Number(value);
  if (Number.isNaN(n)) return value ?? '-';
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};

export const STATUS_COLORS: Record<string, string> = {
  draft: 'default',
  submitted: 'blue',
  approved: 'cyan',
  converted: 'green',
  cancelled: 'red',
  sent: 'processing',
  accepted: 'cyan',
  awarded: 'cyan',
  confirmed: 'processing',
  partial_delivered: 'warning',
  delivered: 'success',
  invoiced: 'purple',
  closed: 'default',
  planned: 'default',
  blocked: 'error',
  skipped: 'warning',
  active: 'success',
  finished: 'cyan',
  calculated: 'processing',
  posted: 'success',
  paused: 'warning',
  expired: 'default',
  open: 'success',
  completed: 'green',
  voided: 'red',
  pending: 'warning',
  price_diff: 'orange',
  qty_diff: 'orange',
  both: 'red',
  matched: 'green',
};

export const StatusTag: React.FC<{ status?: string; display?: string }> = ({ status = '', display }) => (
  <Tag color={STATUS_COLORS[status] || 'default'}>{display || status || '-'}</Tag>
);

// ---------------------------------------------------------------------------
// 通用选项 hooks
// ---------------------------------------------------------------------------

export const usePartners = (type?: 'customer' | 'supplier' | 'both') => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    const params: Record<string, any> = { page_size: 200 };
    if (type) params.type = type;
    partnerApi.list(params)
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, [type]);
  return options;
};

export const useUsers = () => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    userApi.list({ page_size: 200 })
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, []);
  return options;
};

export const useCategories = () => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    categoryApi.listFlat()
      .then((res: any) => {
        const list = res?.data?.results || res?.data || res?.results || [];
        setOptions(Array.isArray(list) ? list : []);
      })
      .catch(() => {});
  }, []);
  return options;
};

export const useCurrencies = () => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    currencyApi.list({ is_active: 'true' })
      .then((res: any) => setOptions(res.data?.results || res.data || []))
      .catch(() => {});
  }, []);
  return options;
};

export const usePriceLists = (listType?: 'sales' | 'purchase') => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    const params: Record<string, any> = { page_size: 200 };
    if (listType) params.list_type = listType;
    pricingApi.lists(params)
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, [listType]);
  return options;
};

export const usePaymentTerms = () => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    paymentTermApi.list({ page_size: 200 })
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, []);
  return options;
};

export const useTerminals = () => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    posApi.terminals({ page_size: 200, is_active: 'true' })
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, []);
  return options;
};

// ---------------------------------------------------------------------------
// 选择器
// ---------------------------------------------------------------------------

export const PartnerSelect: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
  type?: 'customer' | 'supplier' | 'both';
  placeholder?: string;
  disabled?: boolean;
}> = ({ value, onChange, type = 'customer', placeholder, disabled }) => {
  const options = usePartners(type);
  return (
    <Select
      showSearch
      allowClear
      disabled={disabled}
      placeholder={placeholder || (type === 'supplier' ? '选择供应商' : '选择客户')}
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((p) => ({ label: `${p.name}（${p.code}）`, value: p.id }))}
      style={{ width: '100%' }}
    />
  );
};

export const UserSelect: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
  placeholder?: string;
  allowClear?: boolean;
}> = ({ value, onChange, placeholder = '选择用户', allowClear = true }) => {
  const options = useUsers();
  return (
    <Select
      showSearch
      allowClear={allowClear}
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((u) => ({
        label: `${u.first_name || u.last_name ? `${u.last_name || ''}${u.first_name || ''}` : u.username}（${u.username}）`,
        value: u.id,
      }))}
      style={{ width: '100%' }}
    />
  );
};

export const CategorySelect: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
  placeholder?: string;
}> = ({ value, onChange, placeholder = '选择品类' }) => {
  const options = useCategories();
  return (
    <Select
      showSearch
      allowClear
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((c: any) => ({ label: c.name, value: c.id }))}
      style={{ width: '100%' }}
    />
  );
};

export const CurrencySelect: React.FC<{
  value?: number;
  onChange?: (v: number, option?: any) => void;
  placeholder?: string;
}> = ({ value, onChange, placeholder = '选择币种' }) => {
  const options = useCurrencies();
  return (
    <Select
      showSearch
      allowClear
      placeholder={placeholder}
      value={value}
      onChange={(v, opt) => onChange?.(v, opt)}
      optionFilterProp="label"
      options={options.map((c: any) => ({ label: `${c.code} ${c.name || ''}`, value: c.id }))}
      style={{ width: '100%' }}
    />
  );
};

export const PriceListSelect: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
  listType?: 'sales' | 'purchase';
  placeholder?: string;
}> = ({ value, onChange, listType = 'sales', placeholder = '选择价目表' }) => {
  const options = usePriceLists(listType);
  return (
    <Select
      showSearch
      allowClear
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((p: any) => ({ label: `${p.name}（${p.code}）`, value: p.id }))}
      style={{ width: '100%' }}
    />
  );
};

export const PaymentTermSelect: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
}> = ({ value, onChange }) => {
  const options = usePaymentTerms();
  return (
    <Select
      showSearch
      allowClear
      placeholder="选择账期"
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((t: any) => ({ label: t.label || `${t.name}（${t.code}）`, value: t.id }))}
      style={{ width: '100%' }}
    />
  );
};

export const TerminalSelect: React.FC<{
  value?: number;
  onChange?: (v: number, option?: any) => void;
}> = ({ value, onChange }) => {
  const options = useTerminals();
  return (
    <Select
      showSearch
      placeholder="选择收银终端"
      value={value}
      onChange={(v, opt) => onChange?.(v, opt)}
      optionFilterProp="label"
      options={options.map((t: any) => ({ label: `${t.name}（${t.code}）`, value: t.id }))}
      style={{ width: '100%' }}
    />
  );
};