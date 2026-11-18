import React, { useState, useEffect } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  Switch, Popconfirm, Tabs, Card, Typography,
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, MinusCircleOutlined } from '@ant-design/icons';
import { approvalApi, partnerApi, adminApi, roleApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;
const { Text } = Typography;

const DOC_TYPES = [
  { value: 'purchase_order', label: '采购单' },
  { value: 'production_order', label: '生产单' },
  { value: 'requisition', label: '采购申请' },
  { value: 'quotation', label: '报价单' },
  { value: 'sales_order', label: '销售订单' },
  { value: 'asset_depreciation', label: '资产折旧' },
  { value: 'asset_retirement', label: '资产处置' },
  { value: 'payroll', label: '薪资单' },
  { value: 'project_issue', label: '项目领料' },
  { value: 'time_expense', label: '工时费用' },
  { value: 'crm_contract', label: 'CRM 合同' },
  { value: 'auction_topic', label: '拍卖场次' },
];

const NODE_TYPES = [
  { value: 'user', label: '指定用户' },
  { value: 'role', label: '角色' },
  { value: 'auto', label: '自动通过' },
  { value: 'conditional', label: '条件判断' },
];

const APPROVAL_MODES = [
  { value: 'single', label: '单人处理' },
  { value: 'any', label: '或签（任一）' },
  { value: 'all', label: '会签（全部）' },
  { value: 'ratio', label: '按比例通过' },
];

const CONDITION_LABELS: Record<string, string> = {
  amount_gte: '金额≥', amount_gt: '金额>', amount_lte: '金额≤', amount_lt: '金额<',
  discount_gte: '折扣率≥(%)', discount_gt: '折扣率>(%)', discount_lte: '折扣率≤(%)',
  discount_lt: '折扣率<(%)',
};

const simpleKeys = ['amount_gte', 'amount_lte', 'partner_id', 'discount_gte'];

const buildCondition = (
  amountGte?: number | null,
  amountLte?: number | null,
  partnerId?: number | null,
  discountGte?: number | null,
) => {
  const condition: Record<string, any> = {};
  if (amountGte !== undefined && amountGte !== null) condition.amount_gte = amountGte;
  if (amountLte !== undefined && amountLte !== null) condition.amount_lte = amountLte;
  if (discountGte !== undefined && discountGte !== null) condition.discount_gte = discountGte;
  if (partnerId) condition.partner_id = partnerId;
  return condition;
};

interface NodeRowProps {
  name: number;
  restField: any;
  form: any;
  users: any[];
  roles: any[];
}

const NodeRowFields: React.FC<NodeRowProps> = ({ name, restField, form, users, roles }) => {
  const nodeType = Form.useWatch(['nodes', name, 'node_type'], form);
  const approvalMode = Form.useWatch(['nodes', name, 'approval_mode'], form);
  return (
    <>
      <Form.Item {...restField} name={[name, 'name']} rules={[{ required: true, message: '节点名称' }]} style={{ width: 180 }}>
        <Input placeholder="节点名称" />
      </Form.Item>
      <Form.Item {...restField} name={[name, 'node_type']} rules={[{ required: true }]} style={{ width: 130 }}>
        <Select placeholder="类型">
          {NODE_TYPES.map((t) => <Option key={t.value} value={t.value}>{t.label}</Option>)}
        </Select>
      </Form.Item>
      {nodeType === 'user' && (
        <Form.Item {...restField} name={[name, 'user_id']} rules={[{ required: true, message: '选择用户' }]} style={{ width: 170 }}>
          <Select showSearch optionFilterProp="children" placeholder="选择用户">
            {users.map((u) => <Option key={u.id} value={u.id}>{u.name || u.username}</Option>)}
          </Select>
        </Form.Item>
      )}
      {nodeType === 'role' && (
        <Form.Item {...restField} name={[name, 'role_id']} rules={[{ required: true, message: '选择角色' }]} style={{ width: 170 }}>
          <Select placeholder="选择角色">
            {roles.map((r) => <Option key={r.id} value={r.id}>{r.name}</Option>)}
          </Select>
        </Form.Item>
      )}
      {nodeType === 'conditional' && (
        <>
          <Form.Item {...restField} name={[name, 'cond_amount_gte']} style={{ width: 140 }}>
            <InputNumber placeholder="金额≥" min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item {...restField} name={[name, 'cond_partner_id']} style={{ width: 170 }}>
            <InputNumber placeholder="供应商ID(可选)" min={1} style={{ width: '100%' }} />
          </Form.Item>
        </>
      )}
      <Form.Item {...restField} name={[name, 'timeout_days']} initialValue={7} style={{ width: 100 }}>
        <InputNumber placeholder="超时天" min={0} style={{ width: '100%' }} />
      </Form.Item>
      {(nodeType === 'user' || nodeType === 'role') && (
        <Form.Item {...restField} name={[name, 'approval_mode']} initialValue="single" style={{ width: 140 }}>
          <Select placeholder="审批方式">
            {APPROVAL_MODES.map((m) => <Option key={m.value} value={m.value}>{m.label}</Option>)}
          </Select>
        </Form.Item>
      )}
      {approvalMode === 'ratio' && (
        <Form.Item
          {...restField}
          name={[name, 'approval_ratio']}
          initialValue={0.6}
          rules={[{ required: true, message: '通过比例' }]}
          style={{ width: 110 }}
        >
          <InputNumber placeholder="比例" min={0.01} max={1} step={0.1} style={{ width: '100%' }} />
        </Form.Item>
      )}
      <Form.Item {...restField} name={[name, 'remind_days']} style={{ width: 110 }}>
        <InputNumber placeholder="催办天" min={0} style={{ width: '100%' }} />
      </Form.Item>
      <Form.Item {...restField} name={[name, 'comments_required']} valuePropName="checked" style={{ width: 120 }}>
        <Switch checkedChildren="必填意见" unCheckedChildren="意见选填" size="small" />
      </Form.Item>
    </>
  );
};

const PolicyManagement: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'policies' | 'flows'>('policies');

  const [policies, setPolicies] = useState<any[]>([]);
  const [flows, setFlows] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const [policyModal, setPolicyModal] = useState(false);
  const [editingPolicy, setEditingPolicy] = useState<any>(null);
  const [policyForm] = Form.useForm();

  const [flowModal, setFlowModal] = useState(false);
  const [editingFlow, setEditingFlow] = useState<any>(null);
  const [flowForm] = Form.useForm();

  const fetchPolicies = async () => {
    setLoading(true);
    try {
      const res = await approvalApi.listPolicies();
      setPolicies(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载策略失败');
    }
    setLoading(false);
  };

  const fetchFlows = async () => {
    try {
      const res = await approvalApi.listFlows();
      setFlows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载审批流失败');
    }
  };

  useEffect(() => {
    fetchPolicies();
    fetchFlows();
    partnerApi.list({ type: 'supplier', is_active: 'true', page_size: 200 })
      .then((res) => setSuppliers(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    partnerApi.list({ type: 'customer', is_active: 'true', page_size: 200 })
      .then((res) => setCustomers(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    adminApi.listUsers({ page_size: 100 })
      .then((res) => setUsers(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    roleApi.list()
      .then((res) => setRoles(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
  }, []);

  const docType = Form.useWatch('doc_type', policyForm);
  const isPurchasePolicy = docType === 'purchase_order';
  const partnerOptions = isPurchasePolicy ? suppliers : customers;

  const partnerName = (id: number) => (
    suppliers.find((s) => s.id === id) || customers.find((c) => c.id === id)
  )?.name || `#${id}`;

  const summarizeCondition = (condition: any) => {
    if (!condition || !Object.keys(condition).length) return '全部命中';
    return Object.entries(condition).map(([k, v]) => (
      k === 'partner_id' ? `往来单位：${partnerName(v as number)}` : `${CONDITION_LABELS[k] || k} ${v}`
    )).join('；');
  };

  const openPolicyCreate = () => {
    setEditingPolicy(null);
    policyForm.resetFields();
    policyForm.setFieldsValue({ doc_type: 'purchase_order', priority: 100, is_active: true });
    setPolicyModal(true);
  };

  const openPolicyEdit = (record: any) => {
    setEditingPolicy(record);
    policyForm.resetFields();
    const condition = record.condition || {};
    const keys = Object.keys(condition);
    const isSimple = keys.every((k) => simpleKeys.includes(k));
    policyForm.setFieldsValue({
      name: record.name,
      doc_type: record.doc_type,
      amount_gte: isSimple ? condition.amount_gte : undefined,
      amount_lte: isSimple ? condition.amount_lte : undefined,
      discount_gte: isSimple ? condition.discount_gte : undefined,
      partner_id: isSimple ? condition.partner_id : undefined,
      condition_json: isSimple || !keys.length ? undefined : JSON.stringify(condition),
      flow: record.flow,
      priority: record.priority,
      is_active: record.is_active,
    });
    setPolicyModal(true);
  };

  const submitPolicy = async () => {
    const values = await policyForm.validateFields();
    let condition: Record<string, any>;
    if (values.condition_json && values.condition_json.trim()) {
      try {
        condition = JSON.parse(values.condition_json);
      } catch {
        message.error('高级条件不是合法 JSON');
        return;
      }
    } else {
      condition = buildCondition(
        values.amount_gte, values.amount_lte, values.partner_id, values.discount_gte,
      );
    }
    const payload = {
      name: values.name,
      doc_type: values.doc_type,
      condition,
      flow: values.flow,
      priority: values.priority ?? 100,
      is_active: values.is_active,
    };
    try {
      if (editingPolicy) {
        await approvalApi.updatePolicy(editingPolicy.id, payload);
        message.success('策略已更新');
      } else {
        await approvalApi.createPolicy(payload);
        message.success('策略已创建');
      }
      setPolicyModal(false);
      fetchPolicies();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const deletePolicy = async (record: any) => {
    try {
      await approvalApi.deletePolicy(record.id);
      message.success('已删除');
      fetchPolicies();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const togglePolicy = async (record: any, checked: boolean) => {
    try {
      await approvalApi.updatePolicy(record.id, { is_active: checked });
      message.success(checked ? '已启用' : '已停用');
      fetchPolicies();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const openFlowCreate = () => {
    setEditingFlow(null);
    flowForm.resetFields();
    flowForm.setFieldsValue({ is_active: true, nodes: [{ node_type: 'role', timeout_days: 7 }] });
    setFlowModal(true);
  };

  const openFlowEdit = (record: any) => {
    setEditingFlow(record);
    flowForm.resetFields();
    flowForm.setFieldsValue({
      name: record.name,
      description: record.description,
      is_active: record.is_active,
      nodes: (record.nodes || []).map((n: any) => ({
        name: n.name,
        node_type: n.node_type,
        user_id: n.user_id || undefined,
        role_id: n.role_id || undefined,
        cond_amount_gte: n.condition_rules?.amount_gte,
        cond_partner_id: n.condition_rules?.partner_id,
        timeout_days: n.timeout_days,
        approval_mode: n.approval_mode || 'single',
        approval_ratio: n.approval_ratio !== undefined ? Number(n.approval_ratio) : undefined,
        remind_days: n.remind_days ?? 0,
        comments_required: n.comments_required ?? false,
      })),
    });
    setFlowModal(true);
  };

  const submitFlow = async () => {
    const values = await flowForm.validateFields();
    const nodes = (values.nodes || []).map((n: any) => {
      const node: Record<string, any> = { name: n.name, node_type: n.node_type, timeout_days: n.timeout_days ?? 7 };
      if (n.node_type === 'user') node.user_id = n.user_id;
      if (n.node_type === 'role') node.role_id = n.role_id;
      if (n.node_type === 'user' || n.node_type === 'role') {
        node.approval_mode = n.approval_mode || 'single';
        if (node.approval_mode === 'ratio') node.approval_ratio = n.approval_ratio ?? 0.6;
      }
      node.remind_days = n.remind_days ?? 0;
      node.comments_required = !!n.comments_required;
      if (n.node_type === 'conditional') {
        node.condition_rules = buildCondition(n.cond_amount_gte, undefined, n.cond_partner_id);
      }
      return node;
    });
    const payload = {
      name: values.name,
      description: values.description || '',
      is_active: values.is_active,
      nodes,
    };
    try {
      if (editingFlow) {
        await approvalApi.updateFlow(editingFlow.id, payload);
        message.success('审批流已更新');
      } else {
        await approvalApi.createFlow(payload);
        message.success('审批流已创建');
      }
      setFlowModal(false);
      fetchFlows();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const deleteFlow = async (record: any) => {
    try {
      await approvalApi.deleteFlow(record.id);
      message.success('已删除');
      fetchFlows();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const policyColumns = [
    { title: '策略名称', dataIndex: 'name', key: 'name' },
    { title: '单据类型', dataIndex: 'doc_type_display', key: 'doc_type_display', width: 100 },
    { title: '命中条件', key: 'condition', render: (_: any, r: any) => summarizeCondition(r.condition) },
    { title: '审批流', dataIndex: 'flow_name', key: 'flow_name' },
    { title: '优先级', dataIndex: 'priority', key: 'priority', width: 80 },
    {
      title: '启用', dataIndex: 'is_active', key: 'is_active', width: 90,
      render: (v: boolean, r: any) => (
        <Permission required="workflow:policy:update">
          <Switch size="small" checked={v} onChange={(checked) => togglePolicy(r, checked)} />
        </Permission>
      ),
    },
    {
      title: '操作', key: 'action', width: 160,
      render: (_: any, record: any) => (
        <Space>
          <Permission required="workflow:policy:update">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openPolicyEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="workflow:policy:delete">
            <Popconfirm title={`删除策略「${record.name}」？`} onConfirm={() => deletePolicy(record)}>
              <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const flowColumns = [
    { title: '审批流名称', dataIndex: 'name', key: 'name' },
    { title: '描述', dataIndex: 'description', key: 'description', render: (v: string) => v || '-' },
    { title: '节点数', dataIndex: 'node_count', key: 'node_count', width: 80 },
    {
      title: '节点', key: 'nodes',
      render: (_: any, r: any) => (
        <Space size={4} wrap>
          {(r.nodes || []).map((n: any) => (
            <Tag key={n.id}>{n.order}. {n.name}（{n.node_type_display}）</Tag>
          ))}
        </Space>
      ),
    },
    {
      title: '启用', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 160,
      render: (_: any, record: any) => (
        <Space>
          <Permission required="workflow:policy:update">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openFlowEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="workflow:policy:delete">
            <Popconfirm title={`删除审批流「${record.name}」？`} onConfirm={() => deleteFlow(record)}>
              <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>审批策略</h2>
        <Text type="secondary">出厂默认免审直通：仅命中启用策略的采购单才进入审批；优先级小者优先命中。</Text>
      </div>

      <Card>
        <Tabs
          activeKey={activeTab}
          onChange={(key) => setActiveTab(key as 'policies' | 'flows')}
          items={[
            {
              key: 'policies',
              label: '策略',
              children: (
                <>
                  <div style={{ marginBottom: 16, textAlign: 'right' }}>
                    <Permission required="workflow:policy:create">
                      <Button type="primary" icon={<PlusOutlined />} onClick={openPolicyCreate}>新增策略</Button>
                    </Permission>
                  </div>
                  <Table columns={policyColumns} dataSource={policies} rowKey="id" loading={loading} pagination={false} />
                </>
              ),
            },
            {
              key: 'flows',
              label: '审批流',
              children: (
                <>
                  <div style={{ marginBottom: 16, textAlign: 'right' }}>
                    <Permission required="workflow:policy:create">
                      <Button type="primary" icon={<PlusOutlined />} onClick={openFlowCreate}>新增审批流</Button>
                    </Permission>
                  </div>
                  <Table columns={flowColumns} dataSource={flows} rowKey="id" pagination={false} />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editingPolicy ? '编辑策略' : '新增策略'}
        open={policyModal}
        onOk={submitPolicy}
        onCancel={() => setPolicyModal(false)}
        width={640}
        destroyOnClose
      >
        <Form form={policyForm} layout="vertical">
          <Form.Item name="name" label="策略名称" rules={[{ required: true, message: '请输入策略名称' }]}>
            <Input placeholder="如：大额采购审批" />
          </Form.Item>
          <Form.Item name="doc_type" label="单据类型" rules={[{ required: true }]}>
            <Select>
              {DOC_TYPES.map((d) => <Option key={d.value} value={d.value}>{d.label}</Option>)}
            </Select>
          </Form.Item>
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="amount_gte" label="金额下限（≥）">
              <InputNumber min={0} style={{ width: 160 }} placeholder="不限" />
            </Form.Item>
            <Form.Item name="amount_lte" label="金额上限（≤）">
              <InputNumber min={0} style={{ width: 160 }} placeholder="不限" />
            </Form.Item>
            <Form.Item
              name="discount_gte"
              label="折扣率下限（≥，%）"
              tooltip="按单据行最高折扣率命中，如 10 表示折扣≥10%"
            >
              <InputNumber min={0} max={100} style={{ width: 160 }} placeholder="不限" />
            </Form.Item>
            <Form.Item name="partner_id" label={isPurchasePolicy ? '指定供应商' : '指定客户'}>
              <Select style={{ width: 200 }} allowClear showSearch optionFilterProp="children" placeholder="不限">
                {partnerOptions.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
              </Select>
            </Form.Item>
          </Space>
          <Form.Item
            name="condition_json"
            label="高级条件 JSON（填写后覆盖上方结构化条件）"
            tooltip='支持 amount_gte/amount_gt/amount_lte/amount_lt/discount_gte/discount_gt/discount_lte/discount_lt/partner_id，如 {"amount_gt": 10000}'
          >
            <Input.TextArea rows={2} placeholder="留空则使用上方条件" />
          </Form.Item>
          <Form.Item name="flow" label="审批流" rules={[{ required: true, message: '请选择审批流' }]}>
            <Select placeholder="选择审批流">
              {flows.map((f) => (
                <Option key={f.id} value={f.id}>
                  {f.name}（{f.node_count} 个节点{f.is_active ? '' : '，已停用'}）
                </Option>
              ))}
            </Select>
          </Form.Item>
          <Space size="large" style={{ display: 'flex' }}>
            <Form.Item name="priority" label="优先级（小者优先）" initialValue={100}>
              <InputNumber min={0} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
              <Switch />
            </Form.Item>
          </Space>
          {!flows.length && <Text type="warning">暂无审批流，请先到「审批流」页签创建。</Text>}
        </Form>
      </Modal>

      <Modal
        title={editingFlow ? '编辑审批流' : '新增审批流'}
        open={flowModal}
        onOk={submitFlow}
        onCancel={() => setFlowModal(false)}
        width={860}
        destroyOnClose
      >
        <Form form={flowForm} layout="vertical">
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="name" label="审批流名称" rules={[{ required: true, message: '请输入名称' }]}>
              <Input style={{ width: 280 }} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
              <Switch />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="描述">
            <Input />
          </Form.Item>
          <div style={{ fontWeight: 500, marginBottom: 8 }}>审批节点（按顺序流转；自动通过节点不产生待办）</div>
          <Form.List name="nodes">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...restField }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 4 }} align="baseline" wrap>
                    <NodeRowFields name={name} restField={restField} form={flowForm} users={users} roles={roles} />
                    <Button
                      type="link"
                      danger
                      icon={<MinusCircleOutlined />}
                      onClick={() => remove(name)}
                    />
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ node_type: 'role', timeout_days: 7 })} icon={<PlusOutlined />} style={{ width: 200 }}>
                  添加节点
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>
    </div>
  );
};

export default PolicyManagement;
