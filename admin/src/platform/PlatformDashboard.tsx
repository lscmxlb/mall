import React, { useEffect, useState } from 'react';
import { Card, Col, Row, Statistic, Table, Tag, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { consoleApi, type TenantBrief } from '../services/consoleApi';

interface DashboardStats {
  tenants: { total: number; active: number; provisioning: number; suspended: number; archived: number };
  domains: number;
  modules: number;
  subscriptions: { total: number; active: number; amount_sum: number };
  recent_tenants: TenantBrief[];
}

const STATUS_COLORS: Record<string, string> = {
  active: 'green',
  provisioning: 'blue',
  suspended: 'orange',
  archived: 'red',
};

const columns: ColumnsType<TenantBrief> = [
  { title: '编码', dataIndex: 'code', width: 120 },
  { title: '名称', dataIndex: 'name' },
  {
    title: '状态',
    dataIndex: 'status_label',
    width: 100,
    render: (label: string, record) => <Tag color={STATUS_COLORS[record.status]}>{label}</Tag>,
  },
  {
    title: '域名',
    dataIndex: 'domains',
    render: (domains: string[]) => (domains.length ? domains.join('、') : '-'),
  },
  { title: '创建时间', dataIndex: 'created_at', width: 170 },
];

const PlatformDashboard: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    consoleApi
      .dashboard()
      .then(setStats)
      .catch((err) => message.error(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <Row gutter={[16, 16]}>
        <Col span={6}>
          <Card loading={loading}>
            <Statistic title="租户总数" value={stats?.tenants.total ?? 0} />
            <div style={{ marginTop: 8 }}>
              <Tag color="green">正常 {stats?.tenants.active ?? 0}</Tag>
              <Tag color="blue">开通中 {stats?.tenants.provisioning ?? 0}</Tag>
            </div>
          </Card>
        </Col>
        <Col span={6}>
          <Card loading={loading}>
            <Statistic title="停服 / 归档" value={(stats?.tenants.suspended ?? 0) + (stats?.tenants.archived ?? 0)} />
            <div style={{ marginTop: 8 }}>
              <Tag color="orange">停服 {stats?.tenants.suspended ?? 0}</Tag>
              <Tag color="red">归档 {stats?.tenants.archived ?? 0}</Tag>
            </div>
          </Card>
        </Col>
        <Col span={6}>
          <Card loading={loading}>
            <Statistic title="绑定域名" value={stats?.domains ?? 0} />
            <div style={{ marginTop: 8, color: '#8c8c8c' }}>注册模块 {stats?.modules ?? 0} 个</div>
          </Card>
        </Col>
        <Col span={6}>
          <Card loading={loading}>
            <Statistic title="生效订阅金额" value={stats?.subscriptions.amount_sum ?? 0} precision={2} prefix="￥" />
            <div style={{ marginTop: 8, color: '#8c8c8c' }}>
              订阅 {stats?.subscriptions.active ?? 0} / {stats?.subscriptions.total ?? 0} 生效
            </div>
          </Card>
        </Col>
      </Row>
      <Card title="最近开通" style={{ marginTop: 16 }} loading={loading}>
        <Table
          rowKey="code"
          size="small"
          pagination={false}
          columns={columns}
          dataSource={stats?.recent_tenants || []}
        />
      </Card>
    </div>
  );
};

export default PlatformDashboard;
