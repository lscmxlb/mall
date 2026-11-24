import { useEffect, useState } from 'react';
import {
  Button, Form, Input, Loading, Popup, Selector, Tabs, Tag, Toast,
} from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import {
  distributionApi,
  type ApplyRow, type BrokerageSummary, type SalesmanAccount,
  type SalesmanCustomer, type TeamPerformance, type Withdrawal,
} from '../api/distribution';

const FOLLOW_OPTIONS = [
  { label: '待跟进', value: 0 }, { label: '跟进中', value: 1 },
  { label: '已成交', value: 2 }, { label: '已流失', value: 3 }, { label: '其他', value: 4 },
];
const BIND_OPTIONS = [
  { label: '未绑定', value: 0 }, { label: '已绑定', value: 1 },
  { label: '已解绑', value: 2 }, { label: '其他', value: 3 },
];
const APPLY_STATUS: Record<number, { text: string; color: string }> = {
  0: { text: '待审核', color: 'warning' },
  1: { text: '已通过', color: 'success' },
  2: { text: '已驳回', color: 'danger' },
};
const WITHDRAW_STATUS: Record<number, { text: string; color: string }> = {
  0: { text: '待审核', color: 'warning' },
  1: { text: '已通过', color: 'success' },
  2: { text: '已拒绝', color: 'danger' },
};

const labelOf = (options: { label: string; value: number }[], value: number) =>
  options.find((item) => item.value === value)?.label || String(value);

const formatTime = (value?: string | null) =>
  value ? value.replace('T', ' ').slice(0, 16) : '-';

