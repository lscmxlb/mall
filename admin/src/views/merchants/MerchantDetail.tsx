import React, { useState, useEffect } from 'react';
import { Descriptions, Card, Button, Space, Tag, Image, Spin, message, Divider, Popconfirm, Modal, Input } from 'antd';
import { ArrowLeftOutlined, EditOutlined, CheckCircleOutlined, CloseCircleOutlined, StopOutlined, UserAddOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';
import { hasPermissionKey } from '../../utils/permissions';

const { TextArea } = Input;

const statusLabels: Record<string, string> = { pending: '待审核', approved: '已通过', suspended: '已停用', rejected: '已驳回' };
const statusColors: Record<string, string> = { pending: 'orange', approved: 'green', suspended: 'red', rejected: 'default' };

const MerchantDetail: React.FC = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [merchant, setMerchant] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [reviewAction, setReviewAction] = useState<'approve' | 'reject' | null>(null);
  const [reviewComment, setReviewComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [accountModal, setAccountModal] = useState(false);
  const [accountUsername, setAccountUsername] = useState('');
  const [accountPassword, setAccountPassword] = useState('');
  const [accountSubmitting, setAccountSubmitting] = useState(false);

  useEffect(() => {
    if (id) fetchMerchant(Number(id));
  }, [id]);

  const fetchMerchant = async (merchantId: number) => {
    setLoading(true);
    try {
      const res = await merchantApi.detail(merchantId);
      setMerchant(res?.data ?? res);
    } catch {
      message.error('获取入驻商详情失败');
    } finally {
      setLoading(false);
    }
  };

  const handleToggleStatus = async (action: 'suspend' | 'resume') => {
    try {
      await merchantApi[action](merchant.id);
      message.success(action === 'suspend' ? '已停用' : '已恢复');
      fetchMerchant(merchant.id);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const submitReview = async () => {
    if (!reviewAction) return;
    setSubmitting(true);
    try {
      await merchantApi[reviewAction](merchant.id, { comment: reviewComment });
      message.success(reviewAction === 'approve' ? '已审核通过' : '已驳回');
      setReviewAction(null);
      setReviewComment('');
      fetchMerchant(merchant.id);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    } finally {
      setSubmitting(false);
    }
  };

  const openAccountModal = () => {
    setAccountUsername(merchant.owner_username || '');
    setAccountPassword('');
    setAccountModal(true);
  };

  const submitAccount = async () => {
    if (!accountUsername.trim()) {
      message.warning('请输入账号');
      return;
    }
    if (accountPassword.length < 6) {
      message.warning('密码至少 6 位');
      return;
    }
    setAccountSubmitting(true);
    try {
      const res = await merchantApi.bindAccount(merchant.id, { username: accountUsername.trim(), password: accountPassword });
      const payload = res?.data ?? res;
      message.success(payload?.message || '账号已开通');
      setAccountModal(false);
      fetchMerchant(merchant.id);
    } catch (e: any) {
      message.error(e?.message || '账号开通失败');
    } finally {
      setAccountSubmitting(false);
    }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!merchant) return <div style={{ padding: 24 }}>入驻商不存在</div>;

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/merchants')}>返回列表</Button>
          <Button type="primary" icon={<EditOutlined />} onClick={() => navigate(`/merchants/${merchant.id}/edit`)}>编辑</Button>
          {merchant.status === 'pending' && (
            <>
              <Button icon={<CheckCircleOutlined />} onClick={() => { setReviewAction('approve'); setReviewComment(''); }}>审核通过</Button>
              <Button danger icon={<CloseCircleOutlined />} onClick={() => { setReviewAction('reject'); setReviewComment(''); }}>驳回</Button>
            </>
          )}
          {merchant.status === 'approved' && (
            <Popconfirm title="确定停用此入驻商？" onConfirm={() => handleToggleStatus('suspend')}>
              <Button danger icon={<StopOutlined />}>停用</Button>
            </Popconfirm>
          )}
          {merchant.status === 'suspended' && (
            <Popconfirm title="确定恢复此入驻商？" onConfirm={() => handleToggleStatus('resume')}>
              <Button icon={<CheckCircleOutlined />}>恢复</Button>
            </Popconfirm>
          )}
          {merchant.status === 'approved' && hasPermissionKey('mall:merchant:account') && (
            <Button icon={<UserAddOutlined />} onClick={openAccountModal}>
              {merchant.owner_username ? '重置账号' : '开通账号'}
            </Button>
          )}
        </Space>
      </div>
      <Card title={merchant.name} extra={<Tag color={statusColors[merchant.status]}>{statusLabels[merchant.status]}</Tag>}>
        <Descriptions bordered column={2}>
          <Descriptions.Item label="编码">{merchant.code}</Descriptions.Item>
          <Descriptions.Item label="联系人">{merchant.contact_name || '-'}</Descriptions.Item>
          <Descriptions.Item label="联系电话">{merchant.phone || '-'}</Descriptions.Item>
          <Descriptions.Item label="营业执照号">{merchant.license_number || '-'}</Descriptions.Item>
          <Descriptions.Item label="佣金率覆盖">{merchant.commission_rate ? `${(Number(merchant.commission_rate) * 100).toFixed(2)}%` : '按类目'}</Descriptions.Item>
          <Descriptions.Item label="主理人账号">{merchant.owner_username || '未开通'}</Descriptions.Item>
          <Descriptions.Item label="审核时间">{merchant.approved_at ? new Date(merchant.approved_at).toLocaleString() : '-'}</Descriptions.Item>
          <Descriptions.Item label="创建时间">{merchant.created_at ? new Date(merchant.created_at).toLocaleString() : '-'}</Descriptions.Item>
          <Descriptions.Item label="更新时间">{merchant.updated_at ? new Date(merchant.updated_at).toLocaleString() : '-'}</Descriptions.Item>
          <Descriptions.Item label="Logo" span={1}>
            {merchant.logo?.url ? <Image src={merchant.logo.url} width={120} /> : '-'}
          </Descriptions.Item>
          <Descriptions.Item label="营业执照" span={1}>
            {merchant.business_license?.url ? <Image src={merchant.business_license.url} width={160} /> : '-'}
          </Descriptions.Item>
        </Descriptions>
        {merchant.description && (
          <>
            <Divider />
            <h4>简介</h4>
            <p>{merchant.description}</p>
          </>
        )}
        {merchant.review_comment && (
          <>
            <Divider />
            <h4>审核意见</h4>
            <p>{merchant.review_comment}</p>
          </>
        )}
      </Card>
      <Modal
        title={reviewAction === 'approve' ? '审核通过' : '驳回申请'}
        open={!!reviewAction}
        onOk={submitReview}
        onCancel={() => { setReviewAction(null); setReviewComment(''); }}
        confirmLoading={submitting}
        okText={reviewAction === 'approve' ? '通过' : '驳回'}
        okButtonProps={{ danger: reviewAction === 'reject' }}
        cancelText="取消"
      >
        <div style={{ marginTop: 16 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>审核意见（可选）：</label>
          <TextArea rows={3} value={reviewComment} onChange={e => setReviewComment(e.target.value)} placeholder="填写审核意见" />
        </div>
      </Modal>
      <Modal
        title={merchant.owner_username ? '重置主理人账号' : '开通主理人账号'}
        open={accountModal}
        onOk={submitAccount}
        onCancel={() => setAccountModal(false)}
        confirmLoading={accountSubmitting}
        okText="保存"
        cancelText="取消"
      >
        <div style={{ marginTop: 16 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>账号（登录用户名）：</label>
          <Input value={accountUsername} onChange={e => setAccountUsername(e.target.value)} placeholder="登录用户名" />
        </div>
        <div style={{ marginTop: 16 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>密码（至少 6 位）：</label>
          <Input.Password value={accountPassword} onChange={e => setAccountPassword(e.target.value)} placeholder="登录密码" />
        </div>
        <p style={{ marginTop: 12, color: '#999' }}>
          账号绑定「入驻商主理人」角色，登录后仅可访问入驻商工作台（我的商品/订单/结算单），数据范围限本入驻商。
        </p>
      </Modal>
    </div>
  );
};

export default MerchantDetail;
