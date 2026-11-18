import React from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { slaApi } from '../../services/m3Api';

const COVERAGE_OPTIONS = [
  { label: '工作时间', value: 'business' },
  { label: '7×24', value: 'full_24x7' },
];

const ServiceLevelPlanManagement: React.FC = () => (
  <CrudPage
    title="服务级别协议 (SLA)"
    subtitle="响应/解决时限、可用率承诺与违约赔付比例；交付记录按此判定，赔付在下一次计费时抵扣"
    api={slaApi}
    permissionPrefix="sales:sla"
    createLabel="新增 SLA"
    transformEdit={(record) => ({
      name: record.name,
      coverage: record.coverage,
      response_hours: Number(record.response_hours || 0),
      resolve_hours: Number(record.resolve_hours || 0),
      uptime_percent: Number(record.uptime_percent || 0),
      credit_percent: Number(record.credit_percent || 0),
      is_active: record.is_active,
      note: record.note,
    })}
    columns={[
      { title: '编码', dataIndex: 'code', width: 110 },
      { title: '名称', dataIndex: 'name' },
      { title: '服务时段', dataIndex: 'coverage_display', width: 110 },
      {
        title: '响应/解决', key: 'hours', width: 130,
        render: (_: any, r: any) => `${Number(r.response_hours)}h / ${Number(r.resolve_hours)}h`,
      },
      {
        title: '可用率', dataIndex: 'uptime_percent', width: 100,
        render: (v: any) => (Number(v) > 0 ? `${Number(v)}%` : '-'),
      },
      {
        title: '违约赔付', dataIndex: 'credit_percent', width: 110,
        render: (v: any) => (Number(v) > 0 ? `${Number(v)}%` : '仅留痕'),
      },
      {
        title: '状态', dataIndex: 'is_active', width: 90,
        render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
      },
      { title: '备注', dataIndex: 'note' },
    ]}
    fields={[
      { name: 'name', label: 'SLA 名称', required: true },
      {
        name: 'coverage', label: '服务时段', type: 'select',
        options: COVERAGE_OPTIONS, initialValue: 'business', required: true,
      },
      {
        name: 'response_hours', label: '响应时限(小时)', type: 'number',
        min: 0, precision: 2, initialValue: 0, help: '0 表示不承诺响应时限',
      },
      {
        name: 'resolve_hours', label: '解决时限(小时)', type: 'number',
        min: 0, precision: 2, initialValue: 0, help: '0 表示不承诺解决时限',
      },
      {
        name: 'uptime_percent', label: '可用率承诺(%)', type: 'number',
        min: 0, max: 100, precision: 2, initialValue: 0, help: '0 表示不承诺可用率',
      },
      {
        name: 'credit_percent', label: '违约赔付比例(%)', type: 'number',
        min: 0, max: 100, precision: 2, initialValue: 0,
        help: '按周期金额比例赔付，0 表示只留痕不赔付',
      },
      { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
      { name: 'note', label: '备注', type: 'textarea', rows: 2 },
    ]}
    filters={[{ name: 'is_active', placeholder: '状态', options: [{ label: '启用', value: 'true' }, { label: '停用', value: 'false' }] }]}
  />
);

export default ServiceLevelPlanManagement;