const PerformancePanel = () => {
  const [data, setData] = useState<TeamPerformance | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    distributionApi.getTeamPerformance()
      .then(setData)
      .catch((error: any) => Toast.show({ content: error?.message || '业绩加载失败' }))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}><Loading /></div>;

  return (
    <div>
      <div className="h5-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', textAlign: 'center' }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#1677ff' }}>{data?.team_count ?? 0}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>团队人数</div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#1677ff' }}>{data?.direct_count ?? 0}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>直属人数</div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#fa8c16' }}>¥{data?.commission_month ?? '0.00'}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>本月佣金</div>
          </div>
        </div>
        <div style={{ fontSize: 12, color: '#999', marginTop: 12, textAlign: 'center' }}>
          累计佣金 ¥{data?.commission_total ?? '0.00'} · 有单成员 {data?.order_member_count ?? 0} 人
        </div>
      </div>

      <div className="h5-card">
        <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
          <span>团队成员</span>
          <span className="h5-section-header-more">{data?.members?.length || 0} 人</span>
        </div>
        {(data?.members || []).length === 0 && (
          <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无团队成员</div>
        )}
        {(data?.members || []).map((member) => (
          <div
            key={member.user_id}
            style={{
              display: 'flex', justifyContent: 'space-between', padding: '8px 0',
              borderTop: '1px solid #f5f5f5', fontSize: 13,
            }}
          >
            <div>
              <div>{member.name || member.username} <span style={{ color: '#999' }}>L{member.level}</span></div>
              <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>
                {member.has_order ? '已出单' : '未出单'}
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ color: '#fa8c16' }}>本月 ¥{member.commission_month}</div>
              <div style={{ color: '#999', fontSize: 12 }}>累计 ¥{member.commission_total}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

const CustomersPanel = () => {
  const [rows, setRows] = useState<SalesmanCustomer[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [visit, setVisit] = useState<SalesmanCustomer | null>(null);
  const [form] = Form.useForm();
  const [visitForm] = Form.useForm();

  const load = () => {
    setLoading(true);
    distributionApi.listSalesmanCustomers({ page_size: 100 })
      .then((res) => setRows(res.results || []))
      .catch((error: any) => Toast.show({ content: error?.message || '客户加载失败' }))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const create = async () => {
    const values = await form.validateFields();
    try {
      await distributionApi.createSalesmanCustomer(values);
      Toast.show({ icon: 'success', content: '客户已添加' });
      setShowCreate(false);
      form.resetFields();
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '添加失败' });
    }
  };

  const doVisit = async () => {
    if (!visit) return;
    const values = await visitForm.validateFields();
    try {
      await distributionApi.visitCustomer(visit.id, values);
      Toast.show({ icon: 'success', content: '拜访已登记' });
      setVisit(null);
      visitForm.resetFields();
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '登记失败' });
    }
  };

  return (
    <div>
      <div style={{ padding: '0 0 12px' }}>
        <Button color="primary" size="small" onClick={() => setShowCreate(true)}>新增客户</Button>
      </div>
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}><Loading /></div>
      ) : (
        <div className="h5-card">
          {rows.length === 0 && <div style={{ color: '#999', fontSize: 13 }}>暂无客户，先添加一位客户</div>}
          {rows.map((row) => (
            <div key={row.id} style={{ padding: '10px 0', borderTop: '1px solid #f5f5f5' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <div style={{ fontWeight: 600 }}>{row.customer_name || row.customer_phone}</div>
                  <div style={{ fontSize: 12, color: '#999', marginTop: 2 }}>
                    {row.customer_phone} · {labelOf(FOLLOW_OPTIONS, row.follow_status)} · {labelOf(BIND_OPTIONS, row.bind_status)}
                  </div>
                </div>
                <Button size="mini" fill="outline" color="primary" onClick={() => setVisit(row)}>拜访</Button>
              </div>
              {row.next_revisit_time && (
                <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>下次回访 {row.next_revisit_time}</div>
              )}
            </div>
          ))}
        </div>
      )}

      <Popup visible={showCreate} onMaskClick={() => setShowCreate(false)} bodyStyle={{ padding: 20 }}>
        <h4 style={{ marginTop: 0 }}>新增客户</h4>
        <Form form={form} layout="horizontal">
          <Form.Item name="customer_name" label="客户名称"><Input placeholder="请输入姓名" /></Form.Item>
          <Form.Item name="customer_phone" label="手机号" rules={[{ required: true }]}>
            <Input placeholder="请输入手机号" />
          </Form.Item>
          <Form.Item name="follow_status" label="跟进状态" initialValue={0}>
            <Selector options={FOLLOW_OPTIONS} />
          </Form.Item>
          <Form.Item name="next_revisit_time" label="回访日期">
            <Input type="date" />
          </Form.Item>
          <Button block color="primary" onClick={create}>保存</Button>
        </Form>
      </Popup>

      <Popup visible={!!visit} onMaskClick={() => setVisit(null)} bodyStyle={{ padding: 20 }}>
        <h4 style={{ marginTop: 0 }}>登记拜访 · {visit?.customer_name || visit?.customer_phone}</h4>
        <Form form={visitForm} layout="horizontal" initialValues={{ follow_status: 0, bind_status: 0 }}>
          <Form.Item name="follow_status" label="跟进状态"><Selector options={FOLLOW_OPTIONS} /></Form.Item>
          <Form.Item name="bind_status" label="绑定状态"><Selector options={BIND_OPTIONS} /></Form.Item>
          <Form.Item name="next_revisit_time" label="下次回访"><Input type="date" /></Form.Item>
          <Button block color="primary" onClick={doVisit}>保存拜访</Button>
        </Form>
      </Popup>
    </div>
  );
};

