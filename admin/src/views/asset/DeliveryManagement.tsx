import React, { useEffect, useState } from 'react';
import { Button, Select, Space, Table, Tag, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { assetDeliveryApi } from '../../services/api';

const STATUS_OPTIONS = [
  { label: '已领用', value: 'delivered' },
  { label: '已归还', value: 'returned' },
];

const DeliveryManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string | undefined>('delivered');

  const load = async (p = 1, status = statusFilter) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (status) params.status = status;
      const res = await assetDeliveryApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载领用记录失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const doReturn = async (record: any) => {
    try {
      await assetDeliveryApi.returnAsset(record.id);
      message.success('资产已归还');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '归还失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>资产领用与归还</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            登记资产交付员工使用的情况，归还后资产可再次领用
          </div>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
      </div>

      <Space style={{ marginBottom: 16 }}>
        <Select
          allowClear
          style={{ width: 150 }}
          placeholder="状态"
          options={STATUS_OPTIONS}
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v); load(1, v); }}
        />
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
          { title: '领用单号', dataIndex: 'code', width: 150 },
          { title: '资产编号', dataIndex: 'asset_code', width: 140 },
          { title: '资产名称', dataIndex: 'asset_name', width: 180 },
          { title: '领用人', dataIndex: 'employee_name', width: 120 },
          { title: '领用日期', dataIndex: 'delivery_date', width: 110 },
          {
            title: '预计归还', dataIndex: 'expected_return_date', width: 110,
            render: (v: string) => v || '-',
          },
          {
            title: '实际归还', dataIndex: 'returned_at', width: 110,
            render: (v: string) => v || '-',
          },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: string) => (
              <Tag color={v === 'returned' ? 'default' : 'green'}>{v === 'returned' ? '已归还' : '已领用'}</Tag>
            ),
          },
          { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 110,
            render: (_: any, record: any) => (
              record.status === 'delivered' ? (
                <Permission required="asset:delivery:manage">
                  <Button type="link" size="small" onClick={() => doReturn(record)}>归还</Button>
                </Permission>
              ) : '-'
            ),
          },
        ]}
      />
    </div>
  );
};

export default DeliveryManagement;
