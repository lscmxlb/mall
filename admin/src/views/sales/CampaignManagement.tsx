import React, { useEffect, useState } from 'react';
import CrudPage from '../../components/m3/CrudPage';
import { StatusTag, money } from '../../components/m3/common';
import { campaignApi, channelApi } from '../../services/m3Api';

const STATUS_OPTIONS = [
  { label: '计划中', value: 'planned' },
  { label: '进行中', value: 'active' },
  { label: '已结束', value: 'finished' },
  { label: '已取消', value: 'cancelled' },
];

const CampaignManagement: React.FC = () => {
  const [channelOptions, setChannelOptions] = useState<{ label: string; value: number }[]>([]);

  useEffect(() => {
    channelApi.list({ page_size: 200, is_active: 'true' })
      .then((res: any) => setChannelOptions(
        (res.data?.results || []).map((c: any) => ({ label: c.name, value: c.id })),
      ))
      .catch(() => {});
  }, []);

  return (
    <CrudPage
      title="营销战役"
      subtitle="渠道 + 起止日期 + 预算/实际费用，按组织与部门做数据范围"
      api={campaignApi}
      permissionPrefix="sales:campaign"
      createLabel="新增战役"
      transformEdit={(record) => ({
        name: record.name,
        channel_id: record.channel,
        status: record.status,
        start_date: record.start_date,
        end_date: record.end_date,
        budget: Number(record.budget || 0),
        actual_cost: Number(record.actual_cost || 0),
        description: record.description,
        note: record.note,
      })}
      columns={[
        { title: '编号', dataIndex: 'code', width: 140 },
        { title: '战役名称', dataIndex: 'name' },
        { title: '渠道', dataIndex: 'channel_name', width: 120, render: (v: string) => v || '-' },
        {
          title: '状态', dataIndex: 'status', width: 100,
          render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
        },
        { title: '起止日期', key: 'dates', width: 200, render: (_: any, r: any) => `${r.start_date || '-'} ~ ${r.end_date || '-'}` },
        { title: '预算', dataIndex: 'budget', width: 120, render: (v: any) => money(v) },
        { title: '实际费用', dataIndex: 'actual_cost', width: 120, render: (v: any) => money(v) },
        { title: '创建人', dataIndex: 'created_by_name', width: 110, render: (v: string) => v || '-' },
      ]}
      fields={[
        { name: 'name', label: '战役名称', required: true },
        { name: 'channel_id', label: '渠道', type: 'select', options: channelOptions },
        { name: 'status', label: '状态', type: 'select', options: STATUS_OPTIONS, initialValue: 'planned' },
        { name: 'start_date', label: '开始日期', type: 'date' },
        { name: 'end_date', label: '结束日期', type: 'date' },
        { name: 'budget', label: '预算', type: 'number', min: 0, precision: 2, initialValue: 0 },
        { name: 'actual_cost', label: '实际费用', type: 'number', min: 0, precision: 2, initialValue: 0 },
        { name: 'description', label: '说明', type: 'textarea', rows: 2 },
        { name: 'note', label: '备注', type: 'textarea', rows: 2 },
      ]}
      filters={[{ name: 'status', placeholder: '状态', options: STATUS_OPTIONS }]}
    />
  );
};

export default CampaignManagement;