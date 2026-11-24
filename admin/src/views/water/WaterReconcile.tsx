import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Row, Space, Statistic, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';

const WaterReconcile: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    apiClient.get('/water/reconcile/')
      .then((res) => {
        if (alive) setData(res.data);
      })
      .catch((error: any) => {
        if (alive) message.error(error?.message || '对账数据加载失败');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => { alive = false; };
  }, [reloadToken]);

  const summary = data?.summary || {};
  const mismatches: any[] = data?.mismatches || [];

  return (
    <Card
      title="桶数对账"
      extra={(
        <Space>
          {data?.generated_at && (
            <span style={{ color: '#8c8c8c' }}>生成时间：{data.generated_at}</span>
          )}
          <Button
            icon={<ReloadOutlined />}
            loading={loading}
            onClick={() => setReloadToken((v) => v + 1)}
          >
            重新对账
          </Button>
        </Space>
      )}
    >
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col span={4}><Card size="small"><Statistic title="水票账户" value={summary.account_count} suffix="个" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="水票剩余桶" value={summary.ticket_remaining_buckets} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="客户持有物理桶" value={summary.customer_held_buckets} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="押桶剩余" value={summary.deposit_remaining_buckets} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="在库满桶" value={summary.store_stock} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="在库空桶" value={summary.store_empty} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="车辆满桶" value={summary.vehicle_stock} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="车辆空桶" value={summary.vehicle_empty} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="待补押桶" value={summary.pending_debt_buckets} suffix="桶" /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="待补押金额" value={Number(summary.pending_debt_amount || 0)} precision={2} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="账实差异单数" value={summary.ticket_mismatch_count} /></Card></Col>
        <Col span={4}><Card size="small"><Statistic title="客户押桶差异" value={summary.customer_deposit_diff} suffix="桶" /></Card></Col>
      </Row>

      {mismatches.length > 0 ? (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message={`发现 ${mismatches.length} 个水票账户账面余额与流水累计不一致`}
        />
      ) : (
        <Alert
          type="success"
          showIcon
          style={{ marginBottom: 16 }}
          message="全部水票账户账面余额与流水累计一致"
        />
      )}

      <Tabs
        items={[
          {
            key: 'mismatch',
            label: `差异明细 (${mismatches.length})`,
            children: (
              <Table
                size="small"
                rowKey="account_id"
                dataSource={mismatches}
                pagination={{ pageSize: 20 }}
                columns={[
                  { title: '账户ID', dataIndex: 'account_id', width: 90 },
                  { title: '客户', dataIndex: 'user_name', width: 160 },
                  { title: '商品', dataIndex: 'product_name', width: 140 },
                  {
                    title: '账面 总/已用/剩余',
                    width: 160,
                    render: (_: any, row: any) => (
                      `${row.actual?.total_buckets ?? 0} / ${row.actual?.used_buckets ?? 0} / ${row.actual?.remaining_buckets ?? 0}`
                    ),
                  },
                  {
                    title: '流水 总/已用/剩余',
                    width: 160,
                    render: (_: any, row: any) => (
                      `${row.expected?.total_buckets ?? 0} / ${row.expected?.used_buckets ?? 0} / ${row.expected?.remaining_buckets ?? 0}`
                    ),
                  },
                  {
                    title: '剩余差异',
                    width: 100,
                    render: (_: any, row: any) => {
                      const diff = row.diff?.remaining_buckets ?? 0;
                      return <Tag color={diff === 0 ? 'green' : 'red'}>{diff}</Tag>;
                    },
                  },
                  { title: '流水条数', dataIndex: 'log_count', width: 100 },
                ]}
              />
            ),
          },
          {
            key: 'state',
            label: '按物理状态',
            children: (
              <Table
                size="small"
                rowKey="state"
                dataSource={data?.by_state || []}
                pagination={false}
                columns={[
                  { title: '状态', dataIndex: 'label', width: 160 },
                  { title: '数量', dataIndex: 'count', width: 120 },
                ]}
              />
            ),
          },
          {
            key: 'holder',
            label: '按持有人',
            children: (
              <Table
                size="small"
                rowKey="holder_type"
                dataSource={data?.by_holder || []}
                pagination={false}
                columns={[
                  { title: '持有人', dataIndex: 'label', width: 160 },
                  { title: '数量', dataIndex: 'count', width: 120 },
                ]}
              />
            ),
          },
          {
            key: 'vehicles',
            label: '车辆库存',
            children: (
              <Table
                size="small"
                rowKey={(row: any) => String(row.vehicle_id ?? row.id ?? row.plate_no)}
                dataSource={data?.vehicles || []}
                pagination={false}
                columns={[
                  { title: '车牌', dataIndex: 'vehicle_plate', width: 140 },
                  { title: '商品', dataIndex: 'product_name', width: 160 },
                  { title: '满桶', dataIndex: 'current_stock', width: 100 },
                  { title: '空桶', dataIndex: 'empty_current', width: 100 },
                ]}
              />
            ),
          },
          {
            key: 'summary',
            label: '对账口径',
            children: (
              <Descriptions column={2} bordered size="small">
                <Descriptions.Item label="水票剩余桶数">{summary.ticket_remaining_buckets}</Descriptions.Item>
                <Descriptions.Item label="客户持有物理桶">{summary.customer_held_buckets}</Descriptions.Item>
                <Descriptions.Item label="押金已收桶数">{summary.deposit_paid_buckets}</Descriptions.Item>
                <Descriptions.Item label="押金已退桶数">{summary.deposit_refunded_buckets}</Descriptions.Item>
                <Descriptions.Item label="押金剩余桶数">{summary.deposit_remaining_buckets}</Descriptions.Item>
                <Descriptions.Item label="待补押桶数">{summary.pending_debt_buckets}</Descriptions.Item>
                <Descriptions.Item label="客户押桶差异">{summary.customer_deposit_diff}</Descriptions.Item>
                <Descriptions.Item label="生成时间">{data?.generated_at || '-'}</Descriptions.Item>
              </Descriptions>
            ),
          },
        ]}
      />
    </Card>
  );
};

export default WaterReconcile;