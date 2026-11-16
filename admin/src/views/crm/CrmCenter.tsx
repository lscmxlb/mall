import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { partnerApi, crmApi } from '../../services/api';

const LEAD_STATUS: Record<string, { text: string; color: string }> = {
  new: { text: '新线索', color: 'blue' },
  contacted: { text: '已联系', color: 'cyan' },
  qualified: { text: '已确认', color: 'gold' },
  converted: { text: '已转商机', color: 'green' },
  lost: { text: '已流失', color: 'red' },
};
const RATING: Record<string, { text: string; color: string }> = {
  hot: { text: '热', color: 'red' },
  warm: { text: '温', color: 'orange' },
  cold: { text: '冷', color: 'default' },
};
const OPP_STATUS: Record<string, { text: string; color: string }> = {
  open: { text: '进行中', color: 'processing' },
  won: { text: '赢单', color: 'success' },
  lost: { text: '输单', color: 'error' },
};
const CONTRACT_STATUS: Record<string, { text: string; color: string }> = {
  draft: { text: '草稿', color: 'default' },
  active: { text: '生效', color: 'success' },
  closed: { text: '已结束', color: 'processing' },
  cancelled: { text: '已取消', color: 'error' },
};
const ACTIVITY_TYPES = [
  { label: '电话', value: 'call' }, { label: '拜访/会议', value: 'meeting' },
  { label: '邮件', value: 'email' }, { label: '任务', value: 'task' },
  { label: '备注', value: 'note' },
];
const activityLabel = (v: string) => ACTIVITY_TYPES.find((x) => x.value === v)?.label || v;

const tabFromPath = (path: string) => {
  if (path.includes('/crm/opportunities')) return 'opportunities';
  if (path.includes('/crm/activities')) return 'activities';
  if (path.includes('/crm/contracts')) return 'contracts';
  if (path.includes('/crm/stages')) return 'stages';
  if (path.includes('/crm/sources')) return 'sources';
  return 'leads';
};

const CrmCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [leads, setLeads] = useState<any[]>([]);
  const [leadPage, setLeadPage] = useState(1);
  const [leadCount, setLeadCount] = useState(0);
  const [opps, setOpps] = useState<any[]>([]);
  const [oppPage, setOppPage] = useState(1);
  const [oppCount, setOppCount] = useState(0);
  const [activities, setActivities] = useState<any[]>([]);
  const [activityPage, setActivityPage] = useState(1);
  const [activityCount, setActivityCount] = useState(0);
  const [contracts, setContracts] = useState<any[]>([]);
  const [contractPage, setContractPage] = useState(1);
  const [contractCount, setContractCount] = useState(0);
  const [stages, setStages] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [partners, setPartners] = useState<any[]>([]);
  const [keyword, setKeyword] = useState('');

  const [leadModal, setLeadModal] = useState(false);
  const [leadEdit, setLeadEdit] = useState<any>(null);
  const [leadForm] = Form.useForm();
  const [qualifyModal, setQualifyModal] = useState<any>(null);
  const [qualifyForm] = Form.useForm();
  const [convertLead, setConvertLead] = useState<any>(null);
  const [convertForm] = Form.useForm();

  const [oppModal, setOppModal] = useState(false);
  const [oppEdit, setOppEdit] = useState<any>(null);
  const [oppForm] = Form.useForm();
  const [advanceModal, setAdvanceModal] = useState<any>(null);
  const [advanceForm] = Form.useForm();
  const [quoteModal, setQuoteModal] = useState<any>(null);
  const [quoteForm] = Form.useForm();
  const [oppContractModal, setOppContractModal] = useState<any>(null);
  const [oppContractForm] = Form.useForm();

  const [activityModal, setActivityModal] = useState(false);
  const [activityForm] = Form.useForm();
  const [completeModal, setCompleteModal] = useState<any>(null);
  const [completeForm] = Form.useForm();

  const [contractModal, setContractModal] = useState(false);
  const [contractEdit, setContractEdit] = useState<any>(null);
  const [contractForm] = Form.useForm();

  const [stageModal, setStageModal] = useState(false);
  const [stageEdit, setStageEdit] = useState<any>(null);
  const [stageForm] = Form.useForm();
  const [sourceModal, setSourceModal] = useState(false);
  const [sourceForm] = Form.useForm();

  const partnerOptions = useMemo(
    () => partners.map((p) => ({ label: `${p.name}（${p.code}）`, value: p.id })),
    [partners],
  );
  const stageOptions = useMemo(
    () => stages.map((s) => ({ label: `${s.name}（${s.probability}%）`, value: s.id })),
    [stages],
  );

  const loadLead = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (keyword.trim()) params.q = keyword.trim();
      const res = await crmApi.leads(params);
      setLeads(res.data?.results || []);
      setLeadCount(res.data?.count || 0);
      setLeadPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载线索失败');
    } finally { setLoading(false); }
  };
  const loadOpp = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (keyword.trim()) params.q = keyword.trim();
      const res = await crmApi.opportunities(params);
      setOpps(res.data?.results || []);
      setOppCount(res.data?.count || 0);
      setOppPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载商机失败');
    } finally { setLoading(false); }
  };
  const loadActivity = async (p = 1) => {
    setLoading(true);
    try {
      const res = await crmApi.activities({ page: p, page_size: 20 });
      setActivities(res.data?.results || []);
      setActivityCount(res.data?.count || 0);
      setActivityPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载活动失败');
    } finally { setLoading(false); }
  };
  const loadContract = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (keyword.trim()) params.q = keyword.trim();
      const res = await crmApi.contracts(params);
      setContracts(res.data?.results || []);
      setContractCount(res.data?.count || 0);
      setContractPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载合同失败');
    } finally { setLoading(false); }
  };
  const loadMeta = async () => {
    try {
      const [stageRes, sourceRes, partnerRes] = await Promise.all([
        crmApi.stages(), crmApi.sources(),
        partnerApi.list({ page_size: 200, type: 'customer' }),
      ]);
      setStages(stageRes.data || []);
      setSources(sourceRes.data || []);
      const pdata = partnerRes.data;
      setPartners(pdata?.results || (Array.isArray(pdata) ? pdata : []));
    } catch { /* ignore */ }
  };

  useEffect(() => { loadMeta(); }, []);
  useEffect(() => {
    if (tab === 'leads') loadLead(1);
    if (tab === 'opportunities') loadOpp(1);
    if (tab === 'activities') loadActivity(1);
    if (tab === 'contracts') loadContract(1);
  }, [tab]);

  const refreshCurrent = () => {
    if (tab === 'leads') loadLead(leadPage);
    if (tab === 'opportunities') loadOpp(oppPage);
    if (tab === 'activities') loadActivity(activityPage);
    if (tab === 'contracts') loadContract(contractPage);
  };

  // ---- lead actions ----
  const openLead = (record?: any) => {
    setLeadEdit(record || null);
    leadForm.resetFields();
    if (record) {
      leadForm.setFieldsValue({
        name: record.name, contact_person: record.contact_person, phone: record.phone,
        email: record.email, rating: record.rating, estimated_value: Number(record.estimated_value || 0),
        source_id: record.source || undefined, partner_id: record.partner || undefined,
        note: record.note,
      });
    } else {
      leadForm.setFieldsValue({ rating: 'warm', estimated_value: 0 });
    }
    setLeadModal(true);
  };
  const submitLead = async () => {
    const values = await leadForm.validateFields();
    try {
      if (leadEdit) {
        await crmApi.updateLead(leadEdit.id, values);
        message.success('线索已更新');
      } else {
        await crmApi.createLead(values);
        message.success('线索已创建');
      }
      setLeadModal(false);
      loadLead(leadEdit ? leadPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };
  const submitQualify = async () => {
    const values = await qualifyForm.validateFields();
    try {
      await crmApi.qualifyLead(qualifyModal.id, values);
      message.success('资格确认已保存');
      setQualifyModal(null);
      loadLead(leadPage);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };
  const submitConvert = async () => {
    const values = await convertForm.validateFields();
    try {
      await crmApi.convertLead(convertLead.id, values);
      message.success('已转为商机');
      setConvertLead(null);
      loadLead(leadPage);
    } catch (e: any) { message.error(e?.message || '转化失败'); }
  };

  // ---- opportunity actions ----
  const openOpp = (record?: any) => {
    setOppEdit(record || null);
    oppForm.resetFields();
    if (record) {
      oppForm.setFieldsValue({
        name: record.name, partner_id: record.partner,
        amount: Number(record.amount || 0), stage_id: record.stage,
        expected_close_date: record.expected_close_date ? dayjs(record.expected_close_date) : null,
        note: record.note,
      });
    } else {
      oppForm.setFieldsValue({ amount: 0 });
    }
    setOppModal(true);
  };
  const submitOpp = async () => {
    const values = await oppForm.validateFields();
    const payload = {
      ...values,
      expected_close_date: values.expected_close_date
        ? values.expected_close_date.format('YYYY-MM-DD') : null,
    };
    try {
      if (oppEdit) {
        await crmApi.updateOpportunity(oppEdit.id, payload);
        message.success('商机已更新');
      } else {
        await crmApi.createOpportunity(payload);
        message.success('商机已创建');
      }
      setOppModal(false);
      loadOpp(oppEdit ? oppPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };
  const submitAdvance = async () => {
    const values = await advanceForm.validateFields();
    try {
      await crmApi.advanceOpportunity(advanceModal.id, values.stage_id);
      message.success('阶段已推进');
      setAdvanceModal(null);
      loadOpp(oppPage);
    } catch (e: any) { message.error(e?.message || '推进失败'); }
  };
  const submitQuote = async () => {
    const values = await quoteForm.validateFields();
    try {
      const res = await crmApi.quoteOpportunity(quoteModal.id, {
        lines: [{
          sku_id: values.sku_id, quantity: values.quantity,
          unit_price: values.unit_price,
        }],
        valid_until: values.valid_until ? values.valid_until.format('YYYY-MM-DD') : null,
      });
      message.success(`报价单已生成：${res.data?.quotation?.code || ''}`);
      setQuoteModal(null);
      loadOpp(oppPage);
    } catch (e: any) { message.error(e?.message || '生成报价失败'); }
  };
  const submitOppContract = async () => {
    const values = await oppContractForm.validateFields();
    try {
      const res = await crmApi.contractOpportunity(oppContractModal.id, values);
      message.success(`合同已生成：${res.data?.code || ''}`);
      setOppContractModal(null);
      loadOpp(oppPage);
    } catch (e: any) { message.error(e?.message || '生成合同失败'); }
  };

  // ---- activity ----
  const submitActivity = async () => {
    const values = await activityForm.validateFields();
    const payload = {
      ...values,
      scheduled_at: values.scheduled_at ? values.scheduled_at.toISOString() : null,
    };
    try {
      await crmApi.createActivity(payload);
      message.success('活动已创建');
      setActivityModal(false);
      loadActivity(1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };
  const submitComplete = async () => {
    const values = await completeForm.validateFields();
    try {
      await crmApi.completeActivity(completeModal.id, values);
      message.success('活动已完成');
      setCompleteModal(null);
      loadActivity(activityPage);
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  // ---- contract ----
  const openContract = (record?: any) => {
    setContractEdit(record || null);
    contractForm.resetFields();
    if (record) {
      contractForm.setFieldsValue({
        name: record.name, partner_id: record.partner, amount: Number(record.amount || 0),
        start_date: record.start_date ? dayjs(record.start_date) : null,
        end_date: record.end_date ? dayjs(record.end_date) : null,
        signed_at: record.signed_at ? dayjs(record.signed_at) : null,
        note: record.note,
      });
    } else {
      contractForm.setFieldsValue({ amount: 0 });
    }
    setContractModal(true);
  };
  const submitContract = async () => {
    const values = await contractForm.validateFields();
    const payload = {
      ...values,
      start_date: values.start_date ? values.start_date.format('YYYY-MM-DD') : null,
      end_date: values.end_date ? values.end_date.format('YYYY-MM-DD') : null,
      signed_at: values.signed_at ? values.signed_at.format('YYYY-MM-DD') : null,
    };
    try {
      if (contractEdit) {
        await crmApi.updateContract(contractEdit.id, payload);
        message.success('合同已更新');
      } else {
        await crmApi.createContract(payload);
        message.success('合同已创建');
      }
      setContractModal(false);
      loadContract(contractEdit ? contractPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  // ---- stage / source ----
  const openStage = (record?: any) => {
    setStageEdit(record || null);
    stageForm.resetFields();
    stageForm.setFieldsValue(record ? {
      code: record.code, name: record.name, sort_order: record.sort_order,
      probability: record.probability, is_won: record.is_won, is_lost: record.is_lost,
      is_active: record.is_active, description: record.description,
    } : { sort_order: 0, probability: 0, is_active: true });
    setStageModal(true);
  };
  const submitStage = async () => {
    const values = await stageForm.validateFields();
    try {
      if (stageEdit) await crmApi.updateStage(stageEdit.id, values);
      else await crmApi.createStage(values);
      message.success('销售阶段已保存');
      setStageModal(false);
      loadMeta();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };
  const submitSource = async () => {
    const values = await sourceForm.validateFields();
    try {
      await crmApi.createSource(values);
      message.success('线索来源已创建');
      setSourceModal(false);
      loadMeta();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const header = (title: string, hint: string, extra?: React.ReactNode) => (
    <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
      <div>
        <h2 style={{ margin: 0 }}>{title}</h2>
        <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>{hint}</div>
      </div>
      <Space>
        <Button icon={<ReloadOutlined />} onClick={refreshCurrent}>刷新</Button>
        {extra}
      </Space>
    </div>
  );

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'leads', label: '线索',
            children: (
              <div>
                {header('线索', '线索 → 资格确认 → 转商机；线索可关联营销战役与客户', (
                  <Permission required="crm:lead:create">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openLead()}>
                      新增线索
                    </Button>
                  </Permission>
                ))}
                <Space style={{ marginBottom: 16 }}>
                  <Input.Search
                    allowClear style={{ width: 240 }} placeholder="编号/名称/联系人/电话"
                    value={keyword} onChange={(e) => setKeyword(e.target.value)}
                    onSearch={() => loadLead(1)}
                  />
                </Space>
                <Table
                  rowKey="id" size="middle" loading={loading} dataSource={leads}
                  pagination={{ current: leadPage, pageSize: 20, total: leadCount, onChange: loadLead }}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 140 },
                    { title: '名称', dataIndex: 'name', width: 200 },
                    { title: '联系人', dataIndex: 'contact_person', width: 100 },
                    { title: '电话', dataIndex: 'phone', width: 120 },
                    {
                      title: '评级', dataIndex: 'rating', width: 70,
                      render: (v: string) => <Tag color={RATING[v]?.color}>{RATING[v]?.text || v}</Tag>,
                    },
                    {
                      title: '状态', dataIndex: 'status', width: 100,
                      render: (v: string) => <Tag color={LEAD_STATUS[v]?.color}>{LEAD_STATUS[v]?.text || v}</Tag>,
                    },
                    { title: '预估金额', dataIndex: 'estimated_value', width: 110 },
                    { title: '负责人', dataIndex: 'owner_name', width: 100 },
                    {
                      title: '操作', width: 330,
                      render: (_: any, r: any) => (
                        <Space size={4} wrap>
                          <Permission required="crm:lead:update">
                            <Button size="small" onClick={() => openLead(r)}>编辑</Button>
                          </Permission>
                          {!['converted', 'lost'].includes(r.status) && (
                            <Permission required="crm:lead:qualify">
                              <Button size="small" onClick={() => {
                                setQualifyModal(r); qualifyForm.resetFields();
                                qualifyForm.setFieldsValue({
                                  score: r.qualification?.score || 60,
                                  budget: r.qualification?.budget || false,
                                  authority: r.qualification?.authority || false,
                                  need: r.qualification?.need || false,
                                  timing: r.qualification?.timing || false,
                                  qualified: r.qualification?.qualified ?? true,
                                  notes: r.qualification?.notes || '',
                                });
                              }}>资格确认</Button>
                            </Permission>
                          )}
                          {r.status === 'qualified' && (
                            <Permission required="crm:lead:convert">
                              <Button size="small" type="primary" onClick={() => {
                                setConvertLead(r); convertForm.resetFields();
                                convertForm.setFieldsValue({ amount: Number(r.estimated_value || 0) });
                              }}>转商机</Button>
                            </Permission>
                          )}
                          {!['converted', 'lost'].includes(r.status) && (
                            <Permission required="crm:lead:update">
                              <Popconfirm title="标记为流失？" onConfirm={async () => {
                                try { await crmApi.loseLead(r.id); message.success('已标记流失'); loadLead(leadPage); }
                                catch (e: any) { message.error(e?.message || '操作失败'); }
                              }}><Button size="small" danger>流失</Button></Popconfirm>
                            </Permission>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </div>
            ),
          },
          {
            key: 'opportunities', label: '商机',
            children: (
              <div>
                {header('商机', '商机按销售阶段推进，可转报价（sales）与合同；赢单/输单关闭商机', (
                  <Permission required="crm:opportunity:create">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openOpp()}>
                      新增商机
                    </Button>
                  </Permission>
                ))}
                <Space style={{ marginBottom: 16 }}>
                  <Input.Search
                    allowClear style={{ width: 240 }} placeholder="编号/名称/客户"
                    value={keyword} onChange={(e) => setKeyword(e.target.value)}
                    onSearch={() => loadOpp(1)}
                  />
                </Space>
                <Table
                  rowKey="id" size="middle" loading={loading} dataSource={opps}
                  pagination={{ current: oppPage, pageSize: 20, total: oppCount, onChange: loadOpp }}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 140 },
                    { title: '商机名称', dataIndex: 'name', width: 180 },
                    { title: '客户', dataIndex: 'partner_name', width: 150 },
                    { title: '阶段', dataIndex: 'stage_name', width: 110 },
                    { title: '金额', dataIndex: 'amount', width: 110 },
                    {
                      title: '概率', dataIndex: 'probability', width: 70,
                      render: (v: number) => `${v}%`,
                    },
                    {
                      title: '状态', dataIndex: 'status', width: 90,
                      render: (v: string) => <Tag color={OPP_STATUS[v]?.color}>{OPP_STATUS[v]?.text || v}</Tag>,
                    },
                    { title: '报价单', dataIndex: 'quotation_code', width: 130 },
                    {
                      title: '操作', width: 360,
                      render: (_: any, r: any) => (
                        <Space size={4} wrap>
                          {r.status === 'open' && (
                            <>
                              <Permission required="crm:opportunity:update">
                                <Button size="small" onClick={() => openOpp(r)}>编辑</Button>
                              </Permission>
                              <Permission required="crm:opportunity:advance">
                                <Button size="small" onClick={() => {
                                  setAdvanceModal(r); advanceForm.resetFields();
                                  advanceForm.setFieldsValue({ stage_id: r.stage });
                                }}>阶段</Button>
                                <Button size="small" onClick={async () => {
                                  try { await crmApi.winOpportunity(r.id); message.success('商机赢单'); loadOpp(oppPage); }
                                  catch (e: any) { message.error(e?.message || '操作失败'); }
                                }}>赢单</Button>
                              </Permission>
                              <Permission required="crm:opportunity:quote">
                                <Button size="small" onClick={() => {
                                  setQuoteModal(r); quoteForm.resetFields();
                                  quoteForm.setFieldsValue({ quantity: 1 });
                                }}>转报价</Button>
                              </Permission>
                              <Permission required="crm:opportunity:contract">
                                <Button size="small" onClick={() => {
                                  setOppContractModal(r); oppContractForm.resetFields();
                                  oppContractForm.setFieldsValue({
                                    name: `${r.name} 合同`, amount: Number(r.amount || 0),
                                  });
                                }}>转合同</Button>
                              </Permission>
                            </>
                          )}
                          <Permission required="crm:opportunity:delete">
                            <Popconfirm title="删除该商机？" onConfirm={async () => {
                              try { await crmApi.deleteOpportunity(r.id); message.success('已删除'); loadOpp(oppPage); }
                              catch (e: any) { message.error(e?.message || '删除失败'); }
                            }}><Button size="small" danger>删除</Button></Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </div>
            ),
          },
          {
            key: 'activities', label: '跟进活动',
            children: (
              <div>
                {header('跟进活动', '记录电话/拜访/邮件/任务，支持计划、完成与取消', (
                  <Permission required="crm:activity:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      activityForm.resetFields();
                      activityForm.setFieldsValue({ activity_type: 'call' });
                      setActivityModal(true);
                    }}>新增活动</Button>
                  </Permission>
                ))}
                <Table
                  rowKey="id" size="middle" loading={loading} dataSource={activities}
                  pagination={{ current: activityPage, pageSize: 20, total: activityCount, onChange: loadActivity }}
                  columns={[
                    { title: '主题', dataIndex: 'subject', width: 200 },
                    { title: '类型', dataIndex: 'activity_type', width: 100,
                      render: (v: string) => activityLabel(v) },
                    { title: '线索', dataIndex: 'lead_code', width: 130 },
                    { title: '商机', dataIndex: 'opportunity_code', width: 140 },
                    { title: '客户', dataIndex: 'partner_name', width: 140 },
                    { title: '执行人', dataIndex: 'assigned_to_name', width: 100 },
                    { title: '状态', dataIndex: 'status_display', width: 90 },
                    { title: '计划时间', dataIndex: 'scheduled_at', width: 170 },
                    {
                      title: '操作', width: 180,
                      render: (_: any, r: any) => (
                        <Space size={4}>
                          {r.status === 'planned' && (
                            <Permission required="crm:activity:manage">
                              <Button size="small" onClick={() => {
                                setCompleteModal(r); completeForm.resetFields();
                              }}>完成</Button>
                              <Button size="small" danger onClick={async () => {
                                try { await crmApi.cancelActivity(r.id); message.success('已取消'); loadActivity(activityPage); }
                                catch (e: any) { message.error(e?.message || '操作失败'); }
                              }}>取消</Button>
                            </Permission>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </div>
            ),
          },
          {
            key: 'contracts', label: '合同',
            children: (
              <div>
                {header('CRM 合同', '商机/报价转合同，手工合同可直接录入', (
                  <Permission required="crm:contract:create">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openContract()}>
                      新增合同
                    </Button>
                  </Permission>
                ))}
                <Space style={{ marginBottom: 16 }}>
                  <Input.Search
                    allowClear style={{ width: 240 }} placeholder="编号/名称"
                    value={keyword} onChange={(e) => setKeyword(e.target.value)}
                    onSearch={() => loadContract(1)}
                  />
                </Space>
                <Table
                  rowKey="id" size="middle" loading={loading} dataSource={contracts}
                  pagination={{ current: contractPage, pageSize: 20, total: contractCount, onChange: loadContract }}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 140 },
                    { title: '名称', dataIndex: 'name', width: 200 },
                    { title: '客户', dataIndex: 'partner_name', width: 150 },
                    { title: '金额', dataIndex: 'amount', width: 110 },
                    { title: '开始', dataIndex: 'start_date', width: 110 },
                    { title: '结束', dataIndex: 'end_date', width: 110 },
                    { title: '商机', dataIndex: 'opportunity_code', width: 130 },
                    {
                      title: '状态', dataIndex: 'status', width: 90,
                      render: (v: string) => <Tag color={CONTRACT_STATUS[v]?.color}>{CONTRACT_STATUS[v]?.text || v}</Tag>,
                    },
                    {
                      title: '操作', width: 160,
                      render: (_: any, r: any) => (
                        <Space size={4}>
                          <Permission required="crm:contract:update">
                            <Button size="small" onClick={() => openContract(r)}>编辑</Button>
                          </Permission>
                          <Permission required="crm:contract:delete">
                            <Popconfirm title="删除该合同？" onConfirm={async () => {
                              try { await crmApi.deleteContract(r.id); message.success('已删除'); loadContract(contractPage); }
                              catch (e: any) { message.error(e?.message || '删除失败'); }
                            }}><Button size="small" danger>删除</Button></Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </div>
            ),
          },
          {
            key: 'stages', label: '销售阶段',
            children: (
              <div>
                {header('销售阶段', '阶段决定商机成交概率，赢单/输单阶段用于关闭商机', (
                  <Permission required="crm:stage:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openStage()}>
                      新增阶段
                    </Button>
                  </Permission>
                ))}
                <Table
                  rowKey="id" size="middle" dataSource={stages} pagination={false}
                  columns={[
                    { title: '编码', dataIndex: 'code', width: 120 },
                    { title: '名称', dataIndex: 'name', width: 160 },
                    { title: '排序', dataIndex: 'sort_order', width: 80 },
                    { title: '概率', dataIndex: 'probability', width: 80,
                      render: (v: number) => `${v}%` },
                    { title: '赢单', dataIndex: 'is_won', width: 70,
                      render: (v: boolean) => (v ? <Tag color="success">是</Tag> : '-') },
                    { title: '输单', dataIndex: 'is_lost', width: 70,
                      render: (v: boolean) => (v ? <Tag color="error">是</Tag> : '-') },
                    { title: '启用', dataIndex: 'is_active', width: 70,
                      render: (v: boolean) => (v ? '是' : '否') },
                    {
                      title: '操作', width: 160,
                      render: (_: any, r: any) => (
                        <Space size={4}>
                          <Permission required="crm:stage:manage">
                            <Button size="small" onClick={() => openStage(r)}>编辑</Button>
                            <Popconfirm title="删除该阶段？" onConfirm={async () => {
                              try { await crmApi.deleteStage(r.id); message.success('已删除'); loadMeta(); }
                              catch (e: any) { message.error(e?.message || '删除失败'); }
                            }}><Button size="small" danger>删除</Button></Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </div>
            ),
          },
          {
            key: 'sources', label: '线索来源',
            children: (
              <div>
                {header('线索来源', '来源用于线索归因，可关联销售渠道', (
                  <Permission required="crm:source:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      sourceForm.resetFields(); setSourceModal(true);
                    }}>新增来源</Button>
                  </Permission>
                ))}
                <Table
                  rowKey="id" size="middle" dataSource={sources} pagination={false}
                  columns={[
                    { title: '编码', dataIndex: 'code', width: 120 },
                    { title: '名称', dataIndex: 'name', width: 180 },
                    { title: '渠道', dataIndex: 'channel_name', width: 140 },
                    { title: '说明', dataIndex: 'description' },
                  ]}
                />
              </div>
            ),
          },
        ]}
      />

      <Modal title={leadEdit ? '编辑线索' : '新增线索'} open={leadModal}
        onOk={submitLead} onCancel={() => setLeadModal(false)} destroyOnClose>
        <Form form={leadForm} layout="vertical">
          <Form.Item name="name" label="名称/公司" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Space style={{ width: '100%' }} size="large">
            <Form.Item name="contact_person" label="联系人"><Input /></Form.Item>
            <Form.Item name="phone" label="电话"><Input /></Form.Item>
            <Form.Item name="email" label="邮箱"><Input /></Form.Item>
          </Space>
          <Space style={{ width: '100%' }} size="large">
            <Form.Item name="rating" label="评级">
              <Select style={{ width: 120 }} options={[
                { label: '热', value: 'hot' }, { label: '温', value: 'warm' },
                { label: '冷', value: 'cold' },
              ]} />
            </Form.Item>
            <Form.Item name="estimated_value" label="预估金额">
              <InputNumber min={0} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="source_id" label="来源">
              <Select allowClear style={{ width: 160 }}
                options={sources.map((s) => ({ label: s.name, value: s.id }))} />
            </Form.Item>
            <Form.Item name="partner_id" label="已关联客户">
              <Select allowClear showSearch optionFilterProp="label" style={{ width: 200 }}
                options={partnerOptions} />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={`资格确认：${qualifyModal?.name || ''}`} open={!!qualifyModal}
        onOk={submitQualify} onCancel={() => setQualifyModal(null)} destroyOnClose>
        <Form form={qualifyForm} layout="vertical">
          <Form.Item name="score" label="评分"><InputNumber min={0} max={100} style={{ width: 160 }} /></Form.Item>
          <Space size="large">
            <Form.Item name="budget" label="预算" valuePropName="checked"><Select style={{ width: 100 }} options={[{ label: '有', value: true }, { label: '无', value: false }]} /></Form.Item>
            <Form.Item name="authority" label="决策权" valuePropName="checked"><Select style={{ width: 100 }} options={[{ label: '有', value: true }, { label: '无', value: false }]} /></Form.Item>
            <Form.Item name="need" label="需求" valuePropName="checked"><Select style={{ width: 100 }} options={[{ label: '有', value: true }, { label: '无', value: false }]} /></Form.Item>
            <Form.Item name="timing" label="时间表" valuePropName="checked"><Select style={{ width: 100 }} options={[{ label: '有', value: true }, { label: '无', value: false }]} /></Form.Item>
          </Space>
          <Form.Item name="qualified" label="资格通过">
            <Select style={{ width: 120 }} options={[{ label: '通过', value: true }, { label: '未通过', value: false }]} />
          </Form.Item>
          <Form.Item name="notes" label="评估说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={`线索转商机：${convertLead?.name || ''}`} open={!!convertLead}
        onOk={submitConvert} onCancel={() => setConvertLead(null)} destroyOnClose>
        <Form form={convertForm} layout="vertical">
          <Form.Item name="opportunity_name" label="商机名称"><Input placeholder="默认沿用线索名称" /></Form.Item>
          <Form.Item name="amount" label="预计金额"><InputNumber min={0} style={{ width: 200 }} /></Form.Item>
          <Form.Item name="stage_id" label="初始阶段">
            <Select allowClear options={stageOptions} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={oppEdit ? '编辑商机' : '新增商机'} open={oppModal}
        onOk={submitOpp} onCancel={() => setOppModal(false)} destroyOnClose>
        <Form form={oppForm} layout="vertical">
          <Form.Item name="name" label="商机名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={partnerOptions} />
          </Form.Item>
          <Space size="large" style={{ width: '100%' }}>
            <Form.Item name="amount" label="预计金额"><InputNumber min={0} style={{ width: 160 }} /></Form.Item>
            <Form.Item name="stage_id" label="销售阶段"><Select allowClear style={{ width: 180 }} options={stageOptions} /></Form.Item>
          </Space>
          <Form.Item name="expected_close_date" label="预计成交日期"><DatePicker style={{ width: 200 }} /></Form.Item>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={`阶段推进：${advanceModal?.name || ''}`} open={!!advanceModal}
        onOk={submitAdvance} onCancel={() => setAdvanceModal(null)} destroyOnClose>
        <Form form={advanceForm} layout="vertical">
          <Form.Item name="stage_id" label="目标阶段" rules={[{ required: true }]}>
            <Select options={stageOptions} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={`转报价：${quoteModal?.name || ''}`} open={!!quoteModal}
        onOk={submitQuote} onCancel={() => setQuoteModal(null)} destroyOnClose>
        <Form form={quoteForm} layout="vertical">
          <Form.Item name="sku_id" label="SKU ID" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: 180 }} />
          </Form.Item>
          <Space size="large">
            <Form.Item name="quantity" label="数量" rules={[{ required: true }]}>
              <InputNumber min={0.0001} style={{ width: 140 }} />
            </Form.Item>
            <Form.Item name="unit_price" label="单价" rules={[{ required: true }]}>
              <InputNumber min={0} style={{ width: 140 }} />
            </Form.Item>
          </Space>
          <Form.Item name="valid_until" label="有效期至"><DatePicker style={{ width: 200 }} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={`转合同：${oppContractModal?.name || ''}`} open={!!oppContractModal}
        onOk={submitOppContract} onCancel={() => setOppContractModal(null)} destroyOnClose>
        <Form form={oppContractForm} layout="vertical">
          <Form.Item name="name" label="合同名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="amount" label="合同金额"><InputNumber min={0} style={{ width: 200 }} /></Form.Item>
          <Space size="large">
            <Form.Item name="start_date" label="开始日期"><DatePicker /></Form.Item>
            <Form.Item name="end_date" label="结束日期"><DatePicker /></Form.Item>
            <Form.Item name="signed_at" label="签署日期"><DatePicker /></Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新增跟进活动" open={activityModal}
        onOk={submitActivity} onCancel={() => setActivityModal(false)} destroyOnClose>
        <Form form={activityForm} layout="vertical">
          <Form.Item name="subject" label="主题" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="activity_type" label="类型"><Select options={ACTIVITY_TYPES} /></Form.Item>
          <Space size="large" style={{ width: '100%' }}>
            <Form.Item name="lead_id" label="线索"><InputNumber min={1} style={{ width: 130 }} /></Form.Item>
            <Form.Item name="opportunity_id" label="商机"><InputNumber min={1} style={{ width: 130 }} /></Form.Item>
            <Form.Item name="partner_id" label="客户">
              <Select allowClear showSearch optionFilterProp="label" style={{ width: 200 }} options={partnerOptions} />
            </Form.Item>
          </Space>
          <Form.Item name="scheduled_at" label="计划时间"><DatePicker showTime /></Form.Item>
          <Form.Item name="description" label="内容"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="完成活动" open={!!completeModal}
        onOk={submitComplete} onCancel={() => setCompleteModal(null)} destroyOnClose>
        <Form form={completeForm} layout="vertical">
          <Form.Item name="outcome" label="结果"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={contractEdit ? '编辑合同' : '新增合同'} open={contractModal}
        onOk={submitContract} onCancel={() => setContractModal(false)} destroyOnClose>
        <Form form={contractForm} layout="vertical">
          <Form.Item name="name" label="合同名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={partnerOptions} />
          </Form.Item>
          <Space size="large">
            <Form.Item name="amount" label="金额"><InputNumber min={0} style={{ width: 160 }} /></Form.Item>
            <Form.Item name="start_date" label="开始日期"><DatePicker /></Form.Item>
            <Form.Item name="end_date" label="结束日期"><DatePicker /></Form.Item>
          </Space>
          <Space size="large">
            <Form.Item name="signed_at" label="签署日期"><DatePicker /></Form.Item>
            {contractEdit && (
              <Form.Item name="status" label="状态">
                <Select style={{ width: 140 }} options={Object.keys(CONTRACT_STATUS).map((k) => ({ label: CONTRACT_STATUS[k].text, value: k }))} />
              </Form.Item>
            )}
          </Space>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={stageEdit ? '编辑销售阶段' : '新增销售阶段'} open={stageModal}
        onOk={submitStage} onCancel={() => setStageModal(false)} destroyOnClose>
        <Form form={stageForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!stageEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Space size="large">
            <Form.Item name="sort_order" label="排序"><InputNumber min={0} /></Form.Item>
            <Form.Item name="probability" label="概率(%)"><InputNumber min={0} max={100} /></Form.Item>
          </Space>
          <Space size="large">
            <Form.Item name="is_won" label="赢单"><Select style={{ width: 100 }} options={[{ label: '是', value: true }, { label: '否', value: false }]} /></Form.Item>
            <Form.Item name="is_lost" label="输单"><Select style={{ width: 100 }} options={[{ label: '是', value: true }, { label: '否', value: false }]} /></Form.Item>
            <Form.Item name="is_active" label="启用"><Select style={{ width: 100 }} options={[{ label: '是', value: true }, { label: '否', value: false }]} /></Form.Item>
          </Space>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新增线索来源" open={sourceModal}
        onOk={submitSource} onCancel={() => setSourceModal(false)} destroyOnClose>
        <Form form={sourceForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CrmCenter;
