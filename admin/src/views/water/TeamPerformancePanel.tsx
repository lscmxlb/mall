import React, { useEffect, useState } from 'react';
import { Button, Card, Col, InputNumber, Row, Space, Statistic, Table, Tag, message } from 'antd';
import { apiClient } from '../../services/apiClient';
import { UserSelect } from './shared';

const TeamPerformancePanel: React.FC<{
  defaultDepth?: number;
  defaultUser?: number;
  compact?: boolean;
}> = ({ defaultDepth = 3, defaultUser, compact = false }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [userId, setUserId] = useState<number | undefined>(defaultUser);
  const [depth, setDepth] = useState(defaultDepth);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/distribution/team-performance/', { user: userId, depth });
      setData(res.data);
    } catch (error: any) {
      message.error(error?.message || '团队业绩加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <span>统计对象：</span>
        <UserSelect value={userId} onChange={setUserId} placeholder="留空为当前管理员" />
        <span>穿透层级：</span>
        <InputNumber min={1} max={5} value={depth} onChange={(v) => setDepth(v || 3)} />
        <Button type="primary" loading={loading} onClick={load}>查询业绩</Button>
      </Space>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        {compact ? (
          <>
            <Col span={6}><Card size="small"><Statistic title="团队总人数" value={data?.team_count || 0} suffix="人" /></Card></Col>
            <Col span={6}><Card size="small"><Statistic title="累计佣金" value={Number(data?.commission_total || 0)} precision={2} /></Card></Col>
            <Col span={6}><Card size="small"><Statistic title="本月佣金" value={Number(data?.commission_month || 0)} precision={2} /></Card></Col>
            <Col span={6}><Card size="small"><Statistic title="有订单成员" value={data?.order_member_count || 0} suffix="人" /></Card></Col>
          </>
        ) : (
          <>
            <Col span={4}><Card size="small"><Statistic title="直属成员" value={data?.direct_count || 0} suffix="人" /></Card></Col>
            <Col span={4}><Card size="small"><Statistic title="团队总人数" value={data?.team_count || 0} suffix="人" /></Card></Col>
            <Col span={5}><Card size="small"><Statistic title="团队累计佣金" value={Number(data?.commission_total || 0)} precision={2} /></Card></Col>
            <Col span={5}><Card size="small"><Statistic title="本月佣金" value={Number(data?.commission_month || 0)} precision={2} /></Card></Col>
            <Col span={4}><Card size="small"><Statistic title="有订单成员" value={data?.order_member_count || 0} suffix="人" /></Card></Col>
          </>
        )}
      </Row>
      <Table
        size="middle"
        rowKey="user_id"
        loading={loading}
        dataSource={data?.members || []}
        pagination={{ pageSize: 20 }}
        columns={[
          { title: '用户ID', dataIndex: 'user_id', width: 90 },
          { title: '账号', dataIndex: 'username', width: 160 },
          { title: '姓名', dataIndex: 'name', width: 140 },
          { title: '层级', dataIndex: 'level', width: 80 },
          { title: '累计佣金', dataIndex: 'commission_total', width: 120 },
          { title: '本月佣金', dataIndex: 'commission_month', width: 120 },
          {
            title: '有订单', dataIndex: 'has_order', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '是' : '否'}</Tag>,
          },
        ]}
      />
    </div>
  );
};

export default TeamPerformancePanel;