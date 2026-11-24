// M3 主数据通用 CRUD 页面（列表 + 弹窗表单 + 分页 + 删除）
import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Switch, Table, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../auth/Permission';
import { productApi } from '../../services/api';
import { useWarehouses } from '../../views/warehouse/common';
import {
  CategorySelect, CurrencySelect, PartnerSelect, PaymentTermSelect, PriceListSelect,
  StatusTag, TerminalSelect, UserSelect,
} from './common';

export type CrudFieldType =
  | 'text' | 'textarea' | 'number' | 'switch' | 'select' | 'date'
  | 'product' | 'partner' | 'user' | 'category' | 'currency'
  | 'priceList' | 'paymentTerm' | 'terminal' | 'warehouse';

export interface CrudField {
  name: string;
  label: string;
  type?: CrudFieldType;
  options?: { label: string; value: any }[];
  required?: boolean;
  initialValue?: any;
  min?: number;
  max?: number;
  precision?: number;
  rows?: number;
  placeholder?: string;
  disabled?: boolean;
  partnerType?: 'customer' | 'supplier' | 'both';
  priceListType?: 'sales' | 'purchase';
  tooltip?: string;
  help?: string;
}

export interface CrudColumn {
  title: string;
  dataIndex?: string;
  key?: string;
  width?: number;
  render?: (value: any, record: any) => React.ReactNode;
}

export interface CrudApi {
  list: (params?: Record<string, any>) => Promise<any>;
  create: (data: any) => Promise<any>;
  update: (id: number, data: any) => Promise<any>;
  delete: (id: number) => Promise<any>;
}

interface Props {
  title: string;
  subtitle?: string;
  api: CrudApi;
  permissionPrefix: string;
  columns: CrudColumn[];
  fields: CrudField[];
  filters?: { name: string; placeholder: string; options: { label: string; value: any }[] }[];
  extraToolbar?: React.ReactNode;
  extraRowActions?: (record: any) => React.ReactNode;
  createLabel?: string;
  transformSubmit?: (values: Record<string, any>) => Record<string, any>;
  transformEdit?: (record: any) => Record<string, any>;
  defaultFilters?: Record<string, any>;
  pageSize?: number;
  onDataLoaded?: (rows: any[]) => void;
}

