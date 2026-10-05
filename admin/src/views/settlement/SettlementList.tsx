import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, DatePicker, Modal, Form, Input, Select, Alert } from 'antd';
import { CheckOutlined, DollarOutlined, PlusOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { settlementApi } from '../../services/settlementApi';
import { merchantApi } from '../../services/merchantApi';

const { RangePicker } = DatePicker;

const statusColors: Record<string, string> = { pending: 'orange', confirmed: 'blue', paid: 'green' };
const statusLabels: Record<string, string> = { pending: '待确认', confirmed: '已确认', paid: '已打款' };

const SettlementList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any[]>([]);
  const [merchants, setMerchants] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', merchant: undefined as number | undefined });
  const [generateModal, setGenerateModal] = useState(false);
  const [generateResult, setGenerateResult] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [form] = Form.useForm();

  const fetchData = async (page = 1, pageSize = 10, override?: typeof filters) => {
    const f = override ?? filters;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (f.status) params.status = f.status;
      if (f.merchant) params.merchant = f.merchant;
      const res = await settlementApi.settlements(params);
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setData(Array.isArray(list) ? list : []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取结算单列表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchMerchants = async () => {
    try {
      const res = await merchantApi.list({ status: 'approved', page_size: 200 });
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setMerchants(Array.isArray(list) ? list : []);
    } catch {
      // 入驻商下拉失败不阻塞列表
    }
  };

  useEffect(() => { fetchData(); fetchMerchants(); }, []);

  const handleConfirm = async (id: number) => {
    try {
      await settlementApi.confirmSettlement(id);
      message.success('已确认');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '确认失败');
    }
  };

  const handlePay = async (id: number) => {
    try {
      await settlementApi.paySettlement(id);
      message.success('已标记打款');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '打款标记失败');
    }
  };

  const handleGenerate = async (values: any) => {
    setGenerating(true);
    setGenerateResult(null);
    try {
      const res = await settlementApi.generateSettlement({
        merchant_id: values.merchant_id,
        period_start: values.period?.[0]?.format('YYYY-MM-DD'),
        period_end: values.period?.[1]?.format('YYYY-MM-DD'),
        notes: values.notes || '',
      });
      const payload = res?.data ?? res;
      if (values.merchant_id) {
        message.success('结算单已生成');
        setGenerateModal(false);
        form.resetFields();
        fetchData(1, pagination.pageSize);
        navigate(`/settlement/${payload?.id}`);
      } else {
        setGenerateResult(payload);
        fetchData(1, pagination.pageSize);
      }
    } catch (e: any) {
      message.error(e?.message || '生成结算单失败');
    } finally {
      setGenerating(false);
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '结算单号', dataIndex: 'number', key: 'number', render: (v: string, r: any) => <a onClick={() => navigate(`/settlement/${r.id}`)}>{v}</a> },
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name' },
    { title: '周期', key: 'period', render: (_: any, r: any) => `${r.period_start} ~ ${r.period_end}` },
    { title: '销售额', dataIndex: 'total_sales', key: 'total_sales', render: (v: string) => `¥${v}` },
    { title: '平台抽佣', dataIndex: 'platform_commission', key: 'platform_commission', render: (v: string) => `¥${v}` },
    { title: '退款金额', dataIndex: 'refund_amount', key: 'refund_amount', render: (v: string) => `¥${v}` },
    { title: '结算金额', dataIndex: 'settlement_amount', key: 'settlement_amount', render: (v: string) => <strong style={{ color: Number(v) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{v}</strong> },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v] || v}</Tag> },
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
        <Space>
          <span>结算单列表</span>
          <Select style={{ width: 120 }} placeholder="状态" allowClear value={filters.status || undefined}
            onChange={v => { const next = { ...filters, status: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="pending">待确认</Select.Option>
            <Select.Option value="confirmed">已确认</Select.Option>
            <Select.Option value="paid">已打款</Select.Option>
          </Select>
          <Select style={{ width: 200 }} placeholder="入驻商" allowClear showSearch optionFilterProp="label"
            value={filters.merchant} onChange={v => { const next = { ...filters, merchant: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            {merchants.map(m => <Select.Option key={m.id} value={m.id} label={m.name}>{m.name}</Select.Option>)}
          </Select>
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setGenerateResult(null); setGenerateModal(true); }}>生成结算单</Button>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
      <Modal title="生成结算单" open={generateModal} onCancel={() => setGenerateModal(false)} footer={null}>
        {generateResult && (
          <Alert
            style={{ marginBottom: 16 }}
            type={generateResult.created?.length ? 'success' : 'info'}
            showIcon
            message={generateResult.message}
            description={
              generateResult.skipped?.length ? (
                <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                  {generateResult.skipped.map((s: any, i: number) => <li key={i}>{s.merchant}：{s.reason}</li>)}
                </ul>
              ) : null
            }
          />
        )}
        <Form form={form} layout="vertical" onFinish={handleGenerate}>
          <Form.Item name="merchant_id" label="入驻商" extra="留空 = 为全部已通过入驻商批量生成（无台账/已生成周期将自动跳过）">
            <Select allowClear placeholder="全部已通过入驻商" showSearch optionFilterProp="label">
              {merchants.map(m => <Select.Option key={m.id} value={m.id} label={m.name}>{m.name}</Select.Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="period" label="结算周期" rules={[{ required: true, message: '请选择结算周期' }]}>
            <RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="notes" label="备注"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" block loading={generating}>生成</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SettlementList;