const AccountsPanel = () => {
  const [rows, setRows] = useState<SalesmanAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<'gift' | 'recovery' | null>(null);
  const [form] = Form.useForm();

  const load = () => {
    setLoading(true);
    distributionApi.listSalesmanAccounts({ page_size: 100 })
      .then((res) => setRows(res.results || []))
      .catch((error: any) => Toast.show({ content: error?.message || '记录加载失败' }))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (mode === 'gift') {
        await distributionApi.giftAccount(values);
      } else {
        await distributionApi.recoveryAccount(values);
      }
      Toast.show({ icon: 'success', content: '已登记' });
      setMode(null);
      form.resetFields();
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '登记失败' });
    }
  };

  return (
    <div>
      <div style={{ padding: '0 0 12px', display: 'flex', gap: 8 }}>
        <Button color="primary" size="small" onClick={() => setMode('gift')}>赠品支出</Button>
        <Button size="small" onClick={() => setMode('recovery')}>欠桶回收</Button>
      </div>
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}><Loading /></div>
      ) : (
        <div className="h5-card">
          {rows.length === 0 && <div style={{ color: '#999', fontSize: 13 }}>暂无赠品/回收记录</div>}
          {rows.map((row) => (
            <div
              key={row.id}
              style={{
                display: 'flex', justifyContent: 'space-between', padding: '8px 0',
                borderTop: '1px solid #f5f5f5', fontSize: 13,
              }}
            >
              <div>
                <div>{row.record_type === 1 ? '赠品支出' : '欠桶回收'}{row.customer_name ? ` · ${row.customer_name}` : ''}</div>
                <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>
                  {row.order_sn || '-'} · {formatTime(row.created_at)}
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div>{row.record_type === 1 ? `${row.bucket_num || 0} 桶` : `${row.debt_bucket || 0} 桶`}</div>
                {Number(row.promo_fee || 0) > 0 && <div style={{ color: '#fa8c16', fontSize: 12 }}>¥{row.promo_fee}</div>}
              </div>
            </div>
          ))}
        </div>
      )}

      <Popup visible={!!mode} onMaskClick={() => setMode(null)} bodyStyle={{ padding: 20 }}>
        <h4 style={{ marginTop: 0 }}>{mode === 'gift' ? '登记赠品支出' : '登记欠桶回收'}</h4>
        <Form form={form} layout="horizontal">
          {mode === 'gift' ? (
            <Form.Item name="order_id" label="订单 ID" rules={[{ required: true }]}>
              <Input type="number" placeholder="关联订单 ID" />
            </Form.Item>
          ) : (
            <Form.Item name="refund_id" label="退桶工单 ID" rules={[{ required: true }]}>
              <Input type="number" placeholder="关联退桶工单 ID" />
            </Form.Item>
          )}
          <Form.Item name="customer_name" label="客户名称"><Input /></Form.Item>
          {mode === 'gift' ? (
            <Form.Item name="bucket_num" label="送出桶数" rules={[{ required: true }]}>
              <Input type="number" />
            </Form.Item>
          ) : (
            <Form.Item name="debt_bucket" label="核减欠桶数" rules={[{ required: true }]}>
              <Input type="number" />
            </Form.Item>
          )}
          <Form.Item name="promo_fee" label="促销费用" initialValue={0}><Input type="number" /></Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
          <Button block color="primary" onClick={submit}>保存</Button>
        </Form>
      </Popup>
    </div>
  );
};

