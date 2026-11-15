import React, { useEffect, useState } from 'react';
import {
  Button, Card, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Switch, Table, Tabs, Tag, Typography, message,
} from 'antd';
import {
  EditOutlined, FileTextOutlined, MailOutlined, PlusOutlined, ReloadOutlined, ThunderboltOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { dunningApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const money = (value: any) => `¥${Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`;

const DunningManagement: React.FC = () => {
  const [tab, setTab] = useState('levels');

  const [levels, setLevels] = useState<any[]>([]);
  const [levelLoading, setLevelLoading] = useState(false);
  const [levelVisible, setLevelVisible] = useState(false);
  const [levelTarget, setLevelTarget] = useState<any>(null);
  const [levelForm] = Form.useForm();

  const [runs, setRuns] = useState<any[]>([]);
  const [runLoading, setRunLoading] = useState(false);
  const [runVisible, setRunVisible] = useState(false);
  const [runForm] = Form.useForm();
  const [runSubmitting, setRunSubmitting] = useState(false);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [letterOpen, setLetterOpen] = useState(false);
  const [letterText, setLetterText] = useState('');
  const [letterTitle, setLetterTitle] = useState('催收函');

  const fetchLevels = async () => {
    setLevelLoading(true);
    try {
      const res: any = await dunningApi.list();
      setLevels(res.data?.results || []);
    } catch (e: any) {
      message.error(e.message || '加载催收级别失败');
    } finally {
      setLevelLoading(false);
    }
  };

  const fetchRuns = async () => {
    setRunLoading(true);
    try {
      const res: any = await dunningApi.runs();
      setRuns(res.data?.results || []);
    } catch (e: any) {
      message.error(e.message || '加载催收批次失败');
    } finally {
      setRunLoading(false);
    }
  };

  useEffect(() => {
    fetchLevels();
    fetchRuns();
  }, []);

  const openLevel = (record?: any) => {
    setLevelTarget(record || null);
    levelForm.resetFields();
    if (record) {
      levelForm.setFieldsValue({
        ...record,
        fee_percent: Number(record.fee_percent || 0),
        interest_percent: Number(record.interest_percent || 0),
      });
    } else {
      const nextLevel = levels.reduce((max, row) => Math.max(max, row.level || 0), 0) + 1;
      levelForm.setFieldsValue({ level: nextLevel, days_from: 1, fee_percent: 0, interest_percent: 0, is_active: true });
    }
    setLevelVisible(true);
  };

  const submitLevel = async () => {
    try {
      const values = await levelForm.validateFields();
      const payload = {
        ...values,
        days_to: values.days_to ?? null,
        fee_percent: values.fee_percent ?? 0,
        interest_percent: values.interest_percent ?? 0,
      };
      if (levelTarget) {
        await dunningApi.update(levelTarget.id, payload);
        message.success('催收级别已更新');
      } else {
        await dunningApi.create(payload);
        message.success('催收级别已创建');
      }
      setLevelVisible(false);
      fetchLevels();
    } catch (e: any) {
      if (e?.errorFields) return;
      message.error(e.message || '保存失败');
    }
  };

  const removeLevel = async (record: any) => {
    try {
      await dunningApi.remove(record.id);
      message.success('已删除');
      fetchLevels();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const openRun = () => {
    runForm.resetFields();
    runForm.setFieldsValue({ as_of_date: dayjs() });
    setRunVisible(true);
  };

  const submitRun = async () => {
    try {
      const values = await runForm.validateFields();
      setRunSubmitting(true);
      const res: any = await dunningApi.createRun({
        as_of_date: values.as_of_date?.format('YYYY-MM-DD'),
        dunning: values.dunning || null,
        note: values.note || '',
      });
      message.success(`催收批次 ${res.data?.doc_no || ''} 已生成（${res.data?.line_count || 0} 单）`);
      setRunVisible(false);
      fetchRuns();
      if (res.data?.id) openDetail(res.data.id);
    } catch (e: any) {
      if (e?.errorFields) return;
      message.error(e.message || '执行催收失败');
    } finally {
      setRunSubmitting(false);
    }
  };

  const openDetail = async (id: number) => {
    try {
      const res: any = await dunningApi.runDetail(id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e.message || '加载批次明细失败');
    }
  };

  const showLetter = async (runId: number, lineId?: number) => {
    try {
      const url = `${dunningApi.letterUrl(runId)}${lineId ? `?line=${lineId}` : ''}`;
      const response = await fetch(url, { credentials: 'include' });
      if (!response.ok) {
        let msg = `HTTP ${response.status}`;
        try {
          const data = await response.json();
          msg = data.error || msg;
        } catch { /* 非 JSON 错误体 */ }
        throw new Error(msg);
      }
      const text = await response.text();
      setLetterText(text);
      setLetterTitle(lineId ? '单笔催收函' : '批次催收函');
      setLetterOpen(true);
    } catch (e: any) {
      message.error(e.message || '获取催收函失败');
    }
  };

  const levelColumns = [
    { title: '编码', dataIndex: 'code', width: 90 },
    { title: '级别名称', dataIndex: 'name' },
    { title: '序号', dataIndex: 'level', width: 70, align: 'right' as const },
    {
      title: '逾期区间（天）',
      width: 140,
      render: (_: any, row: any) => (row.days_to ? `${row.days_from} - ${row.days_to}` : `${row.days_from} 以上`),
    },
    { title: '催收费用率', dataIndex: 'fee_percent', width: 110, align: 'right' as const, render: (v: any) => `${Number(v || 0)}%` },
    { title: '逾期利息率', dataIndex: 'interest_percent', width: 110, align: 'right' as const, render: (v: any) => `${Number(v || 0)}%` },
    {
      title: '状态',
      dataIndex: 'is_active',
      width: 80,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>),
    },
    { title: '说明', dataIndex: 'note', ellipsis: true },
    {
      title: '操作',
      width: 150,
      render: (_: any, record: any) => (
        <Space size="small">
          <Permission required="finance:dunning:manage">
            <Button size="small" icon={<EditOutlined />} onClick={() => openLevel(record)}>编辑</Button>
          </Permission>
          <Permission required="finance:dunning:manage">
            <Popconfirm title="删除该催收级别？" onConfirm={() => removeLevel(record)}>
              <Button size="small" danger>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const runColumns = [
    { title: '批次号', dataIndex: 'doc_no', width: 160 },
    { title: '执行日期', dataIndex: 'run_date', width: 110 },
    { title: '账龄截止日', dataIndex: 'as_of_date', width: 110 },
    { title: '催收级别', dataIndex: 'dunning_name', render: (v: any) => v || '按级别自动' },
    { title: '单据数', dataIndex: 'line_count', width: 80, align: 'right' as const },
    { title: '催收金额', dataIndex: 'total_amount', width: 130, align: 'right' as const, render: money },
    { title: '催收费用', dataIndex: 'total_fee', width: 110, align: 'right' as const, render: money },
    { title: '逾期利息', dataIndex: 'total_interest', width: 110, align: 'right' as const, render: money },
    { title: '执行人', dataIndex: 'created_by_name', width: 100 },
    {
      title: '操作',
      width: 190,
      render: (_: any, record: any) => (
        <Space size="small">
          <Button size="small" icon={<FileTextOutlined />} onClick={() => openDetail(record.id)}>明细</Button>
          <Button size="small" icon={<MailOutlined />} onClick={() => showLetter(record.id)}>催收函</Button>
        </Space>
      ),
    },
  ];

  const lineColumns = [
    { title: '往来单位', dataIndex: 'partner_name' },
    { title: '应收单号', dataIndex: 'doc_no', width: 140 },
    { title: '到期日', dataIndex: 'due_date', width: 110 },
    { title: '逾期天数', dataIndex: 'days_overdue', width: 90, align: 'right' as const },
    { title: '级别', dataIndex: 'level', width: 70, align: 'right' as const },
    { title: '未结金额', dataIndex: 'open_amount', align: 'right' as const, render: money },
    { title: '催收费用', dataIndex: 'fee', width: 110, align: 'right' as const, render: money },
    { title: '逾期利息', dataIndex: 'interest', width: 110, align: 'right' as const, render: money },
    {
      title: '操作',
      width: 110,
      render: (_: any, record: any) => (
        <Button size="small" icon={<MailOutlined />} onClick={() => detail && showLetter(detail.id, record.id)}>
          催收函
        </Button>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><ThunderboltOutlined /> 催收管理</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => { fetchLevels(); fetchRuns(); }}>刷新</Button>
          {tab === 'levels' ? (
            <Permission required="finance:dunning:manage">
              <Button type="primary" icon={<PlusOutlined />} onClick={() => openLevel()}>新增级别</Button>
            </Permission>
          ) : (
            <Permission required="finance:dunning:run">
              <Button type="primary" icon={<ThunderboltOutlined />} onClick={openRun}>执行催收</Button>
            </Permission>
          )}
        </Space>
      </div>

      <Card>
        <Tabs
          activeKey={tab}
          onChange={setTab}
          items={[
            {
              key: 'levels',
              label: '催收级别',
              children: (
                <Table rowKey="id" size="small" loading={levelLoading} columns={levelColumns} dataSource={levels} pagination={false} />
              ),
            },
            {
              key: 'runs',
              label: '催收批次',
              children: (
                <Table rowKey="id" size="small" loading={runLoading} columns={runColumns} dataSource={runs} pagination={{ pageSize: 20 }} />
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={levelTarget ? `编辑催收级别 - ${levelTarget.name}` : '新增催收级别'}
        open={levelVisible}
        onCancel={() => setLevelVisible(false)}
        onOk={submitLevel}
        destroyOnClose
      >
        <Form form={levelForm} layout="vertical">
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="code" label="编码" rules={[{ required: true, message: '请输入编码' }]} style={{ width: 160 }}>
              <Input placeholder="如 D1" />
            </Form.Item>
            <Form.Item name="level" label="级别序号" rules={[{ required: true, message: '请输入序号' }]} style={{ width: 120 }}>
              <InputNumber min={1} precision={0} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Form.Item name="name" label="级别名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 首次提醒" />
          </Form.Item>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="days_from" label="逾期起（天）" rules={[{ required: true, message: '请输入起天数' }]} style={{ width: 160 }}>
              <InputNumber min={0} precision={0} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="days_to" label="逾期止（天，可空）" style={{ width: 200 }}>
              <InputNumber min={0} precision={0} style={{ width: '100%' }} placeholder="空表示以上" />
            </Form.Item>
          </Space>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="fee_percent" label="催收费用率（%）" style={{ width: 180 }}>
              <InputNumber min={0} max={100} step={0.01} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="interest_percent" label="逾期利息率（%）" style={{ width: 180 }}>
              <InputNumber min={0} max={100} step={0.01} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="note" label="说明">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="执行催收"
        open={runVisible}
        onCancel={() => setRunVisible(false)}
        onOk={submitRun}
        confirmLoading={runSubmitting}
        destroyOnClose
      >
        <Form form={runForm} layout="vertical">
          <Form.Item name="as_of_date" label="账龄截止日" rules={[{ required: true, message: '请选择截止日' }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="dunning" label="指定催收级别（默认按逾期天数自动匹配）">
            <Select
              allowClear
              placeholder="按级别自动匹配"
              options={levels.filter((row) => row.is_active).map((row) => ({
                label: `${row.code} ${row.name}（逾期 ${row.days_from}${row.days_to ? `-${row.days_to}` : '+'} 天）`,
                value: row.id,
              }))}
            />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
          <Typography.Text type="secondary">
            仅为未结清且已逾期的应收单生成催收批次；指定级别时只处理该级别区间的单据。
          </Typography.Text>
        </Form>
      </Modal>

      <Drawer
        title={`催收批次明细 - ${detail?.doc_no || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={1000}
        extra={detail ? (
          <Button icon={<MailOutlined />} onClick={() => showLetter(detail.id)}>批次催收函</Button>
        ) : null}
      >
        {detail ? (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="执行日期">{detail.run_date}</Descriptions.Item>
              <Descriptions.Item label="账龄截止日">{detail.as_of_date}</Descriptions.Item>
              <Descriptions.Item label="催收级别">{detail.dunning_name || '按级别自动'}</Descriptions.Item>
              <Descriptions.Item label="单据数">{detail.line_count}</Descriptions.Item>
              <Descriptions.Item label="催收金额">{money(detail.total_amount)}</Descriptions.Item>
              <Descriptions.Item label="费用 / 利息">{money(detail.total_fee)} / {money(detail.total_interest)}</Descriptions.Item>
              <Descriptions.Item label="执行人">{detail.created_by_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>
            <Table
              rowKey="id"
              size="small"
              columns={lineColumns}
              dataSource={detail.lines || []}
              pagination={false}
            />
          </>
        ) : null}
      </Drawer>

      <Modal
        title={letterTitle}
        open={letterOpen}
        onCancel={() => setLetterOpen(false)}
        width={720}
        footer={[
          <Button key="copy" onClick={() => { navigator.clipboard?.writeText(letterText); message.success('已复制'); }}>
            复制正文
          </Button>,
          <Button key="close" type="primary" onClick={() => setLetterOpen(false)}>关闭</Button>,
        ]}
      >
        <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'inherit', margin: 0, maxHeight: 480, overflow: 'auto' }}>
          {letterText}
        </pre>
      </Modal>
    </div>
  );
};

export default DunningManagement;
