import React, { useState } from 'react';
import { Card, Form, InputNumber, Button, Typography, Space, message, Alert } from 'antd';
import { CalculatorOutlined } from '@ant-design/icons';
import { integralApi } from '../../services/api';

const { Text } = Typography;

const IntegralDeduction: React.FC = () => {
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const handleCalculate = async (values: any) => {
    setLoading(true);
    try {
      const res = await integralApi.calculateDeduction({
        order_amount: values.order_amount,
        use_integral: values.use_integral,
      });
      setResult(res);
    } catch { message.error('计算失败'); }
    finally { setLoading(false); }
  };

  return (
    <div>
      <h2><CalculatorOutlined /> 积分抵扣计算</h2>
      <Card style={{ maxWidth: 600 }}>
        <Form onFinish={handleCalculate} layout="vertical">
          <Form.Item name="order_amount" label="订单金额" rules={[{ required: true, message: '请输入订单金额' }]}>
            <InputNumber style={{ width: '100%' }} min={0} precision={2} prefix="¥" />
          </Form.Item>
          <Form.Item name="use_integral" label="使用积分" rules={[{ required: true, message: '请输入使用积分' }]}>
            <InputNumber style={{ width: '100%' }} min={0} precision={0} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" loading={loading}>计算</Button>
          </Form.Item>
        </Form>
        {result && (
          <Alert
            type="info"
            message="计算结果"
            description={
              <Space direction="vertical">
                <Text>用户积分: {result.user_integral}</Text>
                <Text>使用积分: {result.use_integral}</Text>
                <Text>抵扣金额: ¥{result.deduction_amount}</Text>
                <Text>订单金额: ¥{result.order_amount}</Text>
                <Text strong>最终金额: ¥{result.final_amount}</Text>
              </Space>
            }
            showIcon
          />
        )}
      </Card>
    </div>
  );
};

export default IntegralDeduction;
