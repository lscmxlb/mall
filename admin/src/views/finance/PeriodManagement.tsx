import React, { useEffect, useState } from 'react';
import { Button, Card, Descriptions, Form, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, message } from 'antd';
import { CalendarOutlined, LockOutlined, ReloadOutlined, SwapOutlined, UnlockOutlined } from '@ant-design/icons';
import { accountingApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface ControlRow {
  id: number;
  doc_type: string;
  status: string;
  status_display: string;
}

interface PeriodRow {
  id: number;
  year: number;
  period_no: number;
  label: string;
  start_date: string;
  end_date: string;
  status: string;
  status_display: string;
  controls: ControlRow[];
}

const STATUS_TAGS: Record<string, { color: string; text: string }> = {
  open: { color: 'green', text: '开放' },
  closed: { color: 'orange', text: '已关闭' },
  permanently_closed: { color: 'red', text: '永久关闭' },
};

const DOC_TYPES = [
  { label: '采购发票', value: 'purchase_invoice' },
  { label: '销售发票', value: 'sales_invoice' },
  { label: '付款', value: 'payment' },
  { label: '收款', value: 'receipt' },
  { label: '库存单据', value: 'warehouse' },
  { label: '商城订单', value: 'order' },
];

const PeriodManagement: React.FC = () => {
  const [year, setYear] = useState<number>(new Date().getFullYear());
  const [rows, setRows] = useState<PeriodRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [controlOpen, setControlOpen] = useState(false);
  const [controlPeriod, setControlPeriod] = useState<PeriodRow | null>(null);
  const [controlForm] = Form.useForm();
  const [fxOpen, setFxOpen] = useState(false);
  const [fxPeriod, setFxPeriod] = useState<PeriodRow | null>(null);
  const [fxPreview, setFxPreview] = useState<any>(null);
  const [fxApplying, setFxApplying] = useState(false);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res: any = await accountingApi.periods({ year });
      setRows(res.data?.results || []);
    } catch {
      message.error('获取会计期间失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRows();
  }, [year]);

  const ensureYear = async () => {
    try {
      const res: any = await accountingApi.ensurePeriodYear(year);
      message.success(`已生成 ${res.data?.created ?? 0} 个期间`);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '生成失败');
    }
  };

  const runAction = async (record: PeriodRow, action: 'close' | 'reopen' | 'permanently_close') => {
    try {
      await accountingApi.periodAction(record.id, action);
      message.success('期间状态已更新');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '操作失败');
    }
  };

  const closeWithChecks = async (record: PeriodRow) => {
    try {
      const res: any = await accountingApi.closePeriodWithChecks(record.id);
      const data = res.data || {};
      message.success(
        `${data.period || record.label} 已结账，损益结转凭证 ${data.journal_no || '-'}，利润 ${data.profit || '0.00'}`,
      );
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '结账失败');
    }
  };

  const yearEnd = async () => {
    try {
      const res: any = await accountingApi.yearEndClose(year);
      const data = res.data || {};
      message.success(
        `${data.year} 年结完成：关闭 ${data.closed ?? 0} 个期间，年结凭证 ${data.year_end_journal_no || '-'}`,
      );
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '年结失败');
    }
  };

  const openFx = async (record: PeriodRow) => {
    setFxPeriod(record);
    setFxPreview(null);
    setFxOpen(true);
    try {
      const res: any = await accountingApi.fxRevaluation(record.id, true);
      setFxPreview(res.data);
    } catch (e: any) {
      message.error(e.message || '调汇试算失败');
      setFxOpen(false);
    }
  };

  const applyFx = async () => {
    if (!fxPeriod) return;
    setFxApplying(true);
    try {
      const res: any = await accountingApi.fxRevaluation(fxPeriod.id, false);
      const data = res.data || {};
      message.success(
        `${data.period || fxPeriod.label} 期末调汇完成：凭证 ${data.journal_no || '-'}，汇兑收益 ${data.gain} / 损失 ${data.loss}`,
      );
      setFxOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '调汇失败');
    } finally {
      setFxApplying(false);
    }
  };

  const openControl = (record: PeriodRow) => {
    setControlPeriod(record);
    controlForm.resetFields();
    controlForm.setFieldsValue({ status: 'open' });
    setControlOpen(true);
  };

  const submitControl = async (values: { doc_type: string; status: 'open' | 'closed' }) => {
    if (!controlPeriod) return;
    try {
      await accountingApi.setPeriodControl(controlPeriod.id, values);
      message.success('期间单据控制已保存');
      setControlOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const columns = [
    { title: '期间', dataIndex: 'label', key: 'label', width: 110 },
    { title: '开始日期', dataIndex: 'start_date', key: 'start_date', width: 120 },
    { title: '结束日期', dataIndex: 'end_date', key: 'end_date', width: 120 },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (value: string) => {
        const tag = STATUS_TAGS[value] || { color: 'default', text: value };
        return <Tag color={tag.color}>{tag.text}</Tag>;
      },
    },
    {
      title: '单据控制',
      dataIndex: 'controls',
      key: 'controls',
      render: (controls: ControlRow[]) => (
        controls.length
          ? <Space wrap>{controls.map((row) => (
            <Tag key={row.id} color={row.status === 'open' ? 'green' : 'orange'}>
              {row.doc_type}：{row.status_display}
            </Tag>
          ))}</Space>
          : '-'
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 400,
      render: (_: any, record: PeriodRow) => (
        <Space wrap>
          <Permission required="accounting:period:close">
            <Popconfirm
              title={`结账将做试算校验、草稿检查并结转损益，确认关闭 ${record.label}？`}
              onConfirm={() => closeWithChecks(record)}
            >
              <Button
                size="small"
                type="primary"
                ghost
                disabled={record.status !== 'open'}
              >
                结账（含校验）
              </Button>
            </Popconfirm>
          </Permission>
          <Permission required="accounting:fx:revalue">
            <Button
              size="small"
              icon={<SwapOutlined />}
              disabled={record.status !== 'open'}
              onClick={() => openFx(record)}
            >
              期末调汇
            </Button>
          </Permission>
          <Permission required="accounting:period:update">
            <Button
              size="small"
              icon={<LockOutlined />}
              disabled={record.status !== 'open'}
              onClick={() => runAction(record, 'close')}
            >
              直接关闭
            </Button>
          </Permission>
          <Permission required="accounting:period:update">
            <Button
              size="small"
              icon={<UnlockOutlined />}
              disabled={record.status !== 'closed'}
              onClick={() => runAction(record, 'reopen')}
            >
              重开
            </Button>
          </Permission>
          <Permission required="accounting:period:update">
            <Popconfirm
              title="永久关闭后不可重开，确认？"
              onConfirm={() => runAction(record, 'permanently_close')}
            >
              <Button size="small" danger disabled={record.status === 'permanently_closed'}>永久关闭</Button>
            </Popconfirm>
          </Permission>
          <Permission required="accounting:period:update">
            <Button size="small" onClick={() => openControl(record)}>单据控制</Button>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><CalendarOutlined /> 会计期间</h2>
        <Space>
          <InputNumber
            min={1900}
            max={9999}
            precision={0}
            value={year}
            onChange={(value) => value && setYear(value)}
            style={{ width: 110 }}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="accounting:period:create">
            <Button onClick={ensureYear}>生成年度期间</Button>
          </Permission>
          <Permission required="accounting:period:close">
            <Popconfirm
              title={`年结将关闭 ${year} 年 1-12 月并结转本年利润到未分配利润，确认执行？`}
              onConfirm={yearEnd}
            >
              <Button type="primary" danger>年度结账</Button>
            </Popconfirm>
          </Permission>
        </Space>
      </div>

      <Card>
        <Table rowKey="id" columns={columns} dataSource={rows} loading={loading} pagination={false} />
      </Card>

      <Modal
        title={`单据控制 - ${controlPeriod?.label || ''}`}
        open={controlOpen}
        onCancel={() => setControlOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={controlForm} layout="vertical" onFinish={submitControl}>
          <Form.Item name="doc_type" label="单据类型" rules={[{ required: true, message: '请选择单据类型' }]}>
            <Select showSearch options={DOC_TYPES} placeholder="选择单据类型" />
          </Form.Item>
          <Form.Item name="status" label="过账控制" rules={[{ required: true }]}>
            <Select options={[{ label: '开放', value: 'open' }, { label: '关闭', value: 'closed' }]} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title={`期末调汇 - ${fxPeriod?.label || ''}`}
        open={fxOpen}
        onCancel={() => setFxOpen(false)}
        onOk={applyFx}
        okText="执行调汇"
        confirmLoading={fxApplying}
        okButtonProps={{ disabled: !fxPreview }}
        width={560}
      >
        {!fxPreview && <div>正在试算…</div>}
        {fxPreview && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="本位币">{fxPreview.base_currency}</Descriptions.Item>
              <Descriptions.Item label="汇率日期">{fxPreview.date}</Descriptions.Item>
              <Descriptions.Item label="汇兑收益">{fxPreview.gain}</Descriptions.Item>
              <Descriptions.Item label="汇兑损失">{fxPreview.loss}</Descriptions.Item>
              <Descriptions.Item label="净影响">{fxPreview.net}</Descriptions.Item>
              <Descriptions.Item label="调整笔数">
                {fxPreview.adjusted}（无变动 {fxPreview.unchanged}）
              </Descriptions.Item>
            </Descriptions>
            <div style={{ marginTop: 12, color: '#888' }}>
              调汇按期末汇率重估未结清的外币应收/应付，执行后重建本期调汇凭证；随结账自动执行。
            </div>
          </>
        )}
      </Modal>
    </div>
  );
};

export default PeriodManagement;
