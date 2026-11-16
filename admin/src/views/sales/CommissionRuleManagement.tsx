import React from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { commissionRuleApi } from '../../services/m3Api';

const BASIS_OPTIONS = [
  { label: '回款额', value: 'collection' },
  { label: '开票额', value: 'invoice' },
];

const CommissionRuleManagement: React.FC = () => (
  <CrudPage
    title="佣金规则"
    subtitle="匹配优先级：销售员+品类 > 销售员 > 品类 > 全局默认；同级按优先级降序"
    api={commissionRuleApi}
    permissionPrefix="sales:commission_rule"
    createLabel="新增规则"
    transformEdit={(record) => ({
      name: record.name,
      salesperson_id: record.salesperson,
      category_id: record.category,
      basis: record.basis,
      rate: Number(record.rate || 0),
      priority: record.priority,
      effective_from: record.effective_from,
      effective_to: record.effective_to,
      is_active: record.is_active,
      note: record.note,
    })}
    columns={[
      { title: '规则名称', dataIndex: 'name' },
      { title: '销售员', dataIndex: 'salesperson_name', width: 120, render: (v: string) => v || '全部' },
      { title: '品类', dataIndex: 'category_name', width: 120, render: (v: string) => v || '全部' },
      { title: '基数', dataIndex: 'basis_display', width: 90 },
      { title: '比例(%)', dataIndex: 'rate', width: 100 },
      { title: '优先级', dataIndex: 'priority', width: 90 },
      {
        title: '有效期', key: 'dates', width: 200,
        render: (_: any, r: any) => `${r.effective_from || '-'} ~ ${r.effective_to || '-'}`,
      },
      {
        title: '状态', dataIndex: 'is_active', width: 90,
        render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
      },
    ]}
    fields={[
      { name: 'name', label: '规则名称', required: true },
      { name: 'salesperson_id', label: '销售员（留空=全部）', type: 'user' },
      { name: 'category_id', label: '品类（留空=全部）', type: 'category' },
      { name: 'basis', label: '计提基数', type: 'select', options: BASIS_OPTIONS, initialValue: 'collection', required: true },
      { name: 'rate', label: '佣金比例(%)', type: 'number', min: 0, max: 100, precision: 4, initialValue: 0, required: true },
      { name: 'priority', label: '优先级', type: 'number', min: 0, precision: 0, initialValue: 0 },
      { name: 'effective_from', label: '生效日期', type: 'date' },
      { name: 'effective_to', label: '失效日期', type: 'date' },
      { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
      { name: 'note', label: '备注', type: 'textarea', rows: 2 },
    ]}
    filters={[{ name: 'basis', placeholder: '计提基数', options: BASIS_OPTIONS }]}
  />
);

export default CommissionRuleManagement;