const ApplyPanel = () => {
  const [rows, setRows] = useState<Record<string, ApplyRow[]>>({ spread: [], leader: [], group: [] });
  const [loading, setLoading] = useState(true);
  const [kind, setKind] = useState<'spread' | 'leader' | 'group'>('spread');
  const [show, setShow] = useState(false);
  const [form] = Form.useForm();

  const load = () => {
    setLoading(true);
    Promise.all([
      distributionApi.listSpreadApplies({ page_size: 50 }).catch(() => ({ results: [] })),
      distributionApi.listLeaderApplies({ page_size: 50 }).catch(() => ({ results: [] })),
      distributionApi.listGroupLeaderApplies({ page_size: 50 }).catch(() => ({ results: [] })),
    ]).then(([spread, leader, group]) => {
      setRows({ spread: spread.results || [], leader: leader.results || [], group: group.results || [] });
    }).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (kind === 'spread') await distributionApi.createSpreadApply(values);
      else if (kind === 'leader') await distributionApi.createLeaderApply(values);
      else await distributionApi.createGroupLeaderApply({ apply_type: 1, payload: values.payload ? { remark: values.payload } : {} });
      Toast.show({ icon: 'success', content: '申请已提交' });
      setShow(false);
      form.resetFields();
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '提交失败' });
    }
  };

  const renderRows = (list: ApplyRow[], type: string) => (
    list.length === 0 ? <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无{type}申请</div> : list.map((row) => (
      <div
        key={`${type}-${row.id}`}
        style={{
          display: 'flex', justifyContent: 'space-between', padding: '8px 0',
          borderTop: '1px solid #f5f5f5', fontSize: 13,
        }}
      >
        <div>
          <div>{row.nickname || row.name || row.applicant_username || `申请 #${row.id}`}</div>
          <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>{formatTime(row.created_at)}</div>
        </div>
        <Tag color={APPLY_STATUS[row.status]?.color || 'default'}>
          {APPLY_STATUS[row.status]?.text || row.status}
        </Tag>
      </div>
    ))
  );

  return (
    <div>
      <div style={{ padding: '0 0 12px', display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <Button color="primary" size="small" onClick={() => { setKind('spread'); setShow(true); }}>分销申请</Button>
        <Button size="small" onClick={() => { setKind('leader'); setShow(true); }}>团长申请</Button>
        <Button size="small" onClick={() => { setKind('group'); setShow(true); }}>网点申请</Button>
      </div>
      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}><Loading /></div>
      ) : (
        <>
          <div className="h5-card">
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}><span>分销申请</span></div>
            {renderRows(rows.spread, '分销')}
          </div>
          <div className="h5-card">
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}><span>团长申请</span></div>
            {renderRows(rows.leader, '团长')}
          </div>
          <div className="h5-card">
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}><span>网点申请</span></div>
            {renderRows(rows.group, '网点')}
          </div>
        </>
      )}

      <Popup visible={show} onMaskClick={() => setShow(false)} bodyStyle={{ padding: 20 }}>
        <h4 style={{ marginTop: 0 }}>
          {kind === 'spread' ? '申请成为分销员' : kind === 'leader' ? '申请成为团长' : '申请开通网点'}
        </h4>
        <Form form={form} layout="horizontal">
          {kind === 'spread' && (
            <>
              <Form.Item name="nickname" label="昵称"><Input /></Form.Item>
              <Form.Item name="real_name" label="真实姓名"><Input /></Form.Item>
              <Form.Item name="phone" label="联系电话"><Input /></Form.Item>
              <Form.Item name="content" label="申请说明"><Input /></Form.Item>
            </>
          )}
          {kind === 'leader' && (
            <>
              <Form.Item name="name" label="姓名"><Input /></Form.Item>
              <Form.Item name="phone" label="联系电话"><Input /></Form.Item>
              <Form.Item name="area" label="负责区域"><Input /></Form.Item>
              <Form.Item name="remark" label="备注"><Input /></Form.Item>
            </>
          )}
          {kind === 'group' && (
            <Form.Item name="payload" label="网点说明"><Input placeholder="如门店地址、联系人" /></Form.Item>
          )}
          <Button block color="primary" onClick={submit}>提交申请</Button>
        </Form>
      </Popup>
    </div>
  );
};

