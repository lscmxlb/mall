import React from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { paymentTermApi } from '../../services/m3Api';

const PaymentTermManagement: React.FC = () => (
  <CrudPage
    title="账期"
    subtitle="净到期天数 + 可选现金折扣；订单与发票引用"
    api={paymentTermApi}
    permissionPrefix="finance:payment_term"
    createLabel="新增账期"
    columns={[
      { title: '编码', dataIndex: 'code', width: 140 },
      { title: '名称', dataIndex: 'name' },
      { title: '净到期(天)', dataIndex: 'net_days', width: 120 },
      { title: '折扣天数', dataIndex: 'discount_days', width: 110 },
      { title: '现金折扣(%)', dataIndex: 'discount_percent', width: 130 },
      { title: '说明', dataIndex: 'description', render: (v: string) => v || '-' },
      {
        title: '状态', dataIndex: 'is_active', width: 100,
        render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
      },
    ]}
    fields={[
      { name: 'code', label: '编码', required: true, placeholder: '如 NET30' },
      { name: 'name', label: '名称', required: true, placeholder: '如 月结 30 天' },
      { name: 'net_days', label: '净到期天数', type: 'number', min: 0, initialValue: 0, required: true },
      { name: 'discount_days', label: '折扣天数', type: 'number', min: 0, initialValue: 0 },
      {
        name: 'discount_percent', label: '现金折扣(%)', type: 'number',
        min: 0, max: 100, precision: 4, initialValue: 0,
      },
      { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
      { name: 'description', label: '说明', type: 'textarea', rows: 2 },
    ]}
  />
);

export default PaymentTermManagement;