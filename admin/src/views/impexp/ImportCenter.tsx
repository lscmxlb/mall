import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Descriptions, Drawer, Form, Input, Modal, Select, Space, Switch,
  Table, Tabs, Tag, Typography, Upload, message,
} from 'antd';
import {
  DownloadOutlined, PlusOutlined, ReloadOutlined, UploadOutlined,
} from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import Permission from '../../components/auth/Permission';
import { impexpApi } from '../../services/api';

const TARGETS: Record<string, string> = {
  partner: '往来单位', product: '商品', opening_stock: '期初库存',
};
const STATUS: Record<string, { text: string; color: string }> = {
  running: { text: '执行中', color: 'processing' },
  completed: { text: '已完成', color: 'success' },
  failed: { text: '失败', color: 'error' },
};
const EXPORTS = [
  { value: 'partner', label: '往来单位' },
  { value: 'product', label: '商品/SKU' },
  { value: 'stock', label: '库存' },
];

const tabFromPath = (path: string) => {
  if (path.includes('/impexp/runs')) return 'runs';
  if (path.includes('/impexp/export')) return 'export';
  return 'formats';
};

const ImportCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [formats, setFormats] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [exportTarget, setExportTarget] = useState('partner');

  const [formatModal, setFormatModal] = useState(false);
  const [formatForm] = Form.useForm();
  const [importModal, setImportModal] = useState(false);
  const [importForm] = Form.useForm();
  const [file, setFile] = useState<File | null>(null);
  const [detail, setDetail] = useState<any>(null);

  const loadFormats = async () => {
    setLoading(true);
    try {
      const [res, st] = await Promise.all([impexpApi.formats(), impexpApi.stats()]);
      setFormats(res.data?.results || []);
      setStats(st.data);
    } catch (e: any) { message.error(e?.message || '加载导入格式失败'); }
    finally { setLoading(false); }
  };
  const loadRuns = async () => {
    setLoading(true);
    try {
      const [res, st] = await Promise.all([impexpApi.runs(), impexpApi.stats()]);
      setRuns(res.data?.results || []);
      setStats(st.data);
    } catch (e: any) { message.error(e?.message || '加载导入记录失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => {
    if (tab === 'formats') loadFormats();
    else if (tab === 'runs') loadRuns();
    else if (!stats) loadFormats();
  }, [tab]);

  const saveFormat = async () => {
    const values = await formatForm.validateFields();
    try {
      await impexpApi.saveFormat({
        ...values,
        mapping: values.mapping_text ? JSON.parse(values.mapping_text) : {},
        defaults: values.defaults_text ? JSON.parse(values.defaults_text) : {},
      });
      setFormatModal(false);
      message.success('导入格式已保存');
      loadFormats();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '保存失败');
    }
  };

  const doImport = async () => {
    const values = await importForm.validateFields();
    try {
      const data = new FormData();
      data.append('format_id', String(values.format_id));
      if (file) data.append('file', file);
      else data.append('text', values.text || '');
      if (values.file_name) data.append('file_name', values.file_name);
      const res = await impexpApi.runImport(data);
      setImportModal(false);
      setFile(null);
      const row = res.data;
      if (row.status === 'completed') {
        message.success(`导入完成：成功 ${row.success_rows} / 失败 ${row.failed_rows}`);
      } else {
        message.warning(`导入失败：${row.error || '请查看逐行日志'}`);
      }
      setDetail(row);
      loadRuns();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '导入失败');
    }
  };

  const download = () => {
    window.open(`/api/impexp/export/?target=${exportTarget}`, '_blank');
  };

  const formatColumns = [
    { title: '编码', dataIndex: 'code', width: 170 },
    { title: '名称', dataIndex: 'name' },
    {
      title: '目标', dataIndex: 'target', width: 100,
      render: (v: string) => <Tag color="blue">{TARGETS[v] || v}</Tag>,
    },
    { title: '文件', dataIndex: 'file_type_display', width: 100 },
    {
      title: '表头', dataIndex: 'has_header', width: 70,
      render: (v: boolean) => (v ? '是' : '否'),
    },
    {
      title: '映射字段', dataIndex: 'mapping', width: 240,
      render: (v: Record<string, string>) => (
        <Typography.Text style={{ fontSize: 12 }} ellipsis>
          {Object.keys(v || {}).join(', ') || '同名表头'}
        </Typography.Text>
      ),
    },
    {
      title: '状态', dataIndex: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', width: 130,
      render: (_: any, row: any) => (
        <Space size="small">
          <Permission required="impexp:run:execute">
            <a onClick={() => {
              importForm.resetFields();
              importForm.setFieldsValue({ format_id: row.id });
              setFile(null);
              setImportModal(true);
            }}>导入</a>
          </Permission>
          <Permission required="impexp:format:manage">
            <a onClick={() => {
              formatForm.setFieldsValue({
                ...row,
                mapping_text: JSON.stringify(row.mapping || {}, null, 2),
                defaults_text: JSON.stringify(row.defaults || {}, null, 2),
              });
              setFormatModal(true);
            }}>编辑</a>
          </Permission>
        </Space>
      ),
    },
  ];

  const runColumns = [
    { title: '#', dataIndex: 'id', width: 70 },
    { title: '格式', dataIndex: 'format_code', width: 180 },
    {
      title: '目标', dataIndex: 'target', width: 100,
      render: (v: string) => TARGETS[v] || v,
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string) => {
        const m = STATUS[v] || { text: v, color: 'default' };
        return <Tag color={m.color}>{m.text}</Tag>;
      },
    },
    { title: '文件', dataIndex: 'file_name', ellipsis: true },
    { title: '总行', dataIndex: 'total_rows', width: 70 },
    { title: '成功', dataIndex: 'success_rows', width: 70 },
    {
      title: '失败', dataIndex: 'failed_rows', width: 70,
      render: (v: number) => (v ? <Tag color="red">{v}</Tag> : 0),
    },
    { title: '操作人', dataIndex: 'created_by_name', width: 100 },
    { title: '时间', dataIndex: 'started_at', width: 170 },
    {
      title: '操作', width: 70,
      render: (_: any, row: any) => <a onClick={() => setDetail(row)}>日志</a>,
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        {stats && (
          <Space size="middle">
            <Tag color="blue">启用格式 {stats.formats}</Tag>
            <Tag>导入批次 {stats.runs}</Tag>
            <Tag color="green">成功行 {stats.success_rows}</Tag>
            <Tag color="red">失败行 {stats.failed_rows}</Tag>
          </Space>
        )}
      </Space>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'formats',
            label: '导入格式',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Permission required="impexp:format:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      formatForm.resetFields();
                      formatForm.setFieldsValue({
                        target: 'partner', file_type: 'csv', delimiter: ',',
                        has_header: true, mapping_text: '{\n  "name": "名称"\n}',
                        defaults_text: '{}',
                      });
                      setFormatModal(true);
                    }}>新建格式</Button>
                  </Permission>
                  <Button icon={<ReloadOutlined />} onClick={loadFormats}>刷新</Button>
                </Space>
                <Table
                  rowKey="id" size="small" loading={loading}
                  columns={formatColumns as any} dataSource={formats}
                  pagination={false} scroll={{ x: 1100 }}
                />
              </>
            ),
          },
          {
            key: 'runs',
            label: '导入记录',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Button icon={<ReloadOutlined />} onClick={loadRuns}>刷新</Button>
                </Space>
                <Table
                  rowKey="id" size="small" loading={loading}
                  columns={runColumns as any} dataSource={runs}
                  pagination={false} scroll={{ x: 1200 }}
                />
              </>
            ),
          },
          {
            key: 'export',
            label: '数据导出',
            children: (
              <Space direction="vertical" size="middle">
                <Alert
                  type="info" showIcon
                  message="导出 CSV（UTF-8 BOM，Excel 可直接打开）；按当前数据权限范围全量导出。"
                />
                <Space>
                  <Select
                    style={{ width: 180 }} value={exportTarget}
                    options={EXPORTS} onChange={setExportTarget}
                  />
                  <Permission required="impexp:export:view">
                    <Button type="primary" icon={<DownloadOutlined />} onClick={download}>
                      导出 CSV
                    </Button>
                  </Permission>
                </Space>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="导入格式" open={formatModal} onOk={saveFormat} width={760}
        onCancel={() => setFormatModal(false)} destroyOnClose
      >
        <Form form={formatForm} layout="vertical">
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="code" label="格式编码" rules={[{ required: true }]} style={{ width: 200 }}>
              <Input placeholder="PARTNER_STD" />
            </Form.Item>
            <Form.Item name="name" label="名称" rules={[{ required: true }]} style={{ width: 260 }}>
              <Input />
            </Form.Item>
            <Form.Item name="target" label="导入目标" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select options={Object.entries(TARGETS).map(([value, label]) => ({ value, label }))} />
            </Form.Item>
          </Space>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="file_type" label="文件类型" style={{ width: 150 }}>
              <Select options={[{ value: 'csv', label: 'CSV' }, { value: 'xlsx', label: 'Excel' }]} />
            </Form.Item>
            <Form.Item name="delimiter" label="CSV 分隔符" style={{ width: 120 }}>
              <Input maxLength={1} />
            </Form.Item>
            <Form.Item name="has_header" label="首行表头" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
          <Form.Item
            name="mapping_text" label="字段映射（JSON）"
            extra='{"目标字段": "源列名或1基序号"}，如 {"name": "名称", "code": 1}'
          >
            <Input.TextArea rows={6} style={{ fontFamily: 'monospace' }} />
          </Form.Item>
          <Form.Item name="defaults_text" label="默认值（JSON）"
            extra='源文件缺列时兜底，如 {"type": "customer"}'>
            <Input.TextArea rows={3} style={{ fontFamily: 'monospace' }} />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="执行导入" open={importModal} onOk={doImport} width={680}
        onCancel={() => { setImportModal(false); setFile(null); }} destroyOnClose
      >
        <Form form={importForm} layout="vertical">
          <Form.Item name="format_id" label="导入格式" rules={[{ required: true }]}>
            <Select
              options={formats.filter((f) => f.is_active).map((f) => ({
                value: f.id, label: `${f.code} · ${f.name}（${TARGETS[f.target]}）`,
              }))}
            />
          </Form.Item>
          <Form.Item label="上传文件">
            <Upload
              beforeUpload={(f) => { setFile(f); return false; }}
              onRemove={() => setFile(null)}
              maxCount={1}
              accept=".csv,.xlsx"
            >
              <Button icon={<UploadOutlined />}>选择 CSV / Excel</Button>
            </Upload>
          </Form.Item>
          <Form.Item style={{ marginTop: 12 }}>
            <Typography.Text type="secondary">
              未上传文件时可直接粘贴 CSV 内容：
            </Typography.Text>
          </Form.Item>
          <Form.Item name="text">
            <Input.TextArea rows={6} style={{ fontFamily: 'monospace' }}
              placeholder="名称,税号,联系人&#10;示例供应商,TAX001,张三" />
          </Form.Item>
          <Form.Item name="file_name" label="文件名（可选）">
            <Input maxLength={200} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `导入记录 #${detail.id}` : '导入记录'}
        open={!!detail} width={720} onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={2} style={{ marginBottom: 12 }}>
              <Descriptions.Item label="格式">{detail.format_code}</Descriptions.Item>
              <Descriptions.Item label="状态">{STATUS[detail.status]?.text || detail.status}</Descriptions.Item>
              <Descriptions.Item label="文件">{detail.file_name || '（粘贴内容）'}</Descriptions.Item>
              <Descriptions.Item label="总/成功/失败">
                {detail.total_rows} / {detail.success_rows} / {detail.failed_rows}
              </Descriptions.Item>
              {detail.error && (
                <Descriptions.Item label="错误" span={2}>{detail.error}</Descriptions.Item>
              )}
            </Descriptions>
            <Typography.Paragraph copyable={{ text: detail.log || '' }} style={{ marginBottom: 8 }}>
              逐行日志
            </Typography.Paragraph>
            <pre style={{ maxHeight: 420, overflow: 'auto', fontSize: 12, background: '#fafafa', padding: 12 }}>
              {detail.log || '（无）'}
            </pre>
          </>
        )}
      </Drawer>
    </div>
  );
};

export default ImportCenter;
