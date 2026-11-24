import React, { useState } from 'react';
import { Button, Form, Input, InputNumber, Modal, Space, Table, Tag, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { usePagedList } from './shared';

const { TextArea } = Input;

const STATUS_COLORS: Record<number, string> = { 0: 'orange', 1: 'green', 2: 'red' };
const STATUS_TEXT: Record<number, string> = { 0: '待审核', 1: '已通过', 2: '已驳回' };

export type ApplyKind = 'spread' | 'leader' | 'group';

const ApplyAuditTab: React.FC<{ kind: ApplyKind }> = ({ kind }) => {
  const [reloadToken, setReloadToken] = useState(0);
  const [auditing, setAuditing] = useState<any>(null);
  const [form] = Form.useForm();
  const endpoint = kind === 'spread' ? 'spread-applies' : kind === 'leader' ? 'leader-applies' : 'group-leader-applies';
  const list = usePagedList(
    (query) => apiClient.get(`/distribution/${endpoint}/`, query),
    {},
    reloadToken,
  );

  const audit = async (approved: boolean) => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/distribution/${endpoint}/${auditing.id}/audit/`, {
        approve: approved,
        remark: values.remark || '',
        store: values.store || undefined,
      });
      message.success(approved ? '已通过' : '已驳回');
      setAuditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '审核失败');
    }
  };

  const columns: any[] = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '申请人', dataIndex: 'applicant_username', width: 140 },
    ...(kind === 'spread'
      ? [
          { title: '姓名', dataIndex: 'real_name', width: 110 },
          { title: '手机号', dataIndex: 'phone', width: 130 },
          {
            title: '申请来源', dataIndex: 'apply_leader', width: 110,
            render: (v: boolean) => (v ? '分销+团长' : '分销'),
          },
          { title: '申请内容', dataIndex: 'content', ellipsis: true },
        ]
      : kind === 'leader'
        ? [
            { title: '姓名', dataIndex: 'name', width: 110 },
            { title: '手机号', dataIndex: 'phone', width: 130 },
            { title: '区域', dataIndex: 'area', width: 130 },
            { title: '负责人', dataIndex: 'supervisor_username', width: 130 },
            {
              title: '来源', dataIndex: 'source', width: 110,
              render: (v: number) => (v === 1 ? '分销页申请' : '团长端申请'),
            },
          ]
        : [
            {
              title: '申请类型', dataIndex: 'apply_type', width: 110,
              render: (v: number) => (v === 1 ? '开设网点' : '关闭网点'),
            },
            { title: '网点ID', dataIndex: 'store', width: 90 },
            { title: '申请内容', dataIndex: 'payload', ellipsis: true, render: (v: any) => JSON.stringify(v || {}) },
          ]),
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number) => <Tag color={STATUS_COLORS[v]}>{STATUS_TEXT[v] || v}</Tag>,
    },
    { title: '审核备注', dataIndex: kind === 'spread' ? 'refusal_reason' : 'audit_remark', width: 160, ellipsis: true },
    { title: '申请时间', dataIndex: 'created_at', width: 170 },
    {
      title: '操作', key: 'action', width: 110,
      render: (_: any, row: any) => (
        row.status === 0 ? (
          <Button type="link" size="small" onClick={() => { setAuditing(row); form.resetFields(); }}>审核</Button>
        ) : <span style={{ color: '#8c8c8c' }}>已处理</span>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1200 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={columns}
      />
      <Modal
        title="审核申请"
        open={!!auditing}
        onCancel={() => setAuditing(null)}
        footer={[
          <Button key="cancel" onClick={() => setAuditing(null)}>取消</Button>,
          <Button key="reject" danger onClick={() => audit(false)}>驳回</Button>,
          <Button key="approve" type="primary" onClick={() => audit(true)}>通过</Button>,
        ]}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="remark" label="审核备注"><TextArea rows={3} /></Form.Item>
          {kind === 'leader' && (
            <Form.Item name="store" label="通过时分配门店 ID">
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
          )}
        </Form>
      </Modal>
    </div>
  );
};

export default ApplyAuditTab;