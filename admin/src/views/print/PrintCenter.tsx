import React, { useEffect, useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, message, Modal, Popconfirm, Select,
  Space, Switch, Table, Tabs, Tag,
} from 'antd';
import { DeleteOutlined, EditOutlined, MinusCircleOutlined, PlusOutlined, PrinterOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { printApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const DOC_TYPE_OPTIONS = [
  { value: 'sales_invoice', label: '销售发票' },
  { value: 'purchase_order', label: '采购订单' },
  { value: 'delivery_note', label: '送货单' },
  { value: 'stock_count', label: '盘点单' },
  { value: 'payment_voucher', label: '收款凭证' },
  { value: 'dunning_letter', label: '催收函' },
  { value: 'pos_receipt', label: 'POS 小票' },
  { value: 'generic', label: '通用单据' },
];

const PAPER_OPTIONS = [
  { value: 'A4', label: 'A4' },
  { value: 'A5', label: 'A5' },
  { value: 'R80', label: '80mm 热敏纸' },
];

const SECTION_OPTIONS = [
  { value: 'header', label: '表头' },
  { value: 'line', label: '明细列' },
  { value: 'footer', label: '页脚' },
];

const ITEM_TYPE_OPTIONS = [
  { value: 'text', label: '文本' },
  { value: 'amount', label: '金额' },
  { value: 'date', label: '日期' },
  { value: 'barcode', label: '条码' },
  { value: 'qrcode', label: '二维码' },
];

const PrintCenter: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'formats' | 'archives'>('formats');
  const [formats, setFormats] = useState<any[]>([]);
  const [archives, setArchives] = useState<any[]>([]);
  const [archiveCount, setArchiveCount] = useState(0);
  const [archivePage, setArchivePage] = useState(1);
  const [archiveKeyword, setArchiveKeyword] = useState('');
  const [loading, setLoading] = useState(false);

  const [formatModal, setFormatModal] = useState(false);
  const [editingFormat, setEditingFormat] = useState<any>(null);
  const [formatForm] = Form.useForm();

  const [printModal, setPrintModal] = useState(false);
  const [printForm] = Form.useForm();
  const [previewHtml, setPreviewHtml] = useState('');
  const [previewVisible, setPreviewVisible] = useState(false);

  const fetchFormats = async () => {
    setLoading(true);
    try {
      const res = await printApi.listFormats();
      setFormats(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载模板失败');
    }
    setLoading(false);
  };

  const fetchArchives = async (page = 1, keyword = archiveKeyword) => {
    setLoading(true);
    try {
      const res = await printApi.listArchives({ page, page_size: 10, keyword: keyword || undefined });
      setArchives(res.data?.results || []);
      setArchiveCount(res.data?.count || 0);
      setArchivePage(page);
    } catch (e: any) {
      message.error(e?.message || '加载归档失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchFormats(); }, []);

  const openFormatCreate = () => {
    setEditingFormat(null);
    formatForm.resetFields();
    formatForm.setFieldsValue({
      paper_size: 'A4', orientation: 'portrait', is_active: true, is_default: false,
      show_barcode: true, show_qrcode: true,
      items: [
        { section: 'header', seq: 1, label: '单据号', field: 'doc_no', item_type: 'text', align: 'left', font_size: 9 },
        { section: 'line', seq: 1, label: '品名', field: 'item', item_type: 'text', align: 'left', font_size: 9 },
        { section: 'line', seq: 2, label: '数量', field: 'quantity', item_type: 'text', align: 'right', font_size: 9 },
        { section: 'line', seq: 3, label: '金额', field: 'amount', item_type: 'amount', align: 'right', font_size: 9 },
      ],
    });
    setFormatModal(true);
  };

  const openFormatEdit = (record: any) => {
    setEditingFormat(record);
    formatForm.setFieldsValue({
      ...record,
      items: (record.items || []).map((item: any) => ({ ...item, width_mm: Number(item.width_mm || 0) })),
    });
    setFormatModal(true);
  };

  const submitFormat = async () => {
    const values = await formatForm.validateFields();
    try {
      if (editingFormat) {
        await printApi.updateFormat(editingFormat.id, values);
        message.success('模板已更新');
      } else {
        await printApi.createFormat(values);
        message.success('模板已创建');
      }
      setFormatModal(false);
      fetchFormats();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const deleteFormat = async (record: any) => {
    try {
      await printApi.deleteFormat(record.id);
      message.success('模板已删除');
      fetchFormats();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openPrint = () => {
    printForm.resetFields();
    setPrintModal(true);
  };

  const preview = async () => {
    const values = await printForm.validateFields();
    try {
      const res = await printApi.renderHtml(values);
      setPreviewHtml(res.data?.html || '');
      setPreviewVisible(true);
    } catch (e: any) {
      message.error(e?.message || '预览失败');
    }
  };

  const archive = async () => {
    const values = await printForm.validateFields();
    try {
      const res = await printApi.archive(values);
      message.success(`已归档：${res.data?.archive_no}`);
      setPrintModal(false);
      if (activeTab === 'archives') fetchArchives(1);
    } catch (e: any) {
      message.error(e?.message || '归档失败');
    }
  };

  const columns = [
    { title: '模板编码', dataIndex: 'code', key: 'code', width: 150 },
    { title: '模板名称', dataIndex: 'name', key: 'name' },
    { title: '单据类型', dataIndex: 'doc_type_display', key: 'doc_type_display', width: 110 },
    { title: '纸张', dataIndex: 'paper_size', key: 'paper_size', width: 80 },
    {
      title: '默认', dataIndex: 'is_default', key: 'is_default', width: 70,
      render: (v: boolean) => (v ? <Tag color="gold">默认</Tag> : '-'),
    },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '字段数', key: 'items', width: 80, render: (_: any, r: any) => (r.items || []).length },
    {
      title: '操作', key: 'action', width: 160,
      render: (_: any, record: any) => (
        <Space size="small">
          <Permission required="print:format:manage">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openFormatEdit(record)}>编辑</Button>
            <Popconfirm title="删除该模板？" onConfirm={() => deleteFormat(record)}>
              <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const archiveColumns = [
    { title: '归档号', dataIndex: 'archive_no', key: 'archive_no', width: 190 },
    { title: '单据类型', dataIndex: 'doc_type', key: 'doc_type', width: 120 },
    { title: '单据号', dataIndex: 'doc_no', key: 'doc_no' },
    { title: '模板', dataIndex: 'format_name', key: 'format_name' },
    { title: '大小', dataIndex: 'file_size', key: 'file_size', width: 90, render: (v: number) => `${(v / 1024).toFixed(1)} KB` },
    { title: '打印人', dataIndex: 'created_by_name', key: 'created_by_name', width: 100, render: (v: string) => v || '-' },
    {
      title: '时间', dataIndex: 'created_at', key: 'created_at', width: 160,
      render: (v: string) => dayjs(v).format('YYYY-MM-DD HH:mm'),
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, record: any) => (
        <a href={printApi.archiveDownloadUrl(record.id)} target="_blank" rel="noreferrer">下载 PDF</a>
      ),
    },
  ];

  return (
    <div>
      <Card
        title="打印中心"
        style={{ margin: '16px 0' }}
        extra={<Button type="primary" icon={<PrinterOutlined />} onClick={openPrint}>打印/归档</Button>}
      >
        <Tabs
          activeKey={activeTab}
          onChange={(key) => {
            const tab = key as 'formats' | 'archives';
            setActiveTab(tab);
            if (tab === 'archives') fetchArchives(1);
          }}
          items={[
            {
              key: 'formats',
              label: '打印模板',
              children: (
                <>
                  <Space style={{ marginBottom: 16 }}>
                    <Permission required="print:format:manage">
                      <Button type="primary" icon={<PlusOutlined />} onClick={openFormatCreate}>新增模板</Button>
                    </Permission>
                  </Space>
                  <Table
                    rowKey="id"
                    loading={loading}
                    columns={columns as any}
                    dataSource={formats}
                    pagination={false}
                  />
                </>
              ),
            },
            {
              key: 'archives',
              label: '打印归档',
              children: (
                <>
                  <Space style={{ marginBottom: 16 }}>
                    <Input.Search
                      placeholder="按单据号搜索"
                      allowClear
                      style={{ width: 240 }}
                      value={archiveKeyword}
                      onChange={(e) => setArchiveKeyword(e.target.value)}
                      onSearch={(value) => fetchArchives(1, value)}
                    />
                  </Space>
                  <Table
                    rowKey="id"
                    loading={loading}
                    columns={archiveColumns as any}
                    dataSource={archives}
                    pagination={{
                      current: archivePage, pageSize: 10, total: archiveCount,
                      onChange: (p) => fetchArchives(p),
                    }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editingFormat ? '编辑打印模板' : '新增打印模板'}
        open={formatModal}
        onCancel={() => setFormatModal(false)}
        onOk={submitFormat}
        width={860}
        okText="保存"
      >
        <Form form={formatForm} layout="vertical">
          <Space wrap>
            <Form.Item name="code" label="模板编码" rules={[{ required: true }]} style={{ width: 180 }}>
              <Input placeholder="如 sales_invoice_cn" />
            </Form.Item>
            <Form.Item name="name" label="模板名称" rules={[{ required: true }]} style={{ width: 200 }}>
              <Input />
            </Form.Item>
            <Form.Item name="doc_type" label="单据类型" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select options={DOC_TYPE_OPTIONS} />
            </Form.Item>
            <Form.Item name="title" label="打印标题" style={{ width: 200 }}>
              <Input />
            </Form.Item>
            <Form.Item name="paper_size" label="纸张" style={{ width: 150 }}>
              <Select options={PAPER_OPTIONS} />
            </Form.Item>
            <Form.Item name="orientation" label="方向" style={{ width: 110 }}>
              <Select options={[{ value: 'portrait', label: '纵向' }, { value: 'landscape', label: '横向' }]} />
            </Form.Item>
            <Form.Item name="is_default" label="默认模板" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="show_barcode" label="条码" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="show_qrcode" label="二维码" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
          <Form.Item name="footer_note" label="页脚说明">
            <Input />
          </Form.Item>

          <div style={{ fontWeight: 500, marginBottom: 8 }}>字段配置</div>
          <Form.List name="items">
            {(fields, { add, remove }) => (
              <>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" wrap style={{ marginBottom: 6 }}>
                    <Form.Item name={[field.name, 'section']} style={{ width: 105 }}>
                      <Select options={SECTION_OPTIONS} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'seq']} style={{ width: 70 }}>
                      <InputNumber min={1} placeholder="序" style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'label']}
                      rules={[{ required: true, message: '标签' }]}
                      style={{ width: 130 }}
                    >
                      <Input placeholder="标签" />
                    </Form.Item>
                    <Form.Item name={[field.name, 'field']} style={{ width: 160 }}>
                      <Input placeholder="字段路径" />
                    </Form.Item>
                    <Form.Item name={[field.name, 'item_type']} style={{ width: 110 }}>
                      <Select options={ITEM_TYPE_OPTIONS} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'width_mm']} style={{ width: 90 }}>
                      <InputNumber min={0} placeholder="列宽" style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'align']} style={{ width: 100 }}>
                      <Select options={[{ value: 'left', label: '左' }, { value: 'center', label: '中' }, { value: 'right', label: '右' }]} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'font_size']} style={{ width: 70 }}>
                      <InputNumber min={6} max={24} placeholder="字号" style={{ width: '100%' }} />
                    </Form.Item>
                    <MinusCircleOutlined onClick={() => remove(field.name)} />
                  </Space>
                ))}
                <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add({ section: 'header', seq: fields.length + 1, label: '', field: '', item_type: 'text', align: 'left', font_size: 9 })}>
                  添加字段
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Modal
        title="打印 / 归档"
        open={printModal}
        onCancel={() => setPrintModal(false)}
        footer={[
          <Button key="preview" onClick={preview}>HTML 预览</Button>,
          <Button key="archive" type="primary" onClick={archive}>生成 PDF 归档</Button>,
          <Button key="close" onClick={() => setPrintModal(false)}>关闭</Button>,
        ]}
      >
        <Form form={printForm} layout="vertical">
          <Form.Item name="doc_type" label="单据类型" rules={[{ required: true }]}>
            <Select options={DOC_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="object_id" label="单据 ID" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="format_id" label="模板（留空用默认）">
            <Select allowClear options={formats.map((fmt) => ({ value: fmt.id, label: `${fmt.name}（${fmt.paper_size}）` }))} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="HTML 预览"
        open={previewVisible}
        onCancel={() => setPreviewVisible(false)}
        footer={<Button onClick={() => setPreviewVisible(false)}>关闭</Button>}
        width={900}
      >
        <iframe
          title="print-preview"
          srcDoc={previewHtml}
          style={{ width: '100%', height: 560, border: '1px solid #eee' }}
        />
      </Modal>
    </div>
  );
};

export default PrintCenter;
