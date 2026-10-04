import React, { useCallback, useEffect, useState } from 'react';
import { Button, Card, Table, Tag, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ReloadOutlined } from '@ant-design/icons';
import { consoleApi, type ModuleInfo } from '../services/consoleApi';

const PlatformModules: React.FC = () => {
  const [list, setList] = useState<ModuleInfo[]>([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await consoleApi.modules();
      setList(payload.results || []);
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const columns: ColumnsType<ModuleInfo> = [
    { title: '排序', dataIndex: 'sort', width: 70 },
    { title: '模块', dataIndex: 'name', width: 150 },
    { title: '编码', dataIndex: 'code', width: 110 },
    { title: '说明', dataIndex: 'description', render: (value: string) => value || '-' },
    {
      title: '默认状态',
      dataIndex: 'is_default_enabled',
      width: 100,
      render: (value: boolean) =>
        value ? <Tag color="green">默认开启</Tag> : <Tag color="orange">默认关闭</Tag>,
    },
    {
      title: '租户覆盖',
      dataIndex: 'override_count',
      width: 100,
      render: (count: number) => `${count || 0} 个租户`,
    },
  ];

  return (
    <Card
      title="模块注册表"
      extra={
        <Button icon={<ReloadOutlined />} onClick={load}>
          刷新
        </Button>
      }
    >
      <p style={{ color: '#8c8c8c', marginTop: 0 }}>
        模块为平台注册的可用能力；租户级开关在「租户管理 → 模块配置」中按租户调整，关闭后对应模块接口返回 403 并从菜单中隐藏。
      </p>
      <Table rowKey="code" size="middle" loading={loading} columns={columns} dataSource={list} />
    </Card>
  );
};

export default PlatformModules;
