import React, { useState } from 'react';
import {
  Button, Card, DatePicker, Form, Input, Modal, Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { apiClient } from '../../services/apiClient';
import { usePagedList } from './shared';

const { TextArea } = Input;

const yuan = (cents: any) => (Number(cents || 0) / 100).toFixed(2);
const unixText = (value: any) => (Number(value || 0) > 0 ? dayjs.unix(Number(value)).format('YYYY-MM-DD HH:mm') : '-');

const TRADE_STATUS: Record<number, { color: string; text: string }> = {
  0: { color: 'orange', text: '待支付' },
  1: { color: 'green', text: '已支付' },
  2: { color: 'default', text: '已关闭' },
  3: { color: 'red', text: '已退款' },
};

const DIV_STATUS: Record<number, { color: string; text: string }> = {
  0: { color: 'orange', text: '待提交' },
  1: { color: 'blue', text: '已受理' },
  2: { color: 'cyan', text: '预分账成功' },
  3: { color: 'green', text: '分账成功' },
  4: { color: 'default', text: '无需分账' },
  9: { color: 'red', text: '失败' },
};

const splitCsvLine = (line: string): string[] => {
  const cells: string[] = [];
  let cur = '';
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"') {
        if (line[i + 1] === '"') {
          cur += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        cur += ch;
      }
    } else if (ch === '"') {
      quoted = true;
    } else if (ch === ',') {
      cells.push(cur);
      cur = '';
    } else {
      cur += ch;
    }
  }
  cells.push(cur);
  return cells.map((cell) => cell.trim());
};

const NUMERIC_KEYS = new Set(['direction', 'amount', 'fee', 'net_amount', 'balance']);
const DEFAULT_HEADERS = ['trade_date', 'direction', 'amount', 'fee', 'balance', 'counterparty', 'summary', 'serial_no'];

const parseImportText = (text: string): Record<string, any>[] => {
  const trimmed = text.trim();
  if (!trimmed) return [];
  if (trimmed.startsWith('[')) {
    const parsed = JSON.parse(trimmed);
    if (!Array.isArray(parsed)) throw new Error('JSON 需为对象数组');
    return parsed;
  }
  const lines = trimmed.split(/\r?\n/).filter((line) => line.trim());
  if (!lines.length) return [];
  const headers = splitCsvLine(lines[0]);
  const useHeader = headers.some((head) => head === 'trade_date' || head === 'amount');
  const keys = useHeader ? headers : DEFAULT_HEADERS;
  const body = useHeader ? lines.slice(1) : lines;
  return body.map((line) => {
    const cells = splitCsvLine(line);
    const row: Record<string, any> = {};
    keys.forEach((key, index) => {
      const raw = cells[index] ?? '';
      row[key] = NUMERIC_KEYS.has(key) ? Number(raw || 0) : raw;
    });
    return row;
  });
};

