import React, { useState } from 'react';
import { Form, Input, Button, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { h5Api } from '../api/client';
import { saveUser } from '../api/auth';
import { message } from 'antd';

export default function RegisterPage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const handleSubmit = async (values: any) => {
    setLoading(true);
    try {
      const user = await h5Api.post('/api/users/create/', {
        username: values.username,
        password: values.password,
        name: values.name || values.username,
        phone: values.phone || '',
        nickname: values.nickname || values.username,
      });
      saveUser(user);
      Toast.show({ icon: 'success', content: '注册成功' });
      navigate('/h5');
    } catch (err: any) {
      message.error(err.message || '注册失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h5-page h5-register">
      <div className="h5-register-header">
        <h2>注册账号</h2>
      </div>

      <Form
        form={form}
        layout="horizontal"
        onFinish={handleSubmit}
        footer={
          <div style={{ display: 'flex', gap: 12, flexDirection: 'column' }}>
            <Button block type="submit" color="primary" loading={loading}>
              注册
            </Button>
            <Button block fill="none" onClick={() => navigate('/h5/login')}>
              已有账号？去登录
            </Button>
          </div>
        }
      >
        <Form.Item
          name="username"
          label="用户名"
          rules={[{ required: true, message: '请输入用户名' }]}
        >
          <Input placeholder="用户名或手机号" />
        </Form.Item>
        <Form.Item
          name="password"
          label="密码"
          rules={[
            { required: true, message: '请输入密码' },
            { min: 6, message: '密码至少6位' },
          ]}
        >
          <Input type="password" placeholder="至少6位密码" />
        </Form.Item>
        <Form.Item
          name="confirmPassword"
          label="确认密码"
          dependencies={['password']}
          rules={[
            { required: true, message: '请确认密码' },
            ({ getFieldValue }) => ({
              validator(_: any, value: string) {
                if (!value || getFieldValue('password') === value) return Promise.resolve();
                return Promise.reject(new Error('两次密码不一致'));
              },
            }),
          ]}
        >
          <Input type="password" placeholder="再次输入密码" />
        </Form.Item>
        <Form.Item name="nickname" label="昵称">
          <Input placeholder="设置昵称（可选）" />
        </Form.Item>
        <Form.Item name="phone" label="手机号">
          <Input placeholder="手机号（可选）" maxLength={11} />
        </Form.Item>
      </Form>
    </div>
  );
}
