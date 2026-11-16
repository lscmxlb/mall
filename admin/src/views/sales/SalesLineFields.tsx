// 销售报价/订单通用明细编辑表（需放在 Form 内使用）
import React from 'react';
import { Button, Form, Input, InputNumber, Select, Table } from 'antd';
import { SkuSelect } from '../../views/warehouse/common';

const SalesLineFields: React.FC<{ uoms: any[] }> = ({ uoms }) => (
  <Form.List name="lines">
    {(fields, { add, remove }) => (
      <div>
        <div style={{ marginBottom: 8, fontWeight: 500 }}>单据明细</div>
        <Table
          dataSource={fields}
          rowKey="key"
          pagination={false}
          size="small"
          scroll={{ x: 1000 }}
          columns={[
            {
              title: 'SKU', key: 'sku', width: 260,
              render: (_: any, field: any) => (
                <Form.Item
                  name={[field.name, 'sku_id']}
                  rules={[{ required: true, message: '请选择 SKU' }]}
                  style={{ marginBottom: 0 }}
                >
                  <SkuSelect />
                </Form.Item>
              ),
            },
            {
              title: '数量', key: 'quantity', width: 110,
              render: (_: any, field: any) => (
                <Form.Item
                  name={[field.name, 'quantity']}
                  rules={[{ required: true, message: '请填写数量' }]}
                  style={{ marginBottom: 0 }}
                >
                  <InputNumber min={0.0001} style={{ width: '100%' }} />
                </Form.Item>
              ),
            },
            {
              title: '单位', key: 'uom', width: 130,
              render: (_: any, field: any) => (
                <Form.Item name={[field.name, 'uom_id']} style={{ marginBottom: 0 }}>
                  <Select
                    allowClear
                    showSearch
                    optionFilterProp="label"
                    placeholder="基本单位"
                    options={uoms.map((u: any) => ({ label: `${u.name}（${u.symbol || ''}）`, value: u.id }))}
                  />
                </Form.Item>
              ),
            },
            {
              title: '单价', key: 'unit_price', width: 130,
              render: (_: any, field: any) => (
                <Form.Item name={[field.name, 'unit_price']} style={{ marginBottom: 0 }}>
                  <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                </Form.Item>
              ),
            },
            {
              title: '折扣(%)', key: 'discount_percent', width: 110,
              render: (_: any, field: any) => (
                <Form.Item name={[field.name, 'discount_percent']} style={{ marginBottom: 0 }}>
                  <InputNumber min={0} max={100} precision={4} style={{ width: '100%' }} />
                </Form.Item>
              ),
            },
            {
              title: '税率', key: 'tax_rate', width: 100,
              render: (_: any, field: any) => (
                <Form.Item name={[field.name, 'tax_rate']} style={{ marginBottom: 0 }}>
                  <InputNumber min={0} max={1} precision={4} style={{ width: '100%' }} />
                </Form.Item>
              ),
            },
            {
              title: '说明', key: 'description',
              render: (_: any, field: any) => (
                <Form.Item name={[field.name, 'description']} style={{ marginBottom: 0 }}>
                  <Input />
                </Form.Item>
              ),
            },
            {
              title: '', key: 'op', width: 60,
              render: (_: any, field: any) => (
                <Button type="link" danger onClick={() => remove(field.name)}>删</Button>
              ),
            },
          ]}
        />
        <Button type="dashed" block style={{ marginTop: 8 }} onClick={() => add({ quantity: 1 })}>
          + 添加明细
        </Button>
      </div>
    )}
  </Form.List>
);

export default SalesLineFields;