const TradeTab: React.FC = () => {
  const [status, setStatus] = useState<number | undefined>(undefined);
  const [keyword, setKeyword] = useState('');
  const [reloadToken, setReloadToken] = useState(0);
  const [actingId, setActingId] = useState<number | null>(null);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/ysepay-trades/', query),
    { status, search: keyword || undefined },
    reloadToken,
  );

  const doAction = async (row: any, action: 'deliver' | 'confirm') => {
    setActingId(row.id);
    try {
      await apiClient.post(`/water-split/ysepay-trades/${row.id}/${action}/`, {});
      message.success(action === 'deliver' ? '已标记发货' : '已确认收货');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    } finally {
      setActingId(null);
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          placeholder="支付状态"
          style={{ width: 140 }}
          value={status}
          onChange={setStatus}
          options={Object.entries(TRADE_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))}
        />
        <Input.Search
          allowClear
          placeholder="商户单号/交易流水/商城订单号"
          style={{ width: 280 }}
          onSearch={setKeyword}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1600 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '商户订单号', dataIndex: 'out_order_id', width: 190 },
          { title: '商城订单号', dataIndex: 'order_id_text', width: 190 },
          { title: '金额(元)', dataIndex: 'amount', width: 100, render: yuan },
          { title: '已退款(元)', dataIndex: 'refund_amount', width: 110, render: yuan },
          { title: '交易流水', dataIndex: 'trade_sn', width: 200 },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: number) => <Tag color={TRADE_STATUS[v]?.color}>{TRADE_STATUS[v]?.text || v}</Tag>,
          },
          {
            title: '发货', key: 'deliver', width: 150,
            render: (_: any, row: any) => {
              if (row.deliver_status === 1) return <Tag color="green">已发货 {unixText(row.deliver_time)}</Tag>;
              if (row.deliver_status === 2) return <Tag color="red">失败：{row.deliver_fail_msg || '-'}</Tag>;
              return <Tag color="default">未发货</Tag>;
            },
          },
          {
            title: '确认收货', dataIndex: 'confirm_time', width: 150,
            render: (v: any) => unixText(v),
          },
          { title: '创建时间', dataIndex: 'created_at', width: 170 },
          {
            title: '操作', key: 'action', width: 180,
            render: (_: any, row: any) => (
              <Space>
                <Popconfirm
                  title="确认标记该笔交易已发货？"
                  onConfirm={() => doAction(row, 'deliver')}
                  disabled={row.status !== 1}
                >
                  <Button size="small" loading={actingId === row.id} disabled={row.status !== 1 || row.deliver_status === 1}>
                    标记发货
                  </Button>
                </Popconfirm>
                <Button
                  size="small"
                  loading={actingId === row.id}
                  disabled={row.status !== 1 || Number(row.confirm_time) > 0}
                  onClick={() => doAction(row, 'confirm')}
                >
                  确认收货
                </Button>
              </Space>
            ),
          },
        ]}
      />
    </div>
  );
};

