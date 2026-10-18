import React, { useState, useRef } from 'react';
import { Form, Input, Button, message, Select } from 'antd';
import { GlobalOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { setCurrentUser } from '../utils/auth';
import { authApi } from '../services/apiClient';
import { useI18n } from '../i18n';

const Login: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const navigatingRef = useRef(false);
  const { locale, languages, setLocale } = useI18n();

  const onFinish = async (values: any) => {
    setLoading(true);
    try {
      const res = await authApi.login(values.username, values.password);
      setCurrentUser(res.data);
      message.success('登录成功');
      navigatingRef.current = true;
      navigate('/', { replace: true });
    } catch (error: any) {
      console.error('Login error:', error);
      message.error(error.message || '登录失败，请检查用户名和密码');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      height: '100vh',
      backgroundColor: '#f0f2f5'
    }}>
      <div style={{ position: 'absolute', top: 20, right: 24 }}>
        <Select
          size="small"
          variant="borderless"
          value={locale || undefined}
          onChange={setLocale}
          suffixIcon={<GlobalOutlined />}
          options={languages.map((language) => ({ value: language.code, label: language.name }))}
          style={{ minWidth: 110 }}
        />
      </div>
      <div style={{ width: 400 }}>
        <h2 style={{ textAlign: 'center', marginBottom: 24 }}>管理员登录</h2>
        <Form onFinish={onFinish}>
          <Form.Item
            name="username"
            rules={[{ required: true, message: '请输入用户名' }]}
          >
            <Input placeholder="用户名" />
          </Form.Item>
          <Form.Item
            name="password"
            rules={[{ required: true, message: '请输入密码' }]}
          >
            <Input.Password placeholder="密码" />
          </Form.Item>
          <Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              loading={loading}
              block
            >
              登录
            </Button>
          </Form.Item>
        </Form>
      </div>
    </div>
  );
};

export default Login;
