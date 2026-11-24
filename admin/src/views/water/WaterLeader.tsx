import React, { useState } from 'react';
import { Button, Card, Modal, Space, Table, Tabs, Tag } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { usePagedList } from './shared';
import ApplyAuditTab from './ApplyAuditTab';
import TeamPerformancePanel from './TeamPerformancePanel';

const LeadersTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [viewing, setViewing] = useState<any>(null);
  const list = usePagedList(
    (query) => apiClient.get('/distribution/leader-applies/', query),
    { status: 1 },
    reloadToken,
  );

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <span style={{ color: '#8c8c8c' }}>已开通团长共 {list.total} 人</span>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: '申请ID', dataIndex: 'id', width: 80 },
          { title: '团长账号', dataIndex: 'applicant_username', width: 150 },
          { title: '姓名', dataIndex: 'name', width: 110 },
          { title: '手机号', dataIndex: 'phone', width: 130 },
          { title: '区域', dataIndex: 'area', width: 150 },
          { title: '负责人', dataIndex: 'supervisor_username', width: 140 },
          { title: '网点ID', dataIndex: 'store', width: 90, render: (v: any) => v || '-' },
          {
            title: '来源', dataIndex: 'source', width: 110,
            render: (v: number) => <Tag color={v === 1 ? 'blue' : 'default'}>{v === 1 ? '分销页申请' : '团长端申请'}</Tag>,
          },
          { title: '开通时间', dataIndex: 'audit_time', width: 170, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 110,
            render: (_: any, row: any) => (
              <Button type="link" size="small" onClick={() => setViewing(row)}>查看业绩</Button>
            ),
          },
        ]}
      />
      <Modal
        title={`团长业绩 - ${viewing?.name || viewing?.applicant_username || ''}`}
        open={!!viewing}
        footer={null}
        width={1000}
        onCancel={() => setViewing(null)}
        destroyOnClose
      >
        {viewing && <TeamPerformancePanel defaultUser={viewing.applicant} compact />}
      </Modal>
    </div>
  );
};

const WaterLeader: React.FC = () => (
  <Card title="团长端" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'leaders', label: '团长列表', children: <LeadersTab /> },
        { key: 'leader-apply', label: '团长申请审核', children: <ApplyAuditTab kind="leader" /> },
        { key: 'store-apply', label: '网点申请审核', children: <ApplyAuditTab kind="group" /> },
      ]}
    />
  </Card>
);

export default WaterLeader;