import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Empty, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Switch, Table, Tag, Tooltip, message,
} from 'antd';
import {
  ArrowDownOutlined, ArrowUpOutlined, DeleteOutlined, EditOutlined,
  PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { SkuSelect } from '../warehouse/common';
import { posApi } from '../../services/m3Api';

const ACTION_OPTIONS = [
  { label: '商品', value: 'product' },
  { label: '支付方式', value: 'payment' },
  { label: '折扣', value: 'discount' },
  { label: '数量', value: 'quantity' },
  { label: '切换布局', value: 'navigate' },
  { label: '结账', value: 'finish' },
  { label: '清屏', value: 'cancel' },
];

const PAY_METHOD_OPTIONS = [
  { label: '现金', value: 'cash' },
  { label: '银行卡', value: 'card' },
  { label: '微信', value: 'wechat' },
  { label: '支付宝', value: 'alipay' },
  { label: '其他', value: 'other' },
];

interface KeyRow {
  key: string;
  name: string;
  action: string;
  sku?: number;
  sku_label?: string;
  payment_method?: string;
  quantity?: number;
  value?: string;
  target_layout?: number;
  span?: number;
  shortcut?: string;
  is_active: boolean;
  note?: string;
}

const blankKey = (action = 'product'): KeyRow => ({
  key: `k${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
  name: '',
  action,
  quantity: 1,
  span: 1,
  is_active: true,
  value: '',
  shortcut: '',
  note: '',
});

const toRows = (record: any): KeyRow[] => (
  (record?.keys || []).map((k: any) => ({
    key: `k${k.id}`,
    name: k.name || '',
    action: k.action || 'product',
    sku: k.sku || undefined,
    sku_label: k.sku_code
      ? `${k.product_title || ''} ${k.sku_code}`.trim()
      : undefined,
    payment_method: k.payment_method || '',
    quantity: Number(k.quantity || 1),
    value: k.value || '',
    target_layout: k.target_layout || undefined,
    span: Number(k.span || 1),
    shortcut: k.shortcut || '',
    is_active: k.is_active,
    note: k.note || '',
  }))
);

const PosKeyLayoutManagement: React.FC = () => {
  const [layouts, setLayouts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [header, setHeader] = useState({
    name: '', columns: 5, is_default: false, is_active: true, note: '',
  });
  const [keys, setKeys] = useState<KeyRow[]>([]);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await posApi.keyLayouts();
      setLayouts(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载键位布局失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const openCreate = () => {
    setEditing(null);
    setHeader({ name: '', columns: 5, is_default: false, is_active: true, note: '' });
    setKeys([blankKey('product'), blankKey('payment'), blankKey('finish')]);
    setEditorOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    setHeader({
      name: record.name,
      columns: record.columns,
      is_default: record.is_default,
      is_active: record.is_active,
      note: record.note || '',
    });
    setKeys(toRows(record));
    setEditorOpen(true);
  };

  const patchKey = (key: string, patch: Partial<KeyRow>) => {
    setKeys((prev) => prev.map((row) => (row.key === key ? { ...row, ...patch } : row)));
  };

  const moveKey = (index: number, delta: number) => {
    setKeys((prev) => {
      const next = [...prev];
      const target = index + delta;
      if (target < 0 || target >= next.length) return prev;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  };

  const validateKeys = (): string => {
    for (let i = 0; i < keys.length; i += 1) {
      const row = keys[i];
      const pos = i + 1;
      if (row.action === 'product' && !row.sku) return `第 ${pos} 个按键（商品）未选择 SKU`;
      if (row.action === 'payment' && !row.payment_method) return `第 ${pos} 个按键（支付方式）未选择方式`;
      if (row.action === 'discount') {
        const v = Number(row.value);
        if (!(v > 0 && v <= 100)) return `第 ${pos} 个按键折扣百分比应在 (0, 100]`;
      }
      if (row.action === 'quantity') {
        const v = Number(row.value);
        if (!v) return `第 ${pos} 个按键数量步长不能为 0`;
      }
      if (row.action === 'navigate' && !row.target_layout) return `第 ${pos} 个按键未选择目标布局`;
      if (!row.span || row.span < 1 || row.span > header.columns) {
        return `第 ${pos} 个按键占列数应在 1~${header.columns}`;
      }
    }
    return '';
  };

  const save = async () => {
    if (!header.name.trim()) {
      message.warning('请填写布局名称');
      return;
    }
    const error = validateKeys();
    if (error) {
      message.warning(error);
      return;
    }
    const payload: Record<string, any> = {
      name: header.name.trim(),
      columns: header.columns,
      is_default: header.is_default,
      is_active: header.is_active,
      note: header.note || '',
      keys: keys.map((row) => ({
        name: row.name || '',
        action: row.action,
        sku_id: row.action === 'product' ? row.sku : undefined,
        payment_method: row.action === 'payment' ? row.payment_method || '' : '',
        quantity: row.action === 'product' ? row.quantity || 1 : 1,
        value: row.action === 'discount' || row.action === 'quantity'
          ? String(row.value || '') : '',
        target_layout_id: row.action === 'navigate' ? row.target_layout : undefined,
        span: row.span || 1,
        shortcut: row.shortcut || '',
        is_active: row.is_active,
        note: row.note || '',
      })),
    };
    setSaving(true);
    try {
      if (editing) {
        await posApi.updateKeyLayout(editing.id, payload);
        message.success('布局已更新');
      } else {
        await posApi.createKeyLayout(payload);
        message.success('布局已创建');
      }
      setEditorOpen(false);
      load();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const remove = async (record: any) => {
    try {
      await posApi.deleteKeyLayout(record.id);
      message.success('已删除');
      load();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const targetOptions = layouts
    .filter((l) => !editing || l.id !== editing.id)
    .map((l) => ({ label: `${l.name}（${l.code}）`, value: l.id }));

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>POS 键位布局</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            定义收银界面的按钮网格：商品键加购、支付键选方式、折扣/数量键快调、切换布局键翻页；
            终端未绑定布局时使用「全局默认」布局
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
          <Permission required="sales:poskey:manage">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
              新增布局
            </Button>
          </Permission>
        </Space>
      </div>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={layouts}
        pagination={false}
        size="small"
        locale={{ emptyText: <Empty description="还没有键位布局，新增一套即可在收银台显示按键" /> }}
        columns={[
          { title: '编码', dataIndex: 'code', width: 140 },
          { title: '名称', dataIndex: 'name' },
          { title: '列数', dataIndex: 'columns', width: 80 },
          {
            title: '按键', dataIndex: 'keys', width: 90,
            render: (rows: any[]) => (rows || []).length,
          },
          {
            title: '默认', dataIndex: 'is_default', width: 90,
            render: (v: boolean) => (v ? <Tag color="gold">全局默认</Tag> : '-'),
          },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
          },
          {
            title: '使用终端', dataIndex: 'terminal_count', width: 100,
            render: (v: number) => v || 0,
          },
          { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 160,
            render: (_: any, record: any) => (
              <Space size={0}>
                <Permission required="sales:poskey:manage">
                  <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>
                    编辑
                  </Button>
                </Permission>
                <Permission required="sales:poskey:manage">
                  <Popconfirm
                    title="删除该键位布局？"
                    description="被终端或切换键引用时不能删除"
                    onConfirm={() => remove(record)}
                  >
                    <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? `编辑布局 ${editing.code}` : '新增键位布局'}
        open={editorOpen}
        onCancel={() => setEditorOpen(false)}
        onOk={save}
        confirmLoading={saving}
        width={1100}
        destroyOnClose
      >
        <Space style={{ display: 'flex', marginBottom: 12 }} wrap align="end">
          <div>
            <div style={{ fontSize: 12, color: '#888' }}>布局名称</div>
            <Input
              style={{ width: 220 }}
              value={header.name}
              placeholder="如：标准收银台"
              onChange={(e) => setHeader((h) => ({ ...h, name: e.target.value }))}
            />
          </div>
          <div>
            <div style={{ fontSize: 12, color: '#888' }}>网格列数</div>
            <InputNumber
              min={1} max={12} value={header.columns}
              onChange={(v) => setHeader((h) => ({ ...h, columns: Number(v || 1) }))}
            />
          </div>
          <div>
            <div style={{ fontSize: 12, color: '#888' }}>全局默认</div>
            <Switch
              checked={header.is_default}
              onChange={(v) => setHeader((h) => ({ ...h, is_default: v }))}
            />
          </div>
          <div>
            <div style={{ fontSize: 12, color: '#888' }}>启用</div>
            <Switch
              checked={header.is_active}
              onChange={(v) => setHeader((h) => ({ ...h, is_active: v }))}
            />
          </div>
          <div style={{ flex: 1, minWidth: 220 }}>
            <div style={{ fontSize: 12, color: '#888' }}>备注</div>
            <Input
              value={header.note}
              onChange={(e) => setHeader((h) => ({ ...h, note: e.target.value }))}
            />
          </div>
        </Space>

        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message="按键按列表顺序排入网格（自动按列数换行）；折扣键「按钮值」填折后百分比（90=九折），数量键填步长（如 1 / -1）"
        />

        <Table
          rowKey="key"
          dataSource={keys}
          pagination={false}
          size="small"
          scroll={{ x: 1150 }}
          locale={{ emptyText: <Empty description="还没有按键" /> }}
          columns={[
            {
              title: '位置', key: 'pos', width: 110,
              render: (_: any, __: KeyRow, index: number) => (
                <Space size={2}>
                  <span style={{ width: 22, display: 'inline-block', textAlign: 'right' }}>{index + 1}</span>
                  <Button
                    size="small" type="text" icon={<ArrowUpOutlined />}
                    disabled={index === 0} onClick={() => moveKey(index, -1)}
                  />
                  <Button
                    size="small" type="text" icon={<ArrowDownOutlined />}
                    disabled={index === keys.length - 1} onClick={() => moveKey(index, 1)}
                  />
                </Space>
              ),
            },
            {
              title: '动作', dataIndex: 'action', width: 120,
              render: (v: string, row: KeyRow) => (
                <Select
                  size="small" value={v} options={ACTION_OPTIONS} style={{ width: 110 }}
                  onChange={(next) => patchKey(row.key, {
                    action: next,
                    sku: next === 'product' ? row.sku : undefined,
                    payment_method: next === 'payment' ? (row.payment_method || 'cash') : '',
                    target_layout: next === 'navigate' ? row.target_layout : undefined,
                  })}
                />
              ),
            },
            {
              title: '按钮文字', dataIndex: 'name', width: 140,
              render: (v: string, row: KeyRow) => (
                <Input
                  size="small" value={v} placeholder="留空自动取商品/方式名"
                  onChange={(e) => patchKey(row.key, { name: e.target.value })}
                />
              ),
            },
            {
              title: '商品 SKU', key: 'sku', width: 240,
              render: (_: any, row: KeyRow) => (row.action === 'product' ? (
                <SkuSelect
                  value={row.sku}
                  seedOptions={row.sku ? [{
                    label: row.sku_label || '当前商品',
                    options: [{
                      label: row.sku_label || '当前商品',
                      value: row.sku,
                      sku: null,
                    }],
                  }] : []}
                  onChange={(v, opt: any) => patchKey(row.key, {
                    sku: v || undefined,
                    sku_label: v ? (opt?.label || row.sku_label) : undefined,
                    name: row.name || (v ? (opt?.label || '') : ''),
                  })}
                />
              ) : <span style={{ color: '#bbb' }}>-</span>),
            },
            {
              title: '支付方式', key: 'payment', width: 130,
              render: (_: any, row: KeyRow) => (row.action === 'payment' ? (
                <Select
                  size="small" style={{ width: 110 }} value={row.payment_method || undefined}
                  options={PAY_METHOD_OPTIONS}
                  onChange={(v) => patchKey(row.key, { payment_method: v })}
                />
              ) : <span style={{ color: '#bbb' }}>-</span>),
            },
            {
              title: '数量', key: 'quantity', width: 90,
              render: (_: any, row: KeyRow) => (row.action === 'product' ? (
                <InputNumber
                  size="small" min={0.0001} step={1} precision={4} style={{ width: '100%' }}
                  value={row.quantity}
                  onChange={(v) => patchKey(row.key, { quantity: Number(v || 1) })}
                />
              ) : <span style={{ color: '#bbb' }}>-</span>),
            },
            {
              title: '按钮值', key: 'value', width: 120,
              render: (_: any, row: KeyRow) => (
                row.action === 'discount' || row.action === 'quantity' ? (
                  <Input
                    size="small" value={row.value}
                    placeholder={row.action === 'discount' ? '如 90' : '如 1 / -1'}
                    onChange={(e) => patchKey(row.key, { value: e.target.value })}
                  />
                ) : <span style={{ color: '#bbb' }}>-</span>
              ),
            },
            {
              title: '跳转布局', key: 'target', width: 200,
              render: (_: any, row: KeyRow) => (row.action === 'navigate' ? (
                <Select
                  size="small" style={{ width: 180 }} value={row.target_layout}
                  options={targetOptions}
                  onChange={(v) => patchKey(row.key, { target_layout: v })}
                />
              ) : <span style={{ color: '#bbb' }}>-</span>),
            },
            {
              title: '占列', key: 'span', width: 80,
              render: (_: any, row: KeyRow) => (
                <InputNumber
                  size="small" min={1} max={header.columns} value={row.span}
                  onChange={(v) => patchKey(row.key, { span: Number(v || 1) })}
                />
              ),
            },
            {
              title: '快捷键', key: 'shortcut', width: 100,
              render: (_: any, row: KeyRow) => (
                <Input
                  size="small" value={row.shortcut}
                  onChange={(e) => patchKey(row.key, { shortcut: e.target.value })}
                />
              ),
            },
            {
              title: '启用', key: 'active', width: 70,
              render: (_: any, row: KeyRow) => (
                <Switch
                  size="small" checked={row.is_active}
                  onChange={(v) => patchKey(row.key, { is_active: v })}
                />
              ),
            },
            {
              title: '', key: 'del', width: 60,
              render: (_: any, row: KeyRow) => (
                <Tooltip title="删除按键">
                  <Button
                    size="small" type="text" danger icon={<DeleteOutlined />}
                    onClick={() => setKeys((prev) => prev.filter((x) => x.key !== row.key))}
                  />
                </Tooltip>
              ),
            },
          ]}
        />

        <Button
          icon={<PlusOutlined />}
          style={{ marginTop: 12 }}
          onClick={() => setKeys((prev) => [...prev, blankKey()])}
        >
          添加按键
        </Button>
      </Modal>
    </div>
  );
};

export default PosKeyLayoutManagement;
