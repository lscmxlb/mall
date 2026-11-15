import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, Select, Space, Tag, Switch, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { accountingApi, bankAccountApi, bankApi, currencyApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const BankAccountManagement: React.FC = () => {
  const [banks, setBanks] = useState<any[]>([]);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const [glAccounts, setGlAccounts] = useState<any[]>([]);
  const [currencies, setCurrencies] = useState<any[]>([]);

  const [bankVisible, setBankVisible] = useState(false);
  const [bankForm] = Form.useForm();
  const [accountVisible, setAccountVisible] = useState(false);
  const [accountForm] = Form.useForm();

  const fetchBanks = async () => {
    try {
      const res = await bankApi.list({ page_size: 200 });
      setBanks(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载银行失败');
    }
  };

  const fetchAccounts = async () => {
    setLoading(true);
    try {
      const res = await bankAccountApi.list();
      setAccounts(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载银行账户失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBanks();
    fetchAccounts();
    accountingApi.accounts({ is_active: 'true' })
      .then((res: any) => setGlAccounts(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    currencyApi.list({ is_active: 'true' })
      .then((res: any) => setCurrencies(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const submitBank = async () => {
    const values = await bankForm.validateFields();
    try {
      await bankApi.create(values);
      message.success('银行已保存');
      setBankVisible(false);
      fetchBanks();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const submitAccount = async () => {
    const values = await accountForm.validateFields();
    try {
      await bankAccountApi.create(values);
      message.success('银行账户已保存');
      setAccountVisible(false);
      fetchAccounts();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const toggleAccount = async (record: any, isActive: boolean) => {
    try {
      await bankAccountApi.update(record.id, { is_active: isActive });
      message.success(isActive ? '已启用' : '已停用');
      fetchAccounts();
    } catch (e: any) {
      message.error(e?.message || '更新失败');
    }
  };

  const bankColumns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 120 },
    { title: '银行名称', dataIndex: 'name', key: 'name' },
    { title: '说明', dataIndex: 'note', key: 'note', render: (v: string) => v || '-' },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active',
      render: (v: boolean) => <Tag color={v ? 'success' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
  ];

  const accountColumns = [
    { title: '账户编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '账户名称', dataIndex: 'name', key: 'name' },
    { title: '银行', dataIndex: 'bank_name', key: 'bank_name' },
    { title: '账号', dataIndex: 'account_no', key: 'account_no' },
    { title: '币种', dataIndex: 'currency_code', key: 'currency_code', width: 80 },
    {
      title: '记账科目', key: 'gl_account',
      render: (_: any, r: any) => `${r.gl_account_code || '-'} ${r.gl_account_name || ''}`,
    },
    {
      title: '账面余额', dataIndex: 'book_balance', key: 'book_balance', align: 'right' as const,
      render: (v: string) => `¥${v}`,
    },
    { title: '对账单', dataIndex: 'statement_count', key: 'statement_count', width: 90, align: 'right' as const },
    {
      title: '启用', key: 'active', width: 90,
      render: (_: any, r: any) => (
        <Permission required="finance:bank:manage">
          <Switch size="small" checked={r.is_active} onChange={(v) => toggleAccount(r, v)} />
        </Permission>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>银行账户</h2>
        <Space>
          <Permission required="finance:bank:manage">
            <Button
              icon={<PlusOutlined />}
              onClick={() => {
                bankForm.resetFields();
                bankForm.setFieldsValue({ is_active: true });
                setBankVisible(true);
              }}
            >
              新建银行
            </Button>
          </Permission>
          <Permission required="finance:bank:manage">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => {
                accountForm.resetFields();
                accountForm.setFieldsValue({ opening_balance: 0, is_active: true });
                setAccountVisible(true);
              }}
            >
              新建账户
            </Button>
          </Permission>
          <Button icon={<ReloadOutlined />} onClick={() => { fetchBanks(); fetchAccounts(); }}>刷新</Button>
        </Space>
      </div>

      <div style={{ marginBottom: 8, fontWeight: 500 }}>银行</div>
      <Table
        size="small"
        rowKey="id"
        pagination={false}
        style={{ marginBottom: 24 }}
        dataSource={banks}
        columns={bankColumns}
      />

      <div style={{ marginBottom: 8, fontWeight: 500 }}>银行账户</div>
      <Table
        rowKey="id"
        loading={loading}
        dataSource={accounts}
        columns={accountColumns}
        pagination={false}
      />

      <Modal
        title="新建银行"
        open={bankVisible}
        onOk={submitBank}
        onCancel={() => setBankVisible(false)}
        okText="保存"
      >
        <Form form={bankForm} layout="vertical">
          <Form.Item name="code" label="银行编码" rules={[{ required: true, message: '请输入编码' }]}>
            <Input placeholder="如 BOC" />
          </Form.Item>
          <Form.Item name="name" label="银行名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="note" label="说明">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建银行账户"
        open={accountVisible}
        onOk={submitAccount}
        onCancel={() => setAccountVisible(false)}
        okText="保存"
        width={560}
      >
        <Form form={accountForm} layout="vertical">
          <Form.Item name="code" label="账户编码" rules={[{ required: true, message: '请输入编码' }]}>
            <Input placeholder="如 BOC-001" />
          </Form.Item>
          <Form.Item name="name" label="账户名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="bank" label="开户银行" rules={[{ required: true, message: '请选择银行' }]}>
            <Select showSearch optionFilterProp="children">
              {banks.map((b) => <Option key={b.id} value={b.id}>{b.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="account_no" label="银行账号">
            <Input />
          </Form.Item>
          <Form.Item name="currency" label="币种" rules={[{ required: true, message: '请选择币种' }]}>
            <Select showSearch optionFilterProp="children">
              {currencies.map((c) => <Option key={c.id} value={c.id}>{c.code} {c.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item
            name="gl_account"
            label="记账科目（银行存款明细）"
            rules={[{ required: true, message: '请选择科目' }]}
          >
            <Select showSearch optionFilterProp="children">
              {glAccounts.filter((a) => !a.is_summary).map((a) => (
                <Option key={a.id} value={a.id}>{a.code} {a.name}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="opening_balance" label="期初余额">
            <InputNumber precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default BankAccountManagement;
