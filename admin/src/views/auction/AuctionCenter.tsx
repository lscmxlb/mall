import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, Tag, Typography, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { auctionApi } from '../../services/api';

const TYPES: Record<string, { text: string; color: string }> = {
  english: { text: '英式增价', color: 'blue' },
  dutch: { text: '荷兰式减价', color: 'purple' },
  sealed: { text: '密封报价', color: 'gold' },
};
const STATUS: Record<string, { text: string; color: string }> = {
  draft: { text: '草稿', color: 'default' },
  active: { text: '进行中', color: 'processing' },
  closed: { text: '已结束', color: 'success' },
  cancelled: { text: '已取消', color: 'error' },
};
const BID_STATUS: Record<string, { text: string; color: string }> = {
  active: { text: '有效', color: 'blue' },
  outbid: { text: '被超越', color: 'default' },
  won: { text: '中标', color: 'green' },
  lost: { text: '未中', color: 'red' },
  cancelled: { text: '已撤销', color: 'default' },
};

const tabFromPath = (path: string) => (path.includes('/auction/parties') ? 'parties' : 'topics');

const AuctionCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [topics, setTopics] = useState<any[]>([]);
  const [buyers, setBuyers] = useState<any[]>([]);
  const [sellers, setSellers] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  const [bids, setBids] = useState<any[]>([]);

  const [topicModal, setTopicModal] = useState(false);
  const [topicForm] = Form.useForm();
  const [offerModal, setOfferModal] = useState(false);
  const [offerForm] = Form.useForm();
  const [buyerForm] = Form.useForm();
  const [sellerForm] = Form.useForm();
  const [bidForm] = Form.useForm();

  const sellerOptions = useMemo(
    () => sellers.map((s) => ({ label: s.name, value: s.id })), [sellers]);
  const buyerOptions = useMemo(
    () => buyers.map((b) => ({ label: b.name, value: b.id })), [buyers]);

  const after = (msg: string) => { message.success(msg); };

  const loadTopics = async () => {
    setLoading(true);
    try {
      const [res, st] = await Promise.all([auctionApi.topics(), auctionApi.stats()]);
      setTopics(res.data?.results || []);
      setStats(st.data);
    } catch (e: any) { message.error(e?.message || '加载拍卖场次失败'); }
    finally { setLoading(false); }
  };
  const loadParties = async () => {
    try {
      const [b, s] = await Promise.all([auctionApi.buyers(), auctionApi.sellers()]);
      setBuyers(b.data?.results || []);
      setSellers(s.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载买卖方失败'); }
  };

  useEffect(() => {
    loadParties();
    if (tab === 'topics') loadTopics();
  }, [tab]);

  const saveTopic = async () => {
    const values = await topicForm.validateFields();
    try {
      await auctionApi.createTopic(values);
      setTopicModal(false);
      after('拍卖场次已创建');
      loadTopics();
    } catch (e: any) { message.error(e?.message || '创建失败'); }
  };

  const showDetail = async (row: any) => {
    try {
      const res = await auctionApi.topicDetail(row.id);
      setDetail(res.data);
      setBids([]);
      bidForm.resetFields();
    } catch (e: any) { message.error(e?.message || '加载场次失败'); }
  };
  const refreshDetail = async () => {
    if (!detail) return;
    const res = await auctionApi.topicDetail(detail.id);
    setDetail(res.data);
    loadTopics();
  };

  const saveOffer = async () => {
    const values = await offerForm.validateFields();
    try {
      await auctionApi.createOffer(detail.id, values);
      setOfferModal(false);
      after('拍品已添加');
      refreshDetail();
    } catch (e: any) { message.error(e?.message || '添加失败'); }
  };

  const showBids = async (offer: any) => {
    try {
      const res = await auctionApi.offerBids(offer.id);
      setBids(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载出价失败'); }
  };

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'topics', label: '拍卖场次',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Permission required="auction:topic:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      topicForm.resetFields();
                      topicForm.setFieldsValue({ auction_type: 'english', min_increment: 1, deposit: 0 });
                      setTopicModal(true);
                    }}>新建场次</Button>
                  </Permission>
                  <Button icon={<ReloadOutlined />} onClick={loadTopics}>刷新</Button>
                  {stats && (
                    <Space>
                      <Tag color="default">草稿 {stats.draft}</Tag>
                      <Tag color="processing">进行中 {stats.active}</Tag>
                      <Tag color="success">已结束 {stats.closed}</Tag>
                      <Tag color="blue">出价 {stats.bids}</Tag>
                    </Space>
                  )}
                </Space>
                <Table
                  size="small" rowKey="id" loading={loading} dataSource={topics}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 140 },
                    {
                      title: '场次', dataIndex: 'name', ellipsis: true,
                      render: (v: string, row: any) => <a onClick={() => showDetail(row)}>{v}</a>,
                    },
                    {
                      title: '方式', dataIndex: 'auction_type', width: 120,
                      render: (v: string) => <Tag color={TYPES[v]?.color}>{TYPES[v]?.text}</Tag>,
                    },
                    {
                      title: '状态', dataIndex: 'status', width: 100,
                      render: (v: string) => <Tag color={STATUS[v]?.color}>{STATUS[v]?.text}</Tag>,
                    },
                    { title: '卖方', dataIndex: 'seller_name', width: 110 },
                    { title: '拍品', dataIndex: 'offer_count', width: 70 },
                    { title: '出价', dataIndex: 'bid_count', width: 70 },
                    { title: '截止', dataIndex: 'ends_at', width: 140,
                      render: (v: string) => (v ? dayjs(v).format('MM-DD HH:mm') : '-') },
                    { title: '中标', dataIndex: 'winner_name', width: 100,
                      render: (v: string) => v || '-' },
                    {
                      title: '操作', width: 170, render: (_: any, row: any) => (
                        <Space>
                          <a onClick={() => showDetail(row)}>明细</a>
                          {row.status === 'draft' && (
                            <Permission required="auction:topic:manage">
                              <a onClick={async () => {
                                try {
                                  await auctionApi.startTopic(row.id); after('已开始'); loadTopics();
                                } catch (e: any) { message.error(e?.message || '开始失败'); }
                              }}>开始</a>
                            </Permission>
                          )}
                          {row.status === 'active' && (
                            <Permission required="auction:topic:settle">
                              <Popconfirm title="确认结标？" onConfirm={async () => {
                                try {
                                  await auctionApi.closeTopic(row.id); after('已结标'); loadTopics();
                                } catch (e: any) { message.error(e?.message || '结标失败'); }
                              }}>
                                <a>结标</a>
                              </Popconfirm>
                            </Permission>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'parties', label: '买卖方',
            children: (
              <Space align="start" size="large" wrap>
                <div style={{ minWidth: 420 }}>
                  <Typography.Title level={5}>买方</Typography.Title>
                  <Form form={buyerForm} layout="inline" style={{ marginBottom: 8 }}
                        onFinish={async (values) => {
                          try {
                            await auctionApi.createBuyer(values);
                            buyerForm.resetFields(); after('买方已保存'); loadParties();
                          } catch (e: any) { message.error(e?.message || '保存失败'); }
                        }}>
                    <Form.Item name="name" rules={[{ required: true }]}>
                      <Input placeholder="名称" style={{ width: 130 }} />
                    </Form.Item>
                    <Form.Item name="deposit_balance">
                      <InputNumber placeholder="保证金余额" style={{ width: 130 }} />
                    </Form.Item>
                    <Button htmlType="submit">添加</Button>
                  </Form>
                  <Table
                    size="small" rowKey="id" dataSource={buyers} pagination={false}
                    columns={[
                      { title: '名称', dataIndex: 'name' },
                      { title: '联系人', dataIndex: 'contact' },
                      { title: '电话', dataIndex: 'phone', width: 120 },
                      { title: '保证金', dataIndex: 'deposit_balance', width: 110 },
                    ]}
                  />
                </div>
                <div style={{ minWidth: 420 }}>
                  <Typography.Title level={5}>卖方</Typography.Title>
                  <Form form={sellerForm} layout="inline" style={{ marginBottom: 8 }}
                        onFinish={async (values) => {
                          try {
                            await auctionApi.createSeller(values);
                            sellerForm.resetFields(); after('卖方已保存'); loadParties();
                          } catch (e: any) { message.error(e?.message || '保存失败'); }
                        }}>
                    <Form.Item name="name" rules={[{ required: true }]}>
                      <Input placeholder="名称" style={{ width: 130 }} />
                    </Form.Item>
                    <Form.Item name="contact">
                      <Input placeholder="联系人" style={{ width: 130 }} />
                    </Form.Item>
                    <Button htmlType="submit">添加</Button>
                  </Form>
                  <Table
                    size="small" rowKey="id" dataSource={sellers} pagination={false}
                    columns={[
                      { title: '名称', dataIndex: 'name' },
                      { title: '联系人', dataIndex: 'contact' },
                      { title: '电话', dataIndex: 'phone', width: 150 },
                    ]}
                  />
                </div>
              </Space>
            ),
          },
        ]}
      />

      <Modal title="新建拍卖场次" open={topicModal}
             onCancel={() => setTopicModal(false)} onOk={saveTopic} destroyOnClose>
        <Form form={topicForm} layout="vertical">
          <Form.Item name="name" label="场次名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="auction_type" label="拍卖方式" rules={[{ required: true }]}>
            <Select options={Object.entries(TYPES).map(([value, v]) => ({
              label: v.text, value,
            }))} />
          </Form.Item>
          <Form.Item name="seller_id" label="卖方">
            <Select allowClear options={sellerOptions} />
          </Form.Item>
          <Space size="middle">
            <Form.Item name="deposit" label="保证金"><InputNumber min={0} /></Form.Item>
            <Form.Item name="min_increment" label="最小加价"><InputNumber min={0.01} /></Form.Item>
          </Space>
          <Form.Item name="ends_at" label="截止时间">
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="添加拍品" open={offerModal}
             onCancel={() => setOfferModal(false)} onOk={saveOffer} destroyOnClose>
        <Form form={offerForm} layout="vertical">
          <Form.Item name="name" label="拍品名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Space size="middle">
            <Form.Item name="quantity" label="数量"><InputNumber min={0} /></Form.Item>
            <Form.Item name="uom" label="单位"><Input style={{ width: 80 }} /></Form.Item>
          </Space>
          <Space size="middle">
            <Form.Item name="start_price" label="起拍价" rules={[{ required: true }]}>
              <InputNumber min={0} />
            </Form.Item>
            <Form.Item name="reserve_price" label="保留价"><InputNumber min={0} /></Form.Item>
          </Space>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} ${detail.name}` : '拍卖场次'}
        open={!!detail} width={720} onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={2} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="方式">
                <Tag color={TYPES[detail.auction_type]?.color}>
                  {TYPES[detail.auction_type]?.text}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={STATUS[detail.status]?.color}>{STATUS[detail.status]?.text}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="卖方">{detail.seller_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="保证金">{detail.deposit}</Descriptions.Item>
              <Descriptions.Item label="开始">
                {detail.starts_at ? dayjs(detail.starts_at).format('YYYY-MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="截止">
                {detail.ends_at ? dayjs(detail.ends_at).format('YYYY-MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="中标买方">{detail.winner_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="成交金额">{detail.winning_amount}</Descriptions.Item>
            </Descriptions>

            <Space style={{ marginBottom: 12 }} wrap>
              {detail.status === 'draft' && (
                <>
                  <Permission required="auction:topic:manage">
                    <Button size="small" icon={<PlusOutlined />} onClick={() => {
                      offerForm.resetFields(); offerForm.setFieldsValue({ quantity: 1 });
                      setOfferModal(true);
                    }}>添加拍品</Button>
                  </Permission>
                  <Permission required="auction:topic:manage">
                    <Button size="small" type="primary" onClick={async () => {
                      try {
                        await auctionApi.startTopic(detail.id); after('已开始'); refreshDetail();
                      } catch (e: any) { message.error(e?.message || '开始失败'); }
                    }}>开始拍卖</Button>
                  </Permission>
                </>
              )}
              {detail.status === 'active' && (
                <Permission required="auction:topic:settle">
                  <Button size="small" type="primary" onClick={async () => {
                    try {
                      await auctionApi.closeTopic(detail.id); after('已结标'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '结标失败'); }
                  }}>结标</Button>
                </Permission>
              )}
              {(detail.status === 'draft' || detail.status === 'active') && (
                <Permission required="auction:topic:manage">
                  <Popconfirm title="确认取消该场次？" onConfirm={async () => {
                    try {
                      await auctionApi.cancelTopic(detail.id); after('已取消'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '取消失败'); }
                  }}>
                    <Button size="small" danger>取消</Button>
                  </Popconfirm>
                </Permission>
              )}
            </Space>

            <Table
              size="small" rowKey="id" pagination={false}
              dataSource={detail.offers || []}
              columns={[
                { title: '拍品', dataIndex: 'name' },
                { title: '数量', dataIndex: 'quantity', width: 80 },
                { title: '起拍价', dataIndex: 'start_price', width: 90 },
                { title: '当前价', dataIndex: 'current_price', width: 90 },
                { title: '保留价', dataIndex: 'reserve_price', width: 90 },
                { title: '出价数', dataIndex: 'bid_count', width: 80 },
                {
                  title: '状态', dataIndex: 'status_display', width: 90,
                  render: (v: string) => <Tag>{v}</Tag>,
                },
                {
                  title: '操作', width: 150, render: (_: any, row: any) => (
                    <Space>
                      <a onClick={() => showBids(row)}>出价</a>
                      {detail.status === 'active' && row.status === 'open' && (
                        <Permission required="auction:bid:create">
                          <a onClick={() => {
                            showBids(row);
                            bidForm.resetFields();
                            bidForm.setFieldsValue({ offer_id: row.id, amount: row.current_price });
                          }}>竞价</a>
                        </Permission>
                      )}
                    </Space>
                  ),
                },
              ]}
              style={{ marginBottom: 16 }}
            />

            <Typography.Title level={5}>出价记录</Typography.Title>
            <Form form={bidForm} layout="inline" style={{ marginBottom: 12 }}
                  onFinish={async (values) => {
                    const offer = (detail.offers || []).find(
                      (o: any) => o.id === values.offer_id);
                    if (!offer) { message.error('请选择拍品'); return; }
                    try {
                      await auctionApi.placeBid(offer.id, {
                        buyer_id: values.buyer_id, amount: values.amount,
                      });
                      bidForm.resetFields(); after('出价成功'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '出价失败'); }
                  }}>
              <Form.Item name="offer_id" rules={[{ required: true }]}>
                <Select placeholder="拍品" style={{ width: 160 }}
                        options={(detail.offers || []).map((o: any) => ({
                          label: o.name, value: o.id,
                        }))} />
              </Form.Item>
              <Form.Item name="buyer_id" rules={[{ required: true }]}>
                <Select placeholder="买方" style={{ width: 140 }} options={buyerOptions} />
              </Form.Item>
              <Form.Item name="amount" rules={[{ required: true }]}>
                <InputNumber placeholder="出价" style={{ width: 120 }} />
              </Form.Item>
              <Button htmlType="submit">出价</Button>
            </Form>
            <Table
              size="small" rowKey="id" pagination={false} dataSource={bids}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 140,
                  render: (v: string) => dayjs(v).format('MM-DD HH:mm') },
                { title: '拍品', dataIndex: 'offer_name' },
                { title: '买方', dataIndex: 'buyer_name' },
                { title: '金额', dataIndex: 'amount', width: 100 },
                {
                  title: '状态', dataIndex: 'status', width: 90,
                  render: (v: string) => (
                    <Tag color={BID_STATUS[v]?.color}>{BID_STATUS[v]?.text || v}</Tag>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default AuctionCenter;
