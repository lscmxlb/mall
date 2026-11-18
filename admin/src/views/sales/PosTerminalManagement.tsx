import React, { useEffect, useState } from 'react';
import { Tag } from 'antd';
import CrudPage from '../../components/m3/CrudPage';
import { posApi } from '../../services/m3Api';

const PosTerminalManagement: React.FC = () => {
  const [layoutOptions, setLayoutOptions] = useState<{ label: string; value: number }[]>([]);

  useEffect(() => {
    posApi.keyLayouts({ is_active: 'true' })
      .then((res) => {
        const rows = res.data?.results || [];
        setLayoutOptions(rows.map((l: any) => ({
          label: `${l.name}${l.is_default ? '（默认）' : ''}`,
          value: l.id,
        })));
      })
      // 无键位查看权限时静默降级为空选项，不影响终端维护
      .catch(() => setLayoutOptions([]));
  }, []);

  return (
    <CrudPage
      title="收银终端"
      subtitle="终端绑定仓库/价目表/默认客户与币种；可选绑定键位布局，留空用全局默认布局"
      api={{
        list: posApi.terminals,
        create: posApi.createTerminal,
        update: posApi.updateTerminal,
        delete: posApi.deleteTerminal,
      }}
      permissionPrefix="sales:terminal"
      createLabel="新增终端"
      transformEdit={(record) => ({
        code: record.code,
        name: record.name,
        warehouse_id: record.warehouse,
        price_list_id: record.price_list,
        customer_id: record.customer,
        currency_id: record.currency,
        key_layout_id: record.key_layout,
        is_active: record.is_active,
        note: record.note,
      })}
      transformSubmit={(values) => ({
        ...values,
        key_layout_id: values.key_layout_id ?? null,
      })}
      columns={[
        { title: '编码', dataIndex: 'code', width: 140 },
        { title: '名称', dataIndex: 'name' },
        { title: '仓库', dataIndex: 'warehouse_name', width: 140 },
        { title: '价目表', dataIndex: 'price_list_code', width: 120, render: (v: string) => v || '-' },
        { title: '默认客户', dataIndex: 'customer_name', width: 140, render: (v: string) => v || '-' },
        { title: '币种', dataIndex: 'currency_code', width: 90, render: (v: string) => v || '-' },
        {
          title: '键位布局', dataIndex: 'key_layout_name', width: 150,
          render: (v: string) => v || '全局默认',
        },
        {
          title: '状态', dataIndex: 'is_active', width: 90,
          render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
        },
        { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
      ]}
      fields={[
        { name: 'code', label: '编码（留空自动生成）' },
        { name: 'name', label: '终端名称', required: true },
        { name: 'warehouse_id', label: '仓库', type: 'warehouse', required: true },
        { name: 'price_list_id', label: '价目表', type: 'priceList', priceListType: 'sales' },
        { name: 'customer_id', label: '默认客户', type: 'partner', partnerType: 'customer' },
        { name: 'currency_id', label: '币种', type: 'currency' },
        {
          name: 'key_layout_id', label: '键位布局', type: 'select', options: layoutOptions,
          help: '留空使用「全局默认」布局；可清空解绑',
        },
        { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
        { name: 'note', label: '备注', type: 'textarea', rows: 2 },
      ]}
    />
  );
};

export default PosTerminalManagement;
