import React, { useEffect, useState } from 'react';
import {
  Button, Card, Col, DatePicker, Row, Space, Statistic, Table, Tabs, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import { apiClient } from '../../services/apiClient';
import { amountText } from './shared';

const { RangePicker } = DatePicker;

const WaterReports: React.FC = () => {
  const [range, setRange] = useState<[Dayjs, Dayjs]>([dayjs().startOf('month'), dayjs()]);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    apiClient.get('/water/reports/overview/', {
      start: range[0].format('YYYY-MM-DD'),
      end: range[1].format('YYYY-MM-DD'),
    })
      .then((res) => {
        if (alive) setData(res.data);
      })
      .catch((error: any) => {
        if (alive) message.error(error?.message || '报表加载失败');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => { alive = false; };
  }, [range, reloadToken]);

  const tickets = data?.tickets || {};
  const deposits = data?.deposits || {};
  const deliveries = data?.deliveries || {};
  const buckets = data?.buckets || {};

  return (
    <Card
      title="水业务运营报表"
      bodyStyle={{ paddingTop: 16 }}
      extra={(
        <Space>
          <RangePicker
            value={range}
            allowClear={false}
            onChange={(values) => {
              if (values && values[0] && values[1]) setRange([values[0], values[1]]);
            }}
          />
          <Button
            icon={<ReloadOutlined />}
            loading={loading}
            onClick={() => setReloadToken((v) => v + 1)}
          >
            刷新
          </Button>
        </Space>
      )}
    >
      <div style={{ color: '#8c8c8c', marginBottom: 16 }}>
        统计区间：{data?.range?.start || range[0].format('YYYY-MM-DD')} ~ {data?.range?.end || range[1].format('YYYY-MM-DD')}
      </div>

      <Tabs
        items={[
          {
            key: 'tickets',
            label: '水票',
            children: (
              <Row gutter={[16, 16]}>
                <Col span={4}><Card size="small"><Statistic title="发放桶数" value={tickets.issued} suffix="桶" /></Card></Col>
                <Col span={4}><Card size="small"><Statistic title="核销桶数" value={tickets.redeemed} suffix="桶" /></Card></Col>
                <Col span={4}><Card size="small"><Statistic title="退款扣回" value={tickets.refunded} suffix="桶" /></Card></Col>
                <Col span={4}><Card size="small"><Statistic title="后台调整" value={tickets.adjusted} suffix="桶" /></Card></Col>
                <Col span={4}><Card size="small"><Statistic title="账户数" value={tickets.account_count} suffix="个" /></Card></Col>
                <Col span={4}><Card size="small"><Statistic title="即将到期(7天)" value={tickets.expiring_soon} suffix="个" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="水票总桶数" value={tickets.total_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="已使用" value={tickets.used_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="当前剩余" value={tickets.remaining_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="已过期账户" value={tickets.expired_accounts} suffix="个" /></Card></Col>
              </Row>
            ),
          },
          {
            key: 'deposits',
            label: '押金',
            children: (
              <Row gutter={[16, 16]}>
                <Col span={6}><Card size="small"><Statistic title="本期收押桶数" value={deposits.paid_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="本期收押金额" value={Number(deposits.paid_amount || 0)} prefix="¥" precision={2} /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="本期退桶数" value={deposits.refunded_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="本期退款金额" value={Number(deposits.refunded_amount || 0)} prefix="¥" precision={2} /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="押桶剩余" value={deposits.remaining_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="待补押桶" value={deposits.pending_debt_buckets} suffix="桶" /></Card></Col>
                <Col span={6}><Card size="small"><Statistic title="待补押金额" value={Number(deposits.pending_debt_amount || 0)} prefix="¥" precision={2} /></Card></Col>
              </Row>
            ),
          },
          {
            key: 'deliveries',
            label: '配送',
            children: (
              <>
                <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
                  <Col span={4}><Card size="small"><Statistic title="配送单数" value={deliveries.order_count} /></Card></Col>
                  <Col span={4}><Card size="small"><Statistic title="配送桶数" value={deliveries.buckets} suffix="桶" /></Card></Col>
                  <Col span={4}><Card size="small"><Statistic title="已核销单数" value={deliveries.verified_count} /></Card></Col>
                  <Col span={4}><Card size="small"><Statistic title="配送费" value={Number(deliveries.delivery_fee || 0)} prefix="¥" precision={2} /></Card></Col>
                  <Col span={4}><Card size="small"><Statistic title="楼层费" value={Number(deliveries.floor_fee || 0)} prefix="¥" precision={2} /></Card></Col>
                  <Col span={4}><Card size="small"><Statistic title="配送单总额" value={Number(deliveries.total_amount || 0)} prefix="¥" precision={2} /></Card></Col>
                </Row>
                <Tabs
                  items={[
                    {
                      key: 'status',
                      label: '按状态',
                      children: (
                        <Table
                          size="small"
                          rowKey="status"
                          dataSource={deliveries.by_status || []}
                          pagination={false}
                          columns={[
                            { title: '状态', dataIndex: 'label', width: 140 },
                            { title: '单数', dataIndex: 'count', width: 100 },
                            { title: '桶数', dataIndex: 'buckets', width: 100 },
                          ]}
                        />
                      ),
                    },
                    {
                      key: 'type',
                      label: '按配送方式',
                      children: (
                        <Table
                          size="small"
                          rowKey="delivery_type"
                          dataSource={deliveries.by_type || []}
                          pagination={false}
                          columns={[
                            { title: '配送方式', dataIndex: 'label', width: 140 },
                            { title: '单数', dataIndex: 'count', width: 100 },
                            { title: '桶数', dataIndex: 'buckets', width: 100 },
                          ]}
                        />
                      ),
                    },
                    {
                      key: 'products',
                      label: 'Top 商品',
                      children: (
                        <Table
                          size="small"
                          rowKey={(row: any) => `${row.product_id}-${row.product_name}`}
                          dataSource={deliveries.top_products || []}
                          pagination={false}
                          columns={[
                            { title: '商品', dataIndex: 'product_name' },
                            { title: '单数', dataIndex: 'count', width: 100 },
                            { title: '桶数', dataIndex: 'buckets', width: 100 },
                          ]}
                        />
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'buckets',
            label: '桶数',
            children: (
              <>
                <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
                  <Col span={6}><Card size="small"><Statistic title="车辆满桶库存" value={buckets.vehicle_stock} suffix="桶" /></Card></Col>
                  <Col span={6}><Card size="small"><Statistic title="车辆空桶库存" value={buckets.vehicle_empty} suffix="桶" /></Card></Col>
                </Row>
                <Tabs
                  items={[
                    {
                      key: 'state',
                      label: '按物理状态',
                      children: (
                        <Table
                          size="small"
                          rowKey="state"
                          dataSource={buckets.by_state || []}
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
                          dataSource={buckets.by_holder || []}
                          pagination={false}
                          columns={[
                            { title: '持有人', dataIndex: 'label', width: 160 },
                            { title: '数量', dataIndex: 'count', width: 120 },
                          ]}
                        />
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'daily',
            label: '每日趋势',
            children: (
              <Table
                size="small"
                rowKey="date"
                dataSource={data?.daily || []}
                pagination={false}
                columns={[
                  { title: '日期', dataIndex: 'date', width: 120 },
                  { title: '发放水票', dataIndex: 'ticket_issued', width: 110 },
                  { title: '核销水票', dataIndex: 'ticket_redeemed', width: 110 },
                  { title: '配送单数', dataIndex: 'delivery_orders', width: 110 },
                  { title: '配送桶数', dataIndex: 'delivery_buckets', width: 110 },
                  { title: '配送费', dataIndex: 'delivery_fee', width: 120, render: amountText },
                ]}
              />
            ),
          },
        ]}
      />
    </Card>
  );
};

export default WaterReports;