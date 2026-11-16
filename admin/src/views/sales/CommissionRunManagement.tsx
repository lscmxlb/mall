import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, Modal, Popconfirm, Select,
  Space, Table, message,
} from 'antd';
import {
  CalculatorOutlined, DeleteOutlined, EyeOutlined, PlusOutlined, ReloadOutlined,
  SendOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { StatusTag, UserSelect, money } from '../../components/m3/common';
import { commissionRunApi } from '../../services/m3Api';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已计算', value: 'calculated' },
  { label: '已生成应付', value: 'posted' },
  { label: '已取消', value: 'cancelled' },
];

const BASIS_OPTIONS = [
  { label: '回款额', value: 'collection' },
  { label: '开票额', value: 'invoice' },
];

const CommissionRunManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await commissionRunApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载佣金单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({
      basis: 'collection',
      period: [dayjs().startOf('month'), dayjs().endOf('month')],
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const [start, end] = values.period || [];
    try {
      await commissionRunApi.create({
        salesperson_id: values.salesperson_id,
        basis: values.basis,
        period_start: dayjs(start).format('YYYY-MM-DD'),
        period_end: dayjs(end).format('YYYY-MM-DD'),
        note: values.note || '',
      });
      message.success('佣金单已创建');
      setModalOpen(false);
      load(1);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await commissionRunApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const doCalculate = async (record: any) => {
    try {
      const res = await commissionRunApi.calculate(record.id);
      message.success(`计算完成：${res.data?.line_count || 0} 行，佣金 ${money(res.data?.total_amount)}`);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '计算失败');
    }
  };

  const doPost = async (record: any) => {
    try {
      const res = await commissionRunApi.post(record.id);
      message.success(`已生成应付 ${res.data?.payable_code || ''}`);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '生成应付失败');
    }
  };

  const doCancel = async (record: any) => {
    try {
      await commissionRunApi.cancel(record.id);
      message.success('已取消');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const doDelete = async (record: any) => {
    try {
      await commissionRunApi.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>佣金结算单</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            按销售员 + 周期 + 计提基数（回款/开票）计算佣金，过账后生成应付
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="sales:commission_run:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增佣金单</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索单号/销售员"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 150 }}
          placeholder="状态"
          value={filters.status}
          options={STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, status: v }; setFilters(next); load(1, next); }}
        />
        <Select
          allowClear
          style={{ width: 130 }}
          placeholder="计提基数"
          value={filters.basis}
          options={BASIS_OPTIONS}
          onChange={(v) => { const next = { ...filters, basis: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '佣金单号', dataIndex: 'code', width: 180 },
          {
            title: '状态', dataIndex: 'status', width: 120,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '销售员', dataIndex: 'salesperson_name', width: 130 },
          { title: '计提基数', dataIndex: 'basis_display', width: 100 },
          { title: '周期开始', dataIndex: 'period_start', width: 115 },
          { title: '周期结束', dataIndex: 'period_end', width: 115 },
          { title: '基数合计', dataIndex: 'total_base', width: 130, render: (v: any) => money(v) },
          { title: '佣金合计', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          { title: '行数', dataIndex: 'line_count', width: 70 },
          { title: '应付单', dataIndex: 'payable_code', width: 150, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 290,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.status === 'draft' && (
                  <Permission required="sales:commission_run:calculate">
                    <Popconfirm title="按周期计算佣金？" onConfirm={() => doCalculate(record)}>
                      <Button type="link" size="small" icon={<CalculatorOutlined />}>计算</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.status === 'calculated' && (
                  <Permission required="sales:commission_run:post">
                    <Popconfirm title="生成应付单？生成后不可再修改。" onConfirm={() => doPost(record)}>
                      <Button type="link" size="small" icon={<SendOutlined />}>生成应付</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['draft', 'calculated'].includes(record.status) && (
                  <Permission required="sales:commission_run:cancel">
                    <Popconfirm title="取消该佣金单？" onConfirm={() => doCancel(record)}>
                      <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['draft', 'cancelled'].includes(record.status) && (
                  <Permission required="sales:commission_run:delete">
                    <Popconfirm title="确认删除？" onConfirm={() => doDelete(record)}>
                      <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="新增佣金单"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="salesperson_id" label="销售员" rules={[{ required: true, message: '请选择销售员' }]}>
            <UserSelect />
          </Form.Item>
          <Form.Item name="basis" label="计提基数" rules={[{ required: true }]}>
            <Select options={BASIS_OPTIONS} />
          </Form.Item>
          <Form.Item name="period" label="结算周期" rules={[{ required: true, message: '请选择周期' }]}>
            <DatePicker.RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`佣金单 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={1000}
      >
        {detail && (
          <>
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="销售员">{detail.salesperson_name}</Descriptions.Item>
              <Descriptions.Item label="计提基数">{detail.basis_display}</Descriptions.Item>
              <Descriptions.Item label="周期">
                {detail.period_start} ~ {detail.period_end}
              </Descriptions.Item>
              <Descriptions.Item label="基数合计">{money(detail.total_base)}</Descriptions.Item>
              <Descriptions.Item label="佣金合计">{money(detail.total_amount)}</Descriptions.Item>
              <Descriptions.Item label="应付单">{detail.payable_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注">{detail.note || '-'}</Descriptions.Item>
            </Descriptions>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              columns={[
                { title: '发票号', dataIndex: 'invoice_no', width: 160 },
                { title: '行号', dataIndex: 'invoice_line_no', width: 60 },
                { title: '收款单', dataIndex: 'payment_no', width: 150, render: (v: string) => v || '-' },
                { title: '品类', dataIndex: 'category_name', width: 110, render: (v: string) => v || '-' },
                { title: '规则', dataIndex: 'rule_name' },
                { title: '基数', dataIndex: 'base_amount', width: 120, render: (v: any) => money(v) },
                { title: '费率', dataIndex: 'rate', width: 90 },
                { title: '佣金', dataIndex: 'amount', width: 120, render: (v: any) => money(v) },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default CommissionRunManagement;