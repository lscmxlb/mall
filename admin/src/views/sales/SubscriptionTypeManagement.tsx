import React, { useEffect, useState } from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { money } from '../../components/m3/common';
import { slaApi, subscriptionTypeApi } from '../../services/m3Api';

const PERIOD_OPTIONS = [
  { label: '天', value: 'day' },
  { label: '周', value: 'week' },
  { label: '月', value: 'month' },
  { label: '年', value: 'year' },
];

const BASIS_OPTIONS = [
  { label: '按周期计费', value: 'period' },
  { label: '按交付计费', value: 'delivery' },
];

const SubscriptionTypeManagement: React.FC = () => {
  const [slaOptions, setSlaOptions] = useState<{ label: string; value: number }[]>([]);

  useEffect(() => {
    slaApi.list({ page_size: 200, is_active: 'true' })
      .then((res: any) => {
        setSlaOptions((res.data?.results || []).map((row: any) => ({
          label: row.name, value: row.id,
        })));
      })
      .catch(() => {});
  }, []);

  return (
    <CrudPage
      title="订阅类型"
      subtitle="商品 + 计费周期 + 单价 + 计费依据/SLA；订阅时快照价格与税率"
      api={subscriptionTypeApi}
      permissionPrefix="sales:subscription_type"
      createLabel="新增订阅类型"
      transformEdit={(record) => ({
        name: record.name,
        product_id: record.product,
        billing_basis: record.billing_basis || 'period',
        sla_id: record.sla || undefined,
        period_unit: record.period_unit,
        period_count: record.period_count,
        price: Number(record.price || 0),
        tax_rate: Number(record.tax_rate || 0),
        auto_renew: record.auto_renew,
        is_active: record.is_active,
        note: record.note,
      })}
      transformSubmit={(values) => ({ ...values, sla_id: values.sla_id ?? null })}
      columns={[
        { title: '名称', dataIndex: 'name' },
        { title: '商品', dataIndex: 'product_name', render: (v: string) => v || '-' },
        {
          title: '计费依据', dataIndex: 'billing_basis', width: 110,
          render: (v: string) => (v === 'delivery' ? '按交付' : '按周期'),
        },
        { title: '默认 SLA', dataIndex: 'sla_name', width: 140, render: (v: string) => v || '-' },
        {
          title: '计费周期', key: 'period',
          render: (_: any, r: any) => `每 ${r.period_count} ${r.period_unit_display || ''}`,
        },
        { title: '单价', dataIndex: 'price', width: 120, render: (v: any) => money(v) },
        { title: '税率', dataIndex: 'tax_rate', width: 100, render: (v: any) => `${Number(v || 0) * 100}%` },
        {
          title: '自动续费', dataIndex: 'auto_renew', width: 100,
          render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '是' : '否'}</Tag>,
        },
        {
          title: '状态', dataIndex: 'is_active', width: 100,
          render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
        },
      ]}
      fields={[
        { name: 'name', label: '名称', required: true },
        { name: 'product_id', label: '商品', type: 'product', required: true },
        {
          name: 'billing_basis', label: '计费依据', type: 'select',
          options: BASIS_OPTIONS, initialValue: 'period', required: true,
          help: '按周期：到期即开票；按交付：先登记交付记录，再按交付量开票',
        },
        {
          name: 'sla_id', label: '默认服务级别', type: 'select',
          options: slaOptions, placeholder: '不承诺 SLA',
        },
        {
          name: 'period_unit', label: '周期单位', type: 'select',
          options: PERIOD_OPTIONS, initialValue: 'month', required: true,
        },
        { name: 'period_count', label: '周期数量', type: 'number', min: 1, initialValue: 1, precision: 0, required: true },
        { name: 'price', label: '单价', type: 'number', min: 0, precision: 2, initialValue: 0, required: true },
        { name: 'tax_rate', label: '税率（小数，如 0.13）', type: 'number', min: 0, max: 1, precision: 4, initialValue: 0 },
        { name: 'auto_renew', label: '自动续费', type: 'switch', initialValue: true },
        { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
        { name: 'note', label: '备注', type: 'textarea', rows: 2 },
      ]}
      filters={[{ name: 'period_unit', placeholder: '周期单位', options: PERIOD_OPTIONS }]}
    />
  );
};

export default SubscriptionTypeManagement;
