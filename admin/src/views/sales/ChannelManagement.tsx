import React from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { channelApi } from '../../services/m3Api';

const TYPE_OPTIONS = [
  { label: '线上商城', value: 'online' },
  { label: '线下门店', value: 'offline' },
  { label: '抖音', value: 'douyin' },
  { label: '微信', value: 'wechat' },
  { label: '小红书', value: 'xiaohongshu' },
  { label: '其他', value: 'other' },
];

const ChannelManagement: React.FC = () => (
  <CrudPage
    title="销售渠道"
    subtitle="营销战役按渠道归集；编码自动生成"
    api={channelApi}
    permissionPrefix="sales:channel"
    createLabel="新增渠道"
    columns={[
      { title: '编码', dataIndex: 'code', width: 140 },
      { title: '渠道名称', dataIndex: 'name' },
      { title: '类型', dataIndex: 'channel_type_display', width: 120 },
      {
        title: '状态', dataIndex: 'is_active', width: 100,
        render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
      },
      { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
    ]}
    fields={[
      { name: 'name', label: '渠道名称', required: true },
      {
        name: 'channel_type', label: '渠道类型', type: 'select',
        options: TYPE_OPTIONS, initialValue: 'online', required: true,
      },
      { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
      { name: 'note', label: '备注', type: 'textarea', rows: 2 },
    ]}
    filters={[{ name: 'channel_type', placeholder: '渠道类型', options: TYPE_OPTIONS }]}
  />
);

export default ChannelManagement;