import React, { useEffect, useState } from 'react';
import {
  Button, Card, DatePicker, Descriptions, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { couponApi } from '../../services/api';
import { apiClient } from '../../services/apiClient';
import { useOptions } from '../water/shared';
import dayjs from 'dayjs';

const { TextArea } = Input;

const STATUS_MAP: Record<string, { color: string; text: string }> = {
  active: { color: 'success', text: '启用' },
  inactive: { color: 'default', text: '停用' },
  expired: { color: 'error', text: '已过期' },
};

const TYPE_MAP: Record<string, string> = {
  discount: '满减券',
  percentage: '折扣券',
  free_shipping: '包邮券',
  gift_buckets: '赠桶券',
  new_user: '新人券',
  share: '分享券',
};

const TYPE_OPTIONS = Object.entries(TYPE_MAP).map(([value, label]) => ({ value, label }));

const productLabel = (product: any) => product?.title || product?.name || `商品#${product?.id}`;

const CouponsTab: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState<string | undefined>(undefined);
  const [keyword, setKeyword] = useState('');
  const [form] = Form.useForm();
  const groups = useOptions('/water/customer-groups/');
  const products = useOptions('/products/');

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await couponApi.listCouponsAdmin();
      setData(res.data?.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const filtered = data.filter((row) => {
    if (statusFilter && row.status !== statusFilter) return false;
    if (!keyword) return true;
    return `${row.name || ''}${row.code || ''}`.toLowerCase().includes(keyword.toLowerCase());
  });

  const handleSave = async (values: any) => {
    const payload = {
      ...values,
      customer_group: values.customer_group || null,
      gift_product: values.gift_product || null,
      start_at: values.start_at?.toISOString(),
      end_at: values.end_at?.toISOString(),
    };
    try {
      if (editing) {
        await couponApi.updateCoupon(editing.id, payload);
        message.success('更新成功');
      } else {
        await couponApi.createCoupon(payload);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await couponApi.deleteCoupon(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const groupName = (id: number | null) => groups.find((item) => item.id === id)?.name || '-';

  const columns: any[] = [
    { title: '优惠券名称', dataIndex: 'name', key: 'name' },
    { title: '券码', dataIndex: 'code', key: 'code', width: 120 },
    {
      title: '类型', dataIndex: 'type', key: 'type', width: 100,
      render: (t: string) => TYPE_MAP[t] || t,
    },
    {
      title: '优惠值', dataIndex: 'value', key: 'value', width: 100,
      render: (v: string, r: any) => (r.type === 'percentage' ? `${Number(v) * 100}%` : `¥${v}`),
    },
    {
      title: '门槛', dataIndex: 'min_order_amount', key: 'min_order_amount', width: 100,
      render: (v: string) => (Number(v) > 0 ? `满¥${v}` : '无门槛'),
    },
    {
      title: '赠桶/商品', key: 'gift', width: 140,
      render: (_: any, r: any) => (r.gift_buckets ? `${r.gift_buckets} 桶` : '-'),
    },
    { title: '客户分组', dataIndex: 'customer_group', key: 'customer_group', width: 130, render: (v: number) => groupName(v) },
    {
      title: '领取/总量', dataIndex: 'used_count', key: 'used_count', width: 100,
      render: (v: string, r: any) => `${v}/${r.total_count || '不限'}`,
    },
    { title: '每人限领', dataIndex: 'claim_limit', key: 'claim_limit', width: 90 },
    {
      title: '分享奖励', key: 'share', width: 120,
      render: (_: any, r: any) => (r.share_enabled ? `${r.share_reward_points || 0} 积分` : '-'),
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 80,
      render: (s: string) => <Tag color={STATUS_MAP[s]?.color}>{STATUS_MAP[s]?.text || s}</Tag>,
    },
    {
      title: '有效期', dataIndex: 'start_at', key: 'period', width: 180,
      render: (_: any, r: any) => `${dayjs(r.start_at).format('MM/DD')} ~ ${dayjs(r.end_at).format('MM/DD')}`,
    },
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, r: any) => (
        <Space>
          <Button
            size="small"
            icon={<EditOutlined />}
            onClick={() => {
              setEditing(r);
              form.setFieldsValue({
                ...r,
                start_at: dayjs(r.start_at),
                end_at: dayjs(r.end_at),
              });
              setModalVisible(true);
            }}
          >
            编辑
          </Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(r.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search allowClear placeholder="名称/券码" style={{ width: 220 }} onSearch={setKeyword} />
        <Select
          allowClear
          placeholder="状态"
          style={{ width: 120 }}
          value={statusFilter}
          onChange={setStatusFilter}
          options={Object.entries(STATUS_MAP).map(([value, item]) => ({ value, label: item.text }))}
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          创建优惠券
        </Button>
        <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
      </Space>
      <Table columns={columns} dataSource={filtered} rowKey="id" loading={loading} scroll={{ x: 1500 }} />
      <Modal
        title={editing ? '编辑优惠券' : '创建优惠券'}
        open={modalVisible}
        onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()}
        width={640}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSave}
          initialValues={{
            type: 'discount', value: 0, min_order_amount: 0, total_count: 0,
            gift_buckets: 0, share_reward_points: 0, claim_limit: 1, share_enabled: false,
          }}
        >
          <Form.Item name="name" label="优惠券名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="券码" rules={[{ required: true }]}><Input placeholder="如: SAVE100" /></Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="value" label="优惠值" rules={[{ required: true }]} tooltip="满减券填金额，折扣券填比例(0-1)，赠桶券可填0">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="min_order_amount" label="使用门槛"><InputNumber min={0} step={0.01} style={{ width: '100%' }} addonBefore="满¥" /></Form.Item>
          <Form.Item name="max_discount" label="最大优惠金额(折扣券)"><InputNumber min={0} step={0.01} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="total_count" label="发行总量" tooltip="0表示不限制"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="claim_limit" label="每人限领"><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="customer_group" label="限定客户分组" tooltip="空表示全部客户；政企客户请选择对应分组">
            <Select
              allowClear
              placeholder="全部客户"
              options={groups.map((item) => ({ value: item.id, label: item.name }))}
            />
          </Form.Item>
          <Form.Item name="gift_buckets" label="赠桶数" tooltip="赠桶券核销时发放的水票桶数">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="gift_product" label="赠桶商品">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              placeholder="选择赠桶对应商品"
              options={products.map((item) => ({ value: item.id, label: productLabel(item) }))}
            />
          </Form.Item>
          <Form.Item name="share_enabled" label="允许分享">
            <Select options={[{ value: true, label: '允许' }, { value: false, label: '不允许' }]} />
          </Form.Item>
          <Form.Item name="share_reward_points" label="分享奖励积分"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="start_at" label="生效时间" rules={[{ required: true }]}><DatePicker showTime style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="end_at" label="失效时间" rules={[{ required: true }]}><DatePicker showTime style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="description" label="使用说明"><TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const ChainsTab: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [coupons, setCoupons] = useState<any[]>([]);
  const groups = useOptions('/water/customer-groups/');
  const products = useOptions('/products/');

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/coupons/admin/chains/');
      setRows(res.data?.results || []);
    } catch { message.error('获取券链失败'); }
    finally { setLoading(false); }
  };

  const loadCoupons = async () => {
    try {
      const res = await couponApi.listCouponsAdmin();
      setCoupons(res.data?.results || []);
    } catch { setCoupons([]); }
  };

  useEffect(() => { load(); loadCoupons(); }, []);

  const submit = async () => {
    const values = await form.validateFields();
    const slots = (values.slots || []).map((couponId: number, index: number) => ({
      coupon: couponId, sort: index + 1, unlock_after_use: true,
    }));
    const payload = { ...values, slots };
    try {
      if (editing?.id) {
        await apiClient.put(`/coupons/admin/chains/${editing.id}/update/`, payload);
      } else {
        await apiClient.post('/coupons/admin/chains/create/', payload);
      }
      message.success('券链已保存');
      setModalVisible(false);
      form.resetFields();
      load();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const remove = async (id: number) => {
    try {
      await apiClient.delete(`/coupons/admin/chains/${id}/delete/`);
      message.success('已删除');
      load();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          创建券链
        </Button>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={loading}
        dataSource={rows}
        pagination={false}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '券链名称', dataIndex: 'name', width: 160 },
          { title: '编码', dataIndex: 'code', width: 140 },
          { title: '客户分组', dataIndex: 'customer_group_name', width: 140, render: (v: string) => v || '普通客户' },
          { title: '默认商品', dataIndex: 'product_name', width: 150, render: (v: string) => v || '-' },
          {
            title: '券槽位', dataIndex: 'slots', width: 320,
            render: (slots: any[]) => (
              <Space wrap>
                {(slots || []).map((slot) => (
                  <Tag key={slot.id} color="blue">{slot.sort}. {slot.coupon_name}</Tag>
                ))}
              </Space>
            ),
          },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
          },
          { title: '备注', dataIndex: 'remark', ellipsis: true },
          {
            title: '操作', key: 'action', width: 150,
            render: (_: any, row: any) => (
              <Space>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => {
                    setEditing(row);
                    form.setFieldsValue({
                      ...row,
                      slots: (row.slots || []).map((slot: any) => slot.coupon),
                    });
                    setModalVisible(true);
                  }}
                >
                  编辑
                </Button>
                <Popconfirm title="确认删除该券链?" onConfirm={() => remove(row.id)}>
                  <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing?.id ? '编辑券链' : '创建券链'}
        open={modalVisible}
        onOk={submit}
        onCancel={() => setModalVisible(false)}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true }}>
          <Form.Item name="name" label="券链名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="券链编码" rules={[{ required: true }]}><Input placeholder="如: NEW_USER_2026" /></Form.Item>
          <Form.Item name="customer_group" label="适用客户分组" tooltip="空表示普通客户；政企分组应配置专属券链">
            <Select
              allowClear
              placeholder="普通客户"
              options={groups.map((item) => ({ value: item.id, label: item.name }))}
            />
          </Form.Item>
          <Form.Item name="product" label="默认跳转商品">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={products.map((item) => ({ value: item.id, label: productLabel(item) }))}
            />
          </Form.Item>
          <Form.Item name="slots" label="券槽位（按选择顺序解锁）" rules={[{ required: true, message: '至少选择一张优惠券' }]}>
            <Select
              mode="multiple"
              placeholder="按发放顺序选择优惠券"
              options={coupons.map((item) => ({ value: item.id, label: `${item.name}（${item.code}）` }))}
            />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select options={[{ value: true, label: '启用' }, { value: false, label: '停用' }]} />
          </Form.Item>
          <Form.Item name="remark" label="备注"><TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const IssueTab: React.FC = () => {
  const [coupons, setCoupons] = useState<any[]>([]);
  const [chains, setChains] = useState<any[]>([]);
  const [result, setResult] = useState<any>(null);
  const groups = useOptions('/water/customer-groups/');
  const [form] = Form.useForm();
  const [chainForm] = Form.useForm();

  useEffect(() => {
    couponApi.listCouponsAdmin()
      .then((res) => setCoupons(res.data?.results || []))
      .catch(() => setCoupons([]));
    apiClient.get('/coupons/admin/chains/')
      .then((res) => setChains(res.data?.results || []))
      .catch(() => setChains([]));
  }, []);

  const parseUserIds = (text: string): number[] => (
    (text || '')
      .split(/[,，\s]+/)
      .map((item) => Number(item.trim()))
      .filter((item) => Number.isInteger(item) && item > 0)
  );

  const submit = async (url: string, values: any, key: 'coupon' | 'chain') => {
    const userIds = parseUserIds(values.user_ids);
    if (!userIds.length && !values.group) {
      message.error('请填写用户ID或选择客户分组');
      return;
    }
    try {
      const res = await apiClient.post(url, {
        [key]: values[key],
        user_ids: userIds.length ? userIds : undefined,
        group: values.group || undefined,
      });
      setResult(res.data);
      const failed = res.data?.failed || [];
      if (failed.length) {
        message.warning(`成功发放 ${res.data?.issued || 0} 张，失败 ${failed.length} 张`);
      } else {
        message.success(`成功发放 ${res.data?.issued || 0} 张`);
      }
    } catch (error: any) {
      message.error(error?.message || '发放失败');
    }
  };

  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        <Card size="small" title="发优惠券">
          <Form form={form} layout="vertical">
            <Form.Item name="coupon" label="优惠券" rules={[{ required: true }]}>
              <Select options={coupons.map((item) => ({ value: item.id, label: `${item.name}（${item.code}）` }))} />
            </Form.Item>
            <Form.Item name="group" label="客户分组">
              <Select allowClear placeholder="按分组发放" options={groups.map((item) => ({ value: item.id, label: item.name }))} />
            </Form.Item>
            <Form.Item name="user_ids" label="指定用户ID" tooltip="逗号分隔，填写后优先按用户发放">
              <Input placeholder="如: 12,34,56" />
            </Form.Item>
            <Button type="primary" onClick={async () => submit('/coupons/admin/issue/', await form.validateFields(), 'coupon')}>
              发放
            </Button>
          </Form>
        </Card>
        <Card size="small" title="发券链">
          <Form form={chainForm} layout="vertical">
            <Form.Item name="chain" label="券链" rules={[{ required: true }]}>
              <Select options={chains.map((item) => ({ value: item.id, label: `${item.name}（${item.code}）` }))} />
            </Form.Item>
            <Form.Item name="group" label="客户分组">
              <Select allowClear placeholder="按分组发放" options={groups.map((item) => ({ value: item.id, label: item.name }))} />
            </Form.Item>
            <Form.Item name="user_ids" label="指定用户ID" tooltip="逗号分隔，填写后优先按用户发放">
              <Input placeholder="如: 12,34,56" />
            </Form.Item>
            <Button type="primary" onClick={async () => submit('/coupons/admin/chain-issue/', await chainForm.validateFields(), 'chain')}>
              发放券链
            </Button>
          </Form>
        </Card>
      </div>
      {result && (
        <Card size="small" title="最近一次发放结果" style={{ marginTop: 16 }}>
          <Descriptions column={2} size="small">
            <Descriptions.Item label="成功发放">{result.issued ?? 0}</Descriptions.Item>
            <Descriptions.Item label="失败数量">{(result.failed || []).length}</Descriptions.Item>
          </Descriptions>
          {(result.failed || []).length > 0 && (
            <Table
              size="small"
              rowKey="user_id"
              pagination={false}
              dataSource={result.failed}
              columns={[
                { title: '用户ID', dataIndex: 'user_id', width: 100 },
                { title: '失败原因', dataIndex: 'error' },
              ]}
            />
          )}
        </Card>
      )}
    </div>
  );
};

const SharesTab: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/coupons/admin/shares/');
      setRows(res.data?.results || []);
    } catch { message.error('获取分享记录失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={loading}
        dataSource={rows}
        pagination={false}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '分享码', dataIndex: 'code', width: 160 },
          { title: '优惠券', dataIndex: 'coupon_name', width: 180 },
          { title: '分享人', dataIndex: 'owner_name', width: 150 },
          { title: '领取人', dataIndex: 'claimed_by_name', width: 150, render: (v: string) => v || '未领取' },
          { title: '领取时间', dataIndex: 'claimed_at', width: 180, render: (v: string) => v || '-' },
          { title: '分享时间', dataIndex: 'created_at', width: 180 },
        ]}
      />
    </div>
  );
};

const CouponManagement: React.FC = () => (
  <div>
    <h2>券管理</h2>
    <Tabs
      items={[
        { key: 'coupons', label: '优惠券', children: <CouponsTab /> },
        { key: 'chains', label: '新人券链', children: <ChainsTab /> },
        { key: 'issue', label: '发券', children: <IssueTab /> },
        { key: 'shares', label: '分享记录', children: <SharesTab /> },
      ]}
    />
  </div>
);

export default CouponManagement;