const DivTab: React.FC = () => {
  const [status, setStatus] = useState<number | undefined>(undefined);
  const [keyword, setKeyword] = useState('');
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-split/ysepay-div-logs/', query),
    { status, search: keyword || undefined },
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water-split/ysepay-div-logs/${editing.id}/result/`, values);
      message.success('分账结果已回填');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '回填失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          placeholder="分账状态"
          style={{ width: 140 }}
          value={status}
          onChange={setStatus}
          options={Object.entries(DIV_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))}
        />
        <Input.Search allowClear placeholder="商户订单号" style={{ width: 240 }} onSearch={setKeyword} />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1500 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '商户订单号', dataIndex: 'out_order_id', width: 190 },
          { title: '商城订单号', dataIndex: 'order_id_text', width: 190 },
          { title: '原单金额(元)', dataIndex: 'amount', width: 120, render: yuan },
          { title: '分账合计(元)', dataIndex: 'div_total', width: 120, render: yuan },
          {
            title: '状态', dataIndex: 'status', width: 110,
            render: (v: number) => <Tag color={DIV_STATUS[v]?.color}>{DIV_STATUS[v]?.text || v}</Tag>,
          },
          { title: '业务码', dataIndex: 'sub_code', width: 100 },
          { title: '业务信息', dataIndex: 'sub_msg', width: 200, ellipsis: true },
          { title: '跳过原因', dataIndex: 'skip_reason', width: 160, ellipsis: true },
          { title: '重试次数', dataIndex: 'retry_count', width: 90 },
          { title: '创建时间', dataIndex: 'created_at', width: 170 },
          {
            title: '操作', key: 'action', width: 110,
            render: (_: any, row: any) => (
              <Button
                type="link"
                size="small"
                onClick={() => {
                  setEditing(row);
                  form.setFieldsValue({ status: row.status, sub_code: row.sub_code, sub_msg: row.sub_msg });
                }}
              >
                回填结果
              </Button>
            ),
          },
        ]}
      />
      <Modal title="回填分账结果" open={!!editing} onOk={submit} onCancel={() => setEditing(null)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="status" label="分账状态" rules={[{ required: true }]}>
            <Select options={Object.entries(DIV_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))} />
          </Form.Item>
          <Form.Item name="sub_code" label="业务码"><Input /></Form.Item>
          <Form.Item name="sub_msg" label="业务信息"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const ImportTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();
  const batches = usePagedList(
    (query) => apiClient.get('/water-split/ysepay-bank-imports/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    let rows: Record<string, any>[];
    try {
      rows = parseImportText(values.rows_text || '');
    } catch (error: any) {
      message.error(`解析失败：${error?.message || '格式不正确'}`);
      return;
    }
    if (!rows.length) {
      message.error('没有可导入的流水行');
      return;
    }
    try {
      const res = await apiClient.post('/water-split/ysepay-bank-imports/import_rows/', {
        merc_id: values.merc_id,
        account_name: values.account_name || '',
        period: values.period || '',
        file_name: values.file_name || '粘贴导入',
        rows,
      });
      message.success(`导入成功，共 ${res.data?.statement_count || rows.length} 行`);
      setModalOpen(false);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '导入失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setModalOpen(true); form.resetFields(); }}>导入对账单</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={batches.loading}
        dataSource={batches.rows}
        scroll={{ x: 1200 }}
        pagination={{ current: batches.page, pageSize: 20, total: batches.total, onChange: batches.setPage }}
        columns={[
          { title: '批次ID', dataIndex: 'id', width: 80 },
          { title: '银盛商户号', dataIndex: 'merc_id', width: 160 },
          { title: '账户名称', dataIndex: 'account_name', width: 160 },
          { title: '账期', dataIndex: 'period', width: 100 },
          { title: '来源', dataIndex: 'source_type', width: 90, render: (v: number) => (v === 2 ? '手工录入' : '文件导入') },
          { title: '文件名', dataIndex: 'file_name', width: 180, ellipsis: true },
          { title: '有效行数', dataIndex: 'row_total', width: 90 },
          { title: '收入笔数', dataIndex: 'income_count', width: 90 },
          { title: '收入合计(元)', dataIndex: 'income_amount', width: 120, render: yuan },
          { title: '手续费(元)', dataIndex: 'fee_amount', width: 110, render: yuan },
          { title: '支出笔数', dataIndex: 'expense_count', width: 90 },
          { title: '支出合计(元)', dataIndex: 'expense_amount', width: 120, render: yuan },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: number) => <Tag color={v === 1 ? 'green' : 'default'}>{v === 1 ? '生效' : '已作废'}</Tag>,
          },
          { title: '导入时间', dataIndex: 'created_at', width: 170 },
        ]}
      />
      <Modal title="导入银行对账单" open={modalOpen} onOk={submit} onCancel={() => setModalOpen(false)} width={720} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="merc_id" label="银盛商户号" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="account_name" label="账户名称"><Input /></Form.Item>
          <Form.Item name="period" label="账期" tooltip="格式 YYYY-MM"><Input placeholder="2026-11" /></Form.Item>
          <Form.Item name="file_name" label="文件名"><Input placeholder="粘贴导入" /></Form.Item>
          <Form.Item
            name="rows_text"
            label="流水内容（CSV 或 JSON 数组）"
            rules={[{ required: true }]}
            tooltip="CSV 首行可为表头：trade_date,direction,amount,fee,balance,counterparty,summary,serial_no；金额单位为分"
          >
            <TextArea rows={10} placeholder={'trade_date,direction,amount,fee,balance,counterparty,summary,serial_no\n2026-11-20,1,10000,25,9975,财付通,收款,SN001'} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const StatementTab: React.FC = () => {
  const [mercId, setMercId] = useState('');
  const [tradeDate, setTradeDate] = useState('');
  const [direction, setDirection] = useState<number | undefined>(undefined);
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/ysepay-bank-statements/', query),
    { merc_id: mercId || undefined, trade_date: tradeDate || undefined, direction },
    reloadToken,
  );

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search allowClear placeholder="银盛商户号" style={{ width: 200 }} onSearch={setMercId} />
        <Input.Search allowClear placeholder="到账日期 YYYY-MM-DD" style={{ width: 220 }} onSearch={setTradeDate} />
        <Select
          allowClear
          placeholder="方向"
          style={{ width: 110 }}
          value={direction}
          onChange={setDirection}
          options={[{ value: 1, label: '收入' }, { value: 2, label: '支出' }]}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1400 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '批次', dataIndex: 'import_batch', width: 80 },
          { title: '商户号', dataIndex: 'merc_id', width: 160 },
          { title: '到账日期', dataIndex: 'trade_date', width: 110 },
          {
            title: '方向', dataIndex: 'direction', width: 80,
            render: (v: number) => <Tag color={v === 1 ? 'green' : 'red'}>{v === 1 ? '收入' : '支出'}</Tag>,
          },
          { title: '含费金额(元)', dataIndex: 'amount', width: 120, render: yuan },
          { title: '手续费(元)', dataIndex: 'fee', width: 110, render: yuan },
          { title: '净额(元)', dataIndex: 'net_amount', width: 110, render: yuan },
          { title: '余额(元)', dataIndex: 'balance', width: 120, render: yuan },
          { title: '对方户名', dataIndex: 'counterparty', width: 160, ellipsis: true },
          { title: '摘要', dataIndex: 'summary', width: 200, ellipsis: true },
          { title: '银行流水号', dataIndex: 'serial_no', width: 170 },
        ]}
      />
    </div>
  );
};

const MarkTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-split/ysepay-reconcile-marks/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      merc_id: values.merc_id,
      trade_date: values.trade_date ? values.trade_date.format('YYYY-MM-DD') : '',
      status: values.status,
      remark: values.remark || '',
      admin_id: 0,
    };
    try {
      if (editing?.id) {
        await apiClient.put(`/water-split/ysepay-reconcile-marks/${editing.id}/`, payload);
      } else {
        await apiClient.post('/water-split/ysepay-reconcile-marks/', payload);
      }
      message.success('差异标记已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增差异标记</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '银盛商户号', dataIndex: 'merc_id', width: 180 },
          { title: '对账日', dataIndex: 'trade_date', width: 120 },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: number) => <Tag color={v === 1 ? 'green' : 'default'}>{v === 1 ? '已核实' : '忽略'}</Tag>,
          },
          { title: '核实说明', dataIndex: 'remark', ellipsis: true },
          { title: '创建时间', dataIndex: 'created_at', width: 170 },
          {
            title: '操作', key: 'action', width: 90,
            render: (_: any, row: any) => (
              <Button
                type="link"
                size="small"
                onClick={() => {
                  setEditing(row);
                  form.setFieldsValue({
                    merc_id: row.merc_id,
                    trade_date: row.trade_date ? dayjs(row.trade_date) : undefined,
                    status: row.status,
                    remark: row.remark,
                  });
                }}
              >
                编辑
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title={editing?.id ? '编辑差异标记' : '新增差异标记'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: 1 }}>
          <Form.Item name="merc_id" label="银盛商户号" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="trade_date" label="对账日" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="状态" rules={[{ required: true }]}>
            <Select options={[{ value: 1, label: '已核实' }, { value: 2, label: '忽略' }]} />
          </Form.Item>
          <Form.Item name="remark" label="核实说明"><TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WaterBankReconcile: React.FC = () => (
  <Card title="银行对账" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'trades', label: '银盛交易', children: <TradeTab /> },
        { key: 'divs', label: '分账台账', children: <DivTab /> },
        { key: 'imports', label: '对账导入', children: <ImportTab /> },
        { key: 'statements', label: '对账单流水', children: <StatementTab /> },
        { key: 'marks', label: '差异标记', children: <MarkTab /> },
      ]}
    />
  </Card>
);

export default WaterBankReconcile;