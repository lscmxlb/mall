// M6-3 质量管理：质检单（化验/扣罚）与质检标准（指标奖罚模板）
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Checkbox, Descriptions, Drawer, Dropdown, Form, Input, InputNumber,
  Modal, Popconfirm, Select, Space, Switch, Table, Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined, MinusCircleOutlined,
  PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const CONCLUSION: Record<string, { label: string; color: string }> = {
  pass: { label: '合格', color: 'green' },
  downgrade: { label: '降级', color: 'orange' },
  reject: { label: '拒收', color: 'red' },
};

const INSPECTION_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待取样', color: 'default' },
  sampled: { label: '已取样', color: 'blue' },
  testing: { label: '化验中', color: 'processing' },
  confirmed: { label: '已确认', color: 'green' },
  rejected: { label: '已拒收', color: 'red' },
};

const DIRECTION = [
  { value: 'higher', label: '越高越好' },
  { value: 'lower', label: '越低越好' },
];

const tag = (map: Record<string, { label: string; color: string }>, value: string, display?: string) => (
  <Tag color={map[value]?.color || 'default'}>{display || map[value]?.label || value || '-'}</Tag>
);

const QualityManagement: React.FC = () => {
  const [meta, setMeta] = useState<any>({});
  const [inspections, setInspections] = useState<any[]>([]);
  const [inspectionCount, setInspectionCount] = useState(0);
  const [inspectionPage, setInspectionPage] = useState(1);
  const [inspectionLoading, setInspectionLoading] = useState(false);
  const [inspectionFilter, setInspectionFilter] = useState<Record<string, any>>({});
  const [inspectionKeyword, setInspectionKeyword] = useState('');

  const [standards, setStandards] = useState<any[]>([]);
  const [standardCount, setStandardCount] = useState(0);
  const [standardPage, setStandardPage] = useState(1);
  const [standardLoading, setStandardLoading] = useState(false);
  const [standardKeyword, setStandardKeyword] = useState('');

  const [orders, setOrders] = useState<any[]>([]);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [inspectionOpen, setInspectionOpen] = useState(false);
  const [editingInspection, setEditingInspection] = useState<any>(null);
  const [inspectionForm] = Form.useForm();

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirming, setConfirming] = useState<any>(null);
  const [confirmForm] = Form.useForm();

  const [standardOpen, setStandardOpen] = useState(false);
  const [editingStandard, setEditingStandard] = useState<any>(null);
  const [standardForm] = Form.useForm();
  const [presets, setPresets] = useState<any[]>([]);

  const standardOptions = useMemo(
    () => (meta.quality_standards || []).map((s: any) => ({
      value: s.id, label: `${s.name} v${s.version}`,
    })),
    [meta],
  );
  const orderOptions = useMemo(
    () => orders.map((o: any) => ({
      value: o.id,
      label: `${o.doc_no}（${o.contract_no || '-'}）${o.sku_code || ''} ${money(o.actual_qty || 0)}${o.uom_symbol || ''}`,
    })),
    [orders],
  );
  const skuOptions = useMemo(
    () => (meta.skus || []).map((s: any) => ({
      value: s.id, label: `${s.code} ${s.name}`,
    })),
    [meta],
  );

  const loadBase = async () => {
    try {
      const [metaRes, orderRes] = await Promise.all([
        tradeApi.meta(),
        tradeApi.deliveryOrders({ page_size: 200, status: 'weighing_out,signed,settled' }),
      ]);
      setMeta(metaRes.data || {});
      setOrders(orderRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadInspections = async (p = 1, f = inspectionFilter, q = inspectionKeyword) => {
    setInspectionLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.qualityInspections(params);
      setInspections(res.data?.results || []);
      setInspectionCount(res.data?.count || 0);
      setInspectionPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载质检单失败');
    } finally {
      setInspectionLoading(false);
    }
  };

  const loadStandards = async (p = 1, q = standardKeyword) => {
    setStandardLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.qualityStandards(params);
      setStandards(res.data?.results || []);
      setStandardCount(res.data?.count || 0);
      setStandardPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载质检标准失败');
    } finally {
      setStandardLoading(false);
    }
  };

  const loadPresets = async () => {
    try {
      const res = await tradeApi.qualityStandardPresets();
      setPresets(res.data?.results || []);
    } catch {
      setPresets([]);
    }
  };

  useEffect(() => {
    loadBase();
    loadInspections(1);
    loadStandards(1);
    loadPresets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshDetail = async () => {
    if (!detail) return;
    try {
      const res = await tradeApi.qualityInspection(detail.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '刷新详情失败');
    }
  };

  const openInspectionCreate = () => {
    setEditingInspection(null);
    inspectionForm.resetFields();
    inspectionForm.setFieldsValue({
      conclusion: 'pass',
      results: [{ code: 'ash', name: '灰分', value: undefined }],
    });
    setInspectionOpen(true);
  };

  const openInspectionEdit = (record: any) => {
    setEditingInspection(record);
    inspectionForm.resetFields();
    inspectionForm.setFieldsValue({
      standard_id: record.standard || undefined,
      sample_no: record.sample_no,
      conclusion: record.conclusion,
      results: (record.results || []).map((r: any) => ({ ...r })),
      note: record.note,
    });
    setInspectionOpen(true);
  };

  const submitInspection = async () => {
    const values = await inspectionForm.validateFields();
    const rows = (values.results || []).filter((r: any) => r && r.code);
    try {
      if (editingInspection) {
        await tradeApi.updateQualityInspection(editingInspection.id, {
          standard_id: values.standard_id ?? null,
          sample_no: values.sample_no || '',
          conclusion: values.conclusion,
          results: rows,
          note: values.note || '',
        });
        message.success('质检单已更新');
      } else {
        await tradeApi.createQualityInspection({
          delivery_order_id: values.delivery_order_id,
          standard_id: values.standard_id ?? null,
          sample_no: values.sample_no || '',
          conclusion: values.conclusion,
          results: rows,
          note: values.note || '',
        });
        message.success('质检单已创建');
      }
      setInspectionOpen(false);
      loadInspections(editingInspection ? inspectionPage : 1);
      loadBase();
      if (detail) refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openConfirm = (record: any) => {
    setConfirming(record);
    confirmForm.resetFields();
    setConfirmOpen(true);
  };

  const submitConfirm = async () => {
    if (!confirming) return;
    const values = await confirmForm.validateFields();
    try {
      const res = await tradeApi.qualityInspectionAction(confirming.id, 'confirm', {
        qty: values.qty ?? null,
        price: values.price ?? null,
      });
      message.success('质检已确认');
      setConfirmOpen(false);
      loadInspections(inspectionPage);
      if (detail?.id === res.data?.id) setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '确认失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    try {
      const res = await tradeApi.qualityInspection(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const openStandardCreate = () => {
    setEditingStandard(null);
    standardForm.resetFields();
    standardForm.setFieldsValue({
      version: '1.0', is_active: true,
      indicators: [{
        code: 'ash', name: '灰分', unit: '%', direction: 'lower',
        min: 0, max: 0, target: 0, penalty_rate: 0, bonus_rate: 0,
      }],
    });
    setStandardOpen(true);
  };

  const openStandardFromPreset = (preset: any) => {
    setEditingStandard(null);
    standardForm.resetFields();
    standardForm.setFieldsValue({
      name: preset.name,
      version: '1.0',
      is_active: true,
      note: preset.description || '',
      indicators: (preset.indicators || []).map((row: any) => ({
        ...row,
        min: row.min === null ? undefined : Number(row.min),
        max: row.max === null ? undefined : Number(row.max),
        target: row.target === null ? undefined : Number(row.target),
        penalty_rate: Number(row.penalty_rate || 0),
        bonus_rate: Number(row.bonus_rate || 0),
      })),
    });
    setStandardOpen(true);
  };

  const openStandardEdit = (record: any) => {
    setEditingStandard(record);
    standardForm.resetFields();
    standardForm.setFieldsValue({
      name: record.name,
      version: record.version,
      sku_id: record.sku || undefined,
      is_active: record.is_active,
      note: record.note,
      indicators: (record.indicators || []).map((row: any) => ({
        ...row,
        min: row.min === null ? undefined : Number(row.min),
        max: row.max === null ? undefined : Number(row.max),
        target: row.target === null ? undefined : Number(row.target),
        penalty_rate: Number(row.penalty_rate || 0),
        bonus_rate: Number(row.bonus_rate || 0),
      })),
    });
    setStandardOpen(true);
  };

  const submitStandard = async () => {
    const values = await standardForm.validateFields();
    const indicators = (values.indicators || []).filter((r: any) => r && r.code);
    const payload: Record<string, any> = {
      name: values.name,
      version: values.version || '1.0',
      sku_id: values.sku_id ?? null,
      is_active: values.is_active !== false,
      note: values.note || '',
      indicators: indicators.map((r: any) => ({
        code: r.code, name: r.name || r.code, unit: r.unit || '',
        min: r.min ?? null, max: r.max ?? null, target: r.target ?? null,
        direction: r.direction || 'higher',
        penalty_rate: r.penalty_rate ?? 0, bonus_rate: r.bonus_rate ?? 0,
      })),
    };
    try {
      if (editingStandard) {
        await tradeApi.updateQualityStandard(editingStandard.id, payload);
        message.success('质检标准已更新');
      } else {
        await tradeApi.createQualityStandard(payload);
        message.success('质检标准已创建');
      }
      setStandardOpen(false);
      loadStandards(editingStandard ? standardPage : 1);
      loadBase();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeStandard = async (record: any) => {
    try {
      await tradeApi.deleteQualityStandard(record.id);
      message.success('质检标准已删除');
      loadStandards(1);
      loadBase();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const toggleStandard = async (record: any, active: boolean) => {
    try {
      await tradeApi.updateQualityStandard(record.id, { is_active: active });
      message.success(active ? '已启用' : '已停用');
      loadStandards(standardPage);
      loadBase();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const inspectionColumns = [
    { title: '质检单号', dataIndex: 'inspection_no', width: 160 },
    { title: '提货单', dataIndex: 'delivery_doc_no', width: 150 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '物料', dataIndex: 'sku_code', width: 120 },
    {
      title: '结论', dataIndex: 'conclusion', width: 100,
      render: (v: string, row: any) => tag(CONCLUSION, v, row.conclusion_display),
    },
    {
      title: '质量调整额', dataIndex: 'adjust_amount', width: 130, align: 'right' as const,
      render: (v: string) => (
        <span style={{ color: Number(v) < 0 ? '#cf1322' : Number(v) > 0 ? '#3f8600' : undefined }}>
          {money(v)}
        </span>
      ),
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(INSPECTION_STATUS, v, row.status_display),
    },
    { title: '样品号', dataIndex: 'sample_no', width: 120, ellipsis: true },
    { title: '化验员', dataIndex: 'inspector_name', width: 110 },
    { title: '化验时间', dataIndex: 'inspected_at', width: 170 },
    {
      title: '操作', width: 200, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size={4}>
          <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(row)}>详情</Button>
          {['pending', 'sampled', 'testing'].includes(row.status) && (
            <Permission required="trade:quality:inspect">
              <Button size="small" icon={<EditOutlined />} onClick={() => openInspectionEdit(row)}>编辑</Button>
            </Permission>
          )}
          {['pending', 'sampled', 'testing'].includes(row.status) && (
            <Permission required="trade:quality:confirm">
              <Button size="small" type="primary" icon={<CheckCircleOutlined />}
                onClick={() => openConfirm(row)}>确认</Button>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  const standardColumns = [
    { title: '标准名称', dataIndex: 'name', width: 200 },
    { title: '版本', dataIndex: 'version', width: 90 },
    {
      title: '适用物料', dataIndex: 'sku_name', width: 160,
      render: (v: string, row: any) => (row.sku_code ? `${row.sku_code} ${v || ''}` : '通用'),
    },
    {
      title: '指标数', dataIndex: 'indicators', width: 90, align: 'center' as const,
      render: (v: any[]) => (v || []).length,
    },
    {
      title: '启用', dataIndex: 'is_active', width: 90,
      render: (v: boolean, row: any) => (
        <Permission required="trade:quality:manage">
          <Switch size="small" checked={v} onChange={(checked) => toggleStandard(row, checked)} />
        </Permission>
      ),
    },
    { title: '备注', dataIndex: 'note', ellipsis: true },
    { title: '更新时间', dataIndex: 'updated_at', width: 170 },
    {
      title: '操作', width: 160, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Permission required="trade:quality:manage">
          <Space size={4}>
            <Button size="small" icon={<EditOutlined />} onClick={() => openStandardEdit(row)}>编辑</Button>
            <Popconfirm title="删除该质检标准？" onConfirm={() => removeStandard(row)}>
              <Button size="small" danger icon={<DeleteOutlined />} />
            </Popconfirm>
          </Space>
        </Permission>
      ),
    },
  ];

  const inspectionsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="质检单/样品号/提货单" style={{ width: 240 }}
          value={inspectionKeyword}
          onChange={(e) => setInspectionKeyword(e.target.value)}
          onSearch={() => loadInspections(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 130 }}
          options={Object.entries(INSPECTION_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...inspectionFilter, status: value };
            setInspectionFilter(next);
            loadInspections(1, next);
          }}
        />
        <Select
          allowClear placeholder="结论" style={{ width: 120 }}
          options={Object.entries(CONCLUSION).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...inspectionFilter, conclusion: value };
            setInspectionFilter(next);
            loadInspections(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => { loadInspections(inspectionPage); loadBase(); }}>
          刷新
        </Button>
        <Permission required="trade:quality:inspect">
          <Button type="primary" icon={<PlusOutlined />} onClick={openInspectionCreate}>新建质检单</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={inspectionLoading}
        columns={inspectionColumns}
        dataSource={inspections}
        scroll={{ x: 1500 }}
        pagination={{
          current: inspectionPage, total: inspectionCount, pageSize: 20,
          showTotal: (t) => `共 ${t} 条`, onChange: (p) => loadInspections(p),
        }}
      />
    </>
  );

  const standardsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="标准名称/物料编码" style={{ width: 240 }}
          value={standardKeyword}
          onChange={(e) => setStandardKeyword(e.target.value)}
          onSearch={() => loadStandards(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadStandards(standardPage)}>刷新</Button>
        <Permission required="trade:quality:manage">
          <Dropdown
            menu={{
              items: presets.map((preset) => ({
                key: preset.key,
                label: `${preset.name} · ${preset.description || ''}`,
                onClick: () => openStandardFromPreset(preset),
              })),
              disabled: !presets.length,
            }}
          >
            <Button disabled={!presets.length}>行业模板</Button>
          </Dropdown>
        </Permission>
        <Permission required="trade:quality:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openStandardCreate}>新建质检标准</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={standardLoading}
        columns={standardColumns}
        dataSource={standards}
        scroll={{ x: 1200 }}
        pagination={{
          current: standardPage, total: standardCount, pageSize: 20,
          showTotal: (t) => `共 ${t} 条`, onChange: (p) => loadStandards(p),
        }}
      />
    </>
  );

  return (
    <div>
      <Tabs
        defaultActiveKey="inspections"
        items={[
          { key: 'inspections', label: '质检单', children: inspectionsTab },
          { key: 'standards', label: '质检标准', children: standardsTab },
        ]}
      />

      <Drawer
        title={detail ? `质检单 ${detail.inspection_no}` : '质检单详情'}
        open={detailOpen}
        width={900}
        onClose={() => setDetailOpen(false)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="提货单">{detail.delivery_doc_no}</Descriptions.Item>
              <Descriptions.Item label="合同">{detail.contract_no}</Descriptions.Item>
              <Descriptions.Item label="物料">{detail.sku_code}</Descriptions.Item>
              <Descriptions.Item label="质检标准">{detail.standard_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="样品号">{detail.sample_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="化验员">{detail.inspector_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="结论">
                {tag(CONCLUSION, detail.conclusion, detail.conclusion_display)}
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                {tag(INSPECTION_STATUS, detail.status, detail.status_display)}
              </Descriptions.Item>
              <Descriptions.Item label="质量调整额">
                <span style={{
                  color: Number(detail.adjust_amount) < 0 ? '#cf1322'
                    : Number(detail.adjust_amount) > 0 ? '#3f8600' : undefined,
                }}>
                  {money(detail.adjust_amount)}
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="化验时间">{detail.inspected_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>
            <Table
              size="small"
              rowKey={(row: any) => row.code}
              pagination={false}
              dataSource={detail.results || []}
              columns={[
                { title: '指标编码', dataIndex: 'code', width: 120 },
                { title: '指标名称', dataIndex: 'name', width: 140 },
                { title: '化验值', dataIndex: 'value', width: 120 },
              ]}
            />
            <Space style={{ marginTop: 12 }}>
              {['pending', 'sampled', 'testing'].includes(detail.status) && (
                <Permission required="trade:quality:confirm">
                  <Button type="primary" icon={<CheckCircleOutlined />}
                    onClick={() => openConfirm(detail)}>确认质检</Button>
                </Permission>
              )}
              <Button icon={<ReloadOutlined />} onClick={refreshDetail}>刷新</Button>
            </Space>
          </>
        )}
      </Drawer>

      <Modal
        title={editingInspection ? '编辑质检单' : '新建质检单'}
        open={inspectionOpen}
        width={760}
        onCancel={() => setInspectionOpen(false)}
        onOk={submitInspection}
        destroyOnClose
      >
        <Form form={inspectionForm} layout="vertical">
          <Form.Item
            name="delivery_order_id" label="提货单" rules={[{ required: true, message: '请选择提货单' }]}
          >
            <Select
              showSearch optionFilterProp="label" disabled={!!editingInspection}
              options={orderOptions} placeholder="仅列出已出场过磅/已签收的提货单"
            />
          </Form.Item>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="standard_id" label="质检标准" style={{ flex: 1 }}>
              <Select allowClear showSearch optionFilterProp="label" options={standardOptions} />
            </Form.Item>
            <Form.Item name="sample_no" label="样品号" style={{ flex: 1 }}>
              <Input maxLength={32} />
            </Form.Item>
            <Form.Item name="conclusion" label="结论" style={{ width: 140 }}>
              <Select options={Object.entries(CONCLUSION).map(([value, v]) => ({ value, label: v.label }))} />
            </Form.Item>
          </Space>
          <Form.Item label="化验结果">
            <Form.List name="results">
              {(fields, { add, remove }) => (
                <>
                  {fields.map(({ key, name, ...rest }) => (
                    <Space key={key} align="baseline" wrap style={{ marginBottom: 4 }}>
                      <Form.Item {...rest} name={[name, 'code']} rules={[{ required: true, message: '编码' }]}>
                        <Input placeholder="指标编码" style={{ width: 120 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'name']}>
                        <Input placeholder="指标名称" style={{ width: 120 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'value']} rules={[{ required: true, message: '数值' }]}>
                        <InputNumber placeholder="化验值" style={{ width: 120 }} />
                      </Form.Item>
                      <MinusCircleOutlined onClick={() => remove(name)} />
                    </Space>
                  ))}
                  <Button type="dashed" icon={<PlusOutlined />} onClick={() => add({ code: '', name: '', value: undefined })}>
                    添加指标
                  </Button>
                </>
              )}
            </Form.List>
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`确认质检${confirming ? ` ${confirming.inspection_no}` : ''}`}
        open={confirmOpen}
        onCancel={() => setConfirmOpen(false)}
        onOk={submitConfirm}
        destroyOnClose
      >
        <Form form={confirmForm} layout="vertical">
          <Form.Item name="qty" label="结算数量（留空按实提量）">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="price" label="结算单价（留空按合同价）">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingStandard ? '编辑质检标准' : '新建质检标准'}
        open={standardOpen}
        width={900}
        onCancel={() => setStandardOpen(false)}
        onOk={submitStandard}
        destroyOnClose
      >
        <Form form={standardForm} layout="vertical">
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="name" label="标准名称" rules={[{ required: true, message: '请输入名称' }]} style={{ flex: 2 }}>
              <Input maxLength={64} />
            </Form.Item>
            <Form.Item name="version" label="版本" style={{ flex: 1 }}>
              <Input maxLength={16} />
            </Form.Item>
            <Form.Item name="sku_id" label="适用物料（留空为通用）" style={{ flex: 2 }}>
              <Select allowClear showSearch optionFilterProp="label" options={skuOptions} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Checkbox />
            </Form.Item>
          </Space>
          <Form.Item label="指标与奖罚规则（奖罚率为百分比，负数扣罚/正数加价由服务端按达标情况计算）">
            <Form.List name="indicators">
              {(fields, { add, remove }) => (
                <>
                  {fields.map(({ key, name, ...rest }) => (
                    <Space key={key} align="baseline" wrap style={{ marginBottom: 6 }}>
                      <Form.Item {...rest} name={[name, 'code']} rules={[{ required: true, message: '编码' }]}>
                        <Input placeholder="编码" style={{ width: 100 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'name']}>
                        <Input placeholder="名称" style={{ width: 110 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'unit']}>
                        <Input placeholder="单位" style={{ width: 70 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'min']}>
                        <InputNumber placeholder="下限" style={{ width: 100 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'max']}>
                        <InputNumber placeholder="上限" style={{ width: 100 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'target']}>
                        <InputNumber placeholder="目标值" style={{ width: 100 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'direction']}>
                        <Select options={DIRECTION} style={{ width: 110 }} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'penalty_rate']}>
                        <InputNumber placeholder="扣罚率%" style={{ width: 100 }} min={0} max={100} />
                      </Form.Item>
                      <Form.Item {...rest} name={[name, 'bonus_rate']}>
                        <InputNumber placeholder="加价率%" style={{ width: 100 }} min={0} max={100} />
                      </Form.Item>
                      <MinusCircleOutlined onClick={() => remove(name)} />
                    </Space>
                  ))}
                  <Button type="dashed" icon={<PlusOutlined />} onClick={() => add({ direction: 'higher', penalty_rate: 0, bonus_rate: 0 })}>
                    添加指标
                  </Button>
                </>
              )}
            </Form.List>
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default QualityManagement;