const CrudPage: React.FC<Props> = ({
  title, subtitle, api, permissionPrefix, columns, fields, filters = [],
  extraToolbar, extraRowActions, createLabel = '新增', transformSubmit,
  transformEdit, defaultFilters = {}, pageSize = 20, onDataLoaded,
}) => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filterState, setFilterState] = useState<Record<string, any>>(defaultFilters);
  const [keyword, setKeyword] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [saving, setSaving] = useState(false);
  const [form] = Form.useForm();

  const load = async (p = 1, f = filterState, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: pageSize, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await api.list(params);
      const list = res.data?.results || res.data || [];
      setRows(Array.isArray(list) ? list : []);
      setCount(res.data?.count ?? (Array.isArray(list) ? list.length : 0));
      setPage(p);
      onDataLoaded?.(Array.isArray(list) ? list : []);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    const initial: Record<string, any> = {};
    fields.forEach((f) => {
      if (f.initialValue !== undefined) initial[f.name] = f.initialValue;
    });
    form.setFieldsValue(initial);
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    const values = transformEdit ? transformEdit(record) : { ...record };
    fields.forEach((f) => {
      if (f.type === 'date' && values[f.name]) values[f.name] = dayjs(values[f.name]);
    });
    form.resetFields();
    form.setFieldsValue(values);
    setModalOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload: Record<string, any> = { ...values };
    fields.forEach((f) => {
      if (f.type === 'date' && payload[f.name]) {
        payload[f.name] = dayjs(payload[f.name]).format('YYYY-MM-DD');
      }
      if (f.type === 'date' && payload[f.name] === null) payload[f.name] = null;
    });
    const finalPayload = transformSubmit ? transformSubmit(payload) : payload;
    setSaving(true);
    try {
      if (editing) {
        await api.update(editing.id, finalPayload);
        message.success('已更新');
      } else {
        await api.create(finalPayload);
        message.success('已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const remove = async (record: any) => {
    try {
      await api.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const renderField = (f: CrudField) => {
    switch (f.type) {
      case 'textarea':
        return <Input.TextArea rows={f.rows || 3} placeholder={f.placeholder} />;
      case 'number':
        return (
          <InputNumber
            style={{ width: '100%' }}
            min={f.min}
            max={f.max}
            precision={f.precision}
            placeholder={f.placeholder}
          />
        );
      case 'switch':
        return <Switch />;
      case 'select':
        return <Select allowClear options={f.options || []} placeholder={f.placeholder} />;
      case 'date':
        return <DatePicker style={{ width: '100%' }} />;
      case 'product':
        return <ProductSelect />;
      case 'partner':
        return <PartnerSelect type={f.partnerType || 'customer'} />;
      case 'user':
        return <UserSelect />;
      case 'category':
        return <CategorySelect />;
      case 'currency':
        return <CurrencySelect />;
      case 'priceList':
        return <PriceListSelect listType={f.priceListType || 'sales'} />;
      case 'paymentTerm':
        return <PaymentTermSelect />;
      case 'terminal':
        return <TerminalSelect />;
      case 'warehouse':
        return <WarehouseSelect />;
      default:
        return <Input placeholder={f.placeholder} />;
    }
  };

  const actionColumn: CrudColumn = {
    title: '操作',
    key: 'action',
    width: 160,
    render: (_: any, record: any) => (
      <Space size={0} wrap>
        <Permission required={`${permissionPrefix}:update`}>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>
            编辑
          </Button>
        </Permission>
        {extraRowActions?.(record)}
        <Permission required={`${permissionPrefix}:delete`}>
          <Popconfirm title="确认删除？" onConfirm={() => remove(record)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Permission>
      </Space>
    ),
  };

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>{title}</h2>
          {subtitle ? <div className="page-desc">{subtitle}</div> : null}
        </div>
        <div className="page-actions">
          {extraToolbar}
          <Permission required={`${permissionPrefix}:create`}>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>{createLabel}</Button>
          </Permission>
        </div>
      </div>

      <div className="filter-bar">
        <div className="field">
          <label>关键字</label>
          <Input.Search
            allowClear
            placeholder="按名称/编号搜索"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={() => load(1)}
          />
        </div>
        {filters.map((f) => (
          <div className="field" key={f.name}>
            <label>{f.placeholder}</label>
            <Select
              allowClear
              style={{ width: 160 }}
              placeholder={f.placeholder}
              value={filterState[f.name]}
              options={f.options}
              onChange={(v) => {
                const next = { ...filterState, [f.name]: v };
                setFilterState(next);
                load(1, next);
              }}
            />
          </div>
        ))}
        <div className="spacer" />
        <Button onClick={() => { setFilterState(defaultFilters); setKeyword(''); load(1, defaultFilters, ''); }}>
          重置
        </Button>
      </div>

      <div className="table-card">
        <div className="table-toolbar">
          <span className="t-title">{title}列表</span>
          <span className="t-sub">共 {count} 条 · 当前第 {page} 页</span>
          <div className="right">
            <Button size="small" icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          </div>
        </div>
        <Table
          rowKey="id"
          loading={loading}
          dataSource={rows}
          columns={[...columns, actionColumn]}
          pagination={{
            current: page,
            pageSize,
            total: count,
            showSizeChanger: false,
            onChange: (p) => load(p),
          }}
          size="middle"
          scroll={{ x: 900 }}
        />
      </div>

      <Modal
        title={editing ? `编辑${title}` : `新增${title}`}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submit}
        confirmLoading={saving}
        width={720}
        destroyOnClose
      >
        <Form form={form} layout="vertical" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 16px' }}>
          {fields.map((f) => (
            <Form.Item
              key={f.name}
              name={f.name}
              label={f.label}
              tooltip={f.tooltip}
              extra={f.help}
              rules={f.required ? [{ required: true, message: `请填写${f.label}` }] : undefined}
              valuePropName={f.type === 'switch' ? 'checked' : undefined}
              initialValue={f.initialValue}
            >
              {renderField(f)}
            </Form.Item>
          ))}
        </Form>
      </Modal>
    </div>
  );
};

const ProductSelect: React.FC<{ value?: number; onChange?: (v: number) => void }> = ({ value, onChange }) => {
  const [options, setOptions] = useState<any[]>([]);
  useEffect(() => {
    productApi.list({ page_size: 200 })
      .then((res: any) => setOptions(res.data?.results || []))
      .catch(() => {});
  }, []);
  return (
    <Select
      showSearch
      allowClear
      placeholder="选择商品"
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={options.map((p: any) => ({ label: p.title, value: p.id }))}
    />
  );
};

const WarehouseSelect: React.FC<{ value?: number; onChange?: (v: number) => void }> = ({ value, onChange }) => {
  const warehouses = useWarehouses();
  return (
    <Select
      showSearch
      allowClear
      placeholder="选择仓库"
      value={value}
      onChange={onChange}
      optionFilterProp="label"
      options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
    />
  );
};

export { StatusTag };
export default CrudPage;