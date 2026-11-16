import React, { useEffect, useState } from 'react';
import {
  Button, Drawer, Input, Modal, Popconfirm, Space, Table, Tag, message,
} from 'antd';
import {
  EyeOutlined, PlayCircleOutlined, ReloadOutlined, RollbackOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { assetDepreciationApi } from '../../services/api';

const DOC_STATUS_META: Record<string, { color: string; text: string }> = {
  DR: { color: 'default', text: '草稿' },
  IP: { color: 'processing', text: '处理中' },
  CO: { color: 'green', text: '已完成' },
  CL: { color: 'default', text: '已关闭' },
  VO: { color: 'red', text: '已作废' },
  RE: { color: 'orange', text: '已冲销' },
};

const DepreciationManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [periodFilter, setPeriodFilter] = useState('');
  const [period, setPeriod] = useState(dayjs().format('YYYYMM'));
  const [preview, setPreview] = useState<any>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailOpen, setDetailOpen] = useState(false);

  const load = async (p = 1, pf = periodFilter) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (pf.trim()) params.period = pf.trim();
      const res = await assetDepreciationApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载计提单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const doPreview = async () => {
    try {
      const res = await assetDepreciationApi.preview({ period: period.trim() });
      setPreview(res.data);
      setPreviewOpen(true);
    } catch (e: any) {
      message.error(e?.message || '预览失败');
    }
  };

  const doCreate = async () => {
    try {
      const res = await assetDepreciationApi.create({ period: period.trim() });
      message.success(`计提单 ${res.data?.code || ''} 已生成`);
      setPreviewOpen(false);
      load(1);
    } catch (e: any) {
      message.error(e?.message || '生成失败');
    }
  };

  const doRun = async () => {
    try {
      const res = await assetDepreciationApi.run({ period: period.trim() });
      message.success(`期间 ${res.data?.period || period} 计提已完成`);
      load(1);
    } catch (e: any) {
      message.error(e?.message || '计提失败');
    }
  };

  const doComplete = async (record: any) => {
    try {
      await assetDepreciationApi.complete(record.id);
      message.success('计提单已完成并过账');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '完成失败');
    }
  };

  const doVoid = async (record: any) => {
    try {
      await assetDepreciationApi.void(record.id);
      message.success('计提单已冲销');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '冲销失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await assetDepreciationApi.remove(record.id);
      message.success('计提单已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await assetDepreciationApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>折旧计提</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            按月对在用资产计提折旧：借 折旧费用 / 贷 累计折旧；同一期间只能有一张有效计提单
          </div>
        </div>
        <Space wrap>
          <Input
            style={{ width: 120 }}
            placeholder="YYYYMM"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
          />
          <Button icon={<EyeOutlined />} onClick={doPreview}>预览</Button>
          <Permission required="asset:depreciation:run">
            <Button onClick={doCreate}>生成草稿</Button>
          </Permission>
          <Permission required="asset:depreciation:run">
            <Popconfirm title={`按 ${period} 一键计提并过账？`} onConfirm={doRun}>
              <Button type="primary" icon={<PlayCircleOutlined />}>一键计提</Button>
            </Popconfirm>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 160 }}
          placeholder="按期间筛选"
          value={periodFilter}
          onChange={(e) => setPeriodFilter(e.target.value)}
          onSearch={() => load(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{
          current: page, pageSize: 20, total: count, showSizeChanger: false,
          onChange: (p) => load(p),
        }}
        columns={[
          { title: '计提单号', dataIndex: 'code', width: 160 },
          { title: '期间', dataIndex: 'period', width: 100 },
          { title: '业务日期', dataIndex: 'doc_date', width: 110 },
          { title: '资产数', dataIndex: 'line_count', width: 90 },
          {
            title: '计提合计', dataIndex: 'total_amount', width: 130,
            render: (v: any) => money(v),
          },
          {
            title: '状态', dataIndex: 'doc_status', width: 100,
            render: (v: string) => (
              <Tag color={DOC_STATUS_META[v]?.color || 'default'}>
                {DOC_STATUS_META[v]?.text || v}
              </Tag>
            ),
          },
          {
            title: '过账', dataIndex: 'posted', width: 70,
            render: (v: string) => (v === 'Y' ? <Tag color="green">已过账</Tag> : '-'),
          },
          {
            title: '操作', key: 'action', width: 240,
            render: (_: any, record: any) => (
              <Space size={0}>
                <Button type="link" size="small" onClick={() => openDetail(record)}>明细</Button>
                <Permission required="asset:depreciation:run">
                  {record.doc_status === 'DR' && (
                    <Button type="link" size="small" onClick={() => doComplete(record)}>
                      完成
                    </Button>
                  )}
                  {record.doc_status === 'CO' && (
                    <Popconfirm title="冲销该计提单？将回滚累计折旧并生成冲销凭证"
                      onConfirm={() => doVoid(record)}>
                      <Button type="link" size="small" icon={<RollbackOutlined />}>
                        冲销
                      </Button>
                    </Popconfirm>
                  )}
                  {record.doc_status === 'DR' && (
                    <Popconfirm title="删除该草稿计提单？" onConfirm={() => doRemove(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  )}
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={`折旧预览 - ${preview?.period || ''}`}
        open={previewOpen}
        onCancel={() => setPreviewOpen(false)}
        footer={[
          <Button key="close" onClick={() => setPreviewOpen(false)}>关闭</Button>,
          <Permission key="create" required="asset:depreciation:run">
            <Button type="primary" onClick={doCreate}>生成草稿</Button>
          </Permission>,
        ]}
        width={820}
      >
        <div style={{ marginBottom: 12 }}>
          本期应计提：<strong>{money(preview?.total_amount)}</strong>
          （{preview?.rows?.length || 0} 项资产）
        </div>
        <Table
          rowKey="asset_id"
          size="small"
          dataSource={preview?.rows || []}
          pagination={false}
          columns={[
            { title: '资产编号', dataIndex: 'asset_code' },
            { title: '资产名称', dataIndex: 'asset_name' },
            {
              title: '方法', dataIndex: 'method',
              render: (v: string) => (v === 'units' ? '工作量法' : '直线法'),
            },
            { title: '工作量', dataIndex: 'units' },
            { title: '本期折旧', dataIndex: 'amount', render: (v: any) => money(v) },
            {
              title: '累计（前→后）', key: 'acc',
              render: (_: any, r: any) => `${money(r.accumulated_before)} → ${money(r.accumulated_after)}`,
            },
          ]}
        />
      </Modal>

      <Drawer
        title={detail ? `${detail.code} 计提明细` : '计提明细'}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={760}
      >
        {detail && (
          <>
            <div style={{ marginBottom: 12 }}>
              期间 {detail.period}，合计 <strong>{money(detail.total_amount)}</strong>，
              状态 {DOC_STATUS_META[detail.doc_status]?.text || detail.doc_status}
            </div>
            <Table
              rowKey="id"
              size="small"
              dataSource={detail.lines || []}
              pagination={false}
              columns={[
                { title: '资产编号', dataIndex: 'asset_code' },
                { title: '资产名称', dataIndex: 'asset_name' },
                {
                  title: '方法', dataIndex: 'method',
                  render: (v: string) => (v === 'units' ? '工作量法' : '直线法'),
                },
                { title: '工作量', dataIndex: 'units' },
                { title: '本期折旧', dataIndex: 'amount', render: (v: any) => money(v) },
                {
                  title: '累计（前→后）', key: 'acc',
                  render: (_: any, r: any) =>
                    `${money(r.accumulated_before)} → ${money(r.accumulated_after)}`,
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default DepreciationManagement;
