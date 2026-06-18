import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, DatePicker, Modal, Form, InputNumber } from 'antd';
import { CheckOutlined, DollarOutlined, PlusOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { settlementApi } from '../../services/settlementApi';
import dayjs from 'dayjs';

const { RangePicker } = DatePicker;

const statusColors: Record<string, string> = { pending: 'orange', confirmed: 'blue', paid: 'green', disputed: 'red' };
const statusLabels: Record<string, string> = { pending: '待确认', confirmed: '已确认', paid: '已打款', disputed: '有争议' };

const SettlementList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [generateModal, setGenerateModal] = useState(false);

  const fetchData = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const res = await settlementApi.settlements({ page, page_size: pageSize });
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setData(Array.isArray(list) ? list : []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取结算单列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleConfirm = async (id: number) => {
    try {
      await settlementApi.confirmSettlement(id);
      message.success('已确认');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('确认失败');
    }
  };

  const handlePay = async (id: number) => {
    try {
      await settlementApi.paySettlement(id);
      message.success('已标记打款');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('打款标记失败');
    }
  };

  const handleGenerate = async (values: any) => {
    try {
      await settlementApi.generateSettlement({
        period_start: values.period?.[0]?.format('YYYY-MM-DD'),
        period_end: values.period?.[1]?.format('YYYY-MM-DD'),
      });
      message.success('结算单已生成');
      setGenerateModal(false);
      fetchData(1, pagination.pageSize);
    } catch {
      message.error('生成结算单失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name', render: (v: string, r: any) => <a onClick={() => navigate(`/settlement/${r.id}`)}>{v}</a> },
    { title: '周期', key: 'period', render: (_: any, r: any) => `${r.period_start} ~ ${r.period_end}` },
    { title: '销售额', dataIndex: 'total_sales', key: 'total_sales', render: (v: string) => `¥${v}` },
    { title: '平台抽佣', dataIndex: 'platform_commission', key: 'platform_commission', render: (v: string) => `¥${v}` },
    { title: '退款金额', dataIndex: 'refund_amount', key: 'refund_amount', render: (v: string) => `¥${v}` },
    { title: '结算金额', dataIndex: 'settlement_amount', key: 'settlement_amount', render: (v: string) => <strong style={{ color: '#52c41a' }}>¥{v}</strong> },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => navigate(`/settlement/${r.id}`)}>详情</Button>
          {r.status === 'pending' && (
            <Button type="link" size="small" icon={<CheckOutlined />} onClick={() => handleConfirm(r.id)}>确认</Button>
          )}
          {r.status === 'confirmed' && (
            <Button type="link" size="small" icon={<DollarOutlined />} onClick={() => handlePay(r.id)}>打款</Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space><span>结算单列表</span></Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setGenerateModal(true)}>生成结算单</Button>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
      <Modal title="生成结算单" open={generateModal} onCancel={() => setGenerateModal(false)} footer={null}>
        <Form onFinish={handleGenerate} layout="vertical">
          <Form.Item name="period" label="结算周期" rules={[{ required: true, message: '请选择结算周期' }]}>
            <RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" block>生成</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SettlementList;
