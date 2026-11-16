import React, { useEffect, useState } from 'react';
import {
  Button, Card, DatePicker, Descriptions, Form, InputNumber, Select, message,
} from 'antd';
import { CalculatorOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { SkuSelect } from '../../views/warehouse/common';
import { PartnerSelect, money, useCurrencies } from '../../components/m3/common';
import { pricingApi } from '../../services/m3Api';
import { uomApi } from '../../services/api';

const QuickQuote: React.FC = () => {
  const [form] = Form.useForm();
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [uoms, setUoms] = useState<any[]>([]);
  const currencies = useCurrencies();

  useEffect(() => {
    uomApi.list({ is_active: 'true' })
      .then((res: any) => setUoms(res.data?.results || []))
      .catch(() => {});
  }, []);

  const submit = async () => {
    const values = await form.validateFields();
    setLoading(true);
    try {
      const res = await pricingApi.quote({
        sku_id: values.sku_id,
        partner_id: values.partner_id,
        qty: values.qty,
        list_type: values.list_type,
        currency_id: values.currency_id,
        uom_id: values.uom_id,
        date: values.date ? dayjs(values.date).format('YYYY-MM-DD') : undefined,
      });
      setResult(res.data);
    } catch (e: any) {
      setResult(null);
      message.error(e?.message || '取价失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2>快速报价</h2>
      <div style={{ color: '#888', fontSize: 12, marginBottom: 16 }}>
        按 SKU/客户/数量/日期 解析生效价目表、版本、客户专属价与阶梯折扣
      </div>
      <Card>
        <Form
          form={form}
          layout="vertical"
          initialValues={{ qty: 1, list_type: 'sales' }}
          style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 16px', maxWidth: 900 }}
        >
          <Form.Item name="sku_id" label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}>
            <SkuSelect />
          </Form.Item>
          <Form.Item name="partner_id" label="客户">
            <PartnerSelect type="customer" />
          </Form.Item>
          <Form.Item name="qty" label="数量" rules={[{ required: true }]}>
            <InputNumber min={0.0001} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="list_type" label="价目表类型" rules={[{ required: true }]}>
            <Select
              options={[
                { label: '销售价目表', value: 'sales' },
                { label: '采购价目表', value: 'purchase' },
              ]}
            />
          </Form.Item>
          <Form.Item name="date" label="取价日期（留空=今天）">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="currency_id" label="币种">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={currencies.map((c: any) => ({ label: `${c.code} ${c.name || ''}`, value: c.id }))}
            />
          </Form.Item>
          <Form.Item name="uom_id" label="计量单位（留空=基本单位）">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={uoms.map((u: any) => ({ label: `${u.name}（${u.symbol || ''}）`, value: u.id }))}
            />
          </Form.Item>
          <Form.Item label=" " colon={false}>
            <Button type="primary" icon={<CalculatorOutlined />} loading={loading} onClick={submit}>
              取价
            </Button>
          </Form.Item>
        </Form>
      </Card>

      {result && (
        <Card title="取价结果" style={{ marginTop: 16, maxWidth: 900 }}>
          <Descriptions bordered column={2} size="small">
            <Descriptions.Item label="SKU">{result.sku_code}</Descriptions.Item>
            <Descriptions.Item label="价目表">{result.price_list_code}</Descriptions.Item>
            <Descriptions.Item label="版本">v{result.version_no}</Descriptions.Item>
            <Descriptions.Item label="定价模式">{result.pricing_mode}</Descriptions.Item>
            <Descriptions.Item label="基础价">{money(result.base_price)}</Descriptions.Item>
            <Descriptions.Item label="折扣(%)">{result.discount_percent}</Descriptions.Item>
            <Descriptions.Item label="最终单价">
              <strong>{money(result.final_price)}</strong>
            </Descriptions.Item>
            <Descriptions.Item label="币种 / 单位">
              {result.currency_code} {result.uom_symbol ? ` / ${result.uom_symbol}` : ''}
            </Descriptions.Item>
          </Descriptions>
        </Card>
      )}
    </div>
  );
};

export default QuickQuote;