const WalletPanel = () => {
  const [summary, setSummary] = useState<BrokerageSummary | null>(null);
  const [rows, setRows] = useState<Withdrawal[]>([]);
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [form] = Form.useForm();

  const load = () => {
    setLoading(true);
    Promise.all([
      distributionApi.getBrokerageSummary().catch(() => null),
      distributionApi.listWithdrawals({ page_size: 50 }).catch(() => ({ results: [] })),
    ]).then(([sum, list]) => {
      setSummary(sum);
      setRows(list.results || []);
    }).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await distributionApi.applyWithdrawal(values);
      Toast.show({ icon: 'success', content: '提现申请已提交' });
      setShow(false);
      form.resetFields();
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '提交失败' });
    }
  };

  return (
    <div>
      <div className="h5-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', textAlign: 'center' }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#1677ff' }}>¥{summary?.available ?? '0.00'}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>可提现</div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700 }}>¥{summary?.frozen ?? '0.00'}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>冻结中</div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 22, fontWeight: 700 }}>¥{summary?.total ?? '0.00'}</div>
            <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>累计佣金</div>
          </div>
        </div>
        <Button
          block
          color="primary"
          style={{ marginTop: 16 }}
          disabled={Number(summary?.available || 0) <= 0}
          onClick={() => setShow(true)}
        >
          申请提现
        </Button>
      </div>

      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}><Loading /></div>
      ) : (
        <div className="h5-card">
          <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
            <span>提现记录</span>
            <span className="h5-section-header-more">{rows.length} 条</span>
          </div>
          {rows.length === 0 && <div style={{ color: '#999', fontSize: 13 }}>暂无提现记录</div>}
          {rows.map((row) => (
            <div
              key={row.id}
              style={{
                display: 'flex', justifyContent: 'space-between', padding: '8px 0',
                borderTop: '1px solid #f5f5f5', fontSize: 13,
              }}
            >
              <div>
                <div>¥{row.amount} · {row.method_display || row.method}</div>
                <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>{formatTime(row.created_at)}</div>
              </div>
              <Tag color={WITHDRAW_STATUS[row.status]?.color || 'default'}>
                {WITHDRAW_STATUS[row.status]?.text || row.status}
              </Tag>
            </div>
          ))}
        </div>
      )}

      <Popup visible={show} onMaskClick={() => setShow(false)} bodyStyle={{ padding: 20 }}>
        <h4 style={{ marginTop: 0 }}>申请提现</h4>
        <Form form={form} layout="horizontal" initialValues={{ method: 'bank' }}>
          <Form.Item name="amount" label="提现金额" rules={[{ required: true }]}>
            <Input type="number" placeholder={`可提现 ¥${summary?.available ?? '0.00'}`} />
          </Form.Item>
          <Form.Item name="method" label="提现方式">
            <Selector
              options={[
                { label: '银行卡', value: 'bank' }, { label: '支付宝', value: 'alipay' },
                { label: '微信', value: 'weixin' },
              ]}
            />
          </Form.Item>
          <Form.Item name="real_name" label="真实姓名"><Input /></Form.Item>
          <Form.Item name="bank_name" label="开户行"><Input /></Form.Item>
          <Form.Item name="bank_account" label="银行卡号"><Input /></Form.Item>
          <Form.Item name="alipay_account" label="支付宝账号"><Input /></Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
          <Button block color="primary" onClick={submit}>提交申请</Button>
        </Form>
      </Popup>
    </div>
  );
};

export default function WaterWorkbenchPage() {
  const navigate = useNavigate();
  const { user, loading } = useAuth();
  const [activeKey, setActiveKey] = useState('performance');

  if (!loading && !user) {
    return (
      <div className="h5-page">
        <div className="h5-detail-header">
          <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
          <span>水业务工作台</span>
          <div style={{ width: 20 }} />
        </div>
        <div className="h5-login-bg">
          <div className="h5-login-card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>请先登录</div>
            <p style={{ color: '#999', marginBottom: 20 }}>登录后管理业务员客户、业绩与佣金</p>
            <Button color="primary" block onClick={() => navigate('/h5/login')}>登录/注册</Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h5-page">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
        <span>水业务工作台</span>
        <div style={{ width: 20 }} />
      </div>
      <Tabs activeKey={activeKey} onChange={setActiveKey}>
        <Tabs.Tab title="团队业绩" key="performance" />
        <Tabs.Tab title="我的客户" key="customers" />
        <Tabs.Tab title="赠品/回收" key="accounts" />
        <Tabs.Tab title="申请" key="apply" />
        <Tabs.Tab title="佣金钱包" key="wallet" />
      </Tabs>
      {activeKey === 'performance' && <PerformancePanel />}
      {activeKey === 'customers' && <CustomersPanel />}
      {activeKey === 'accounts' && <AccountsPanel />}
      {activeKey === 'apply' && <ApplyPanel />}
      {activeKey === 'wallet' && <WalletPanel />}
    </div>
  );
}