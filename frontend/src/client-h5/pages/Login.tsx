import React, { useState } from 'react';
import { Form, Button, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { message } from 'antd';

export default function LoginPage() {
  const navigate = useNavigate();
  const { login, smsLogin, sendSms, loading } = useAuth();
  const [mode, setMode] = useState<'password' | 'sms'>('password');
  const [countdown, setCountdown] = useState(0);

  const handlePasswordLogin = async (values: any) => {
    try {
      await login(values.username, values.password);
      Toast.show({ icon: 'success', content: '登录成功' });
      navigate('/h5');
    } catch (err: any) {
      message.error(err.message || '登录失败');
    }
  };

  const handleSmsLogin = async (values: any) => {
    try {
      await smsLogin(values.phone, values.code);
      Toast.show({ icon: 'success', content: '登录成功' });
      navigate('/h5');
    } catch (err: any) {
      message.error(err.message || '登录失败');
    }
  };

  const handleSendSms = async () => {
    const phone = (document.getElementById('sms_phone') as HTMLInputElement)?.value;
    if (!phone || !/^1\d{10}$/.test(phone)) {
      message.warning('请输入正确的手机号');
      return;
    }
    try {
      const res = await sendSms(phone);
      message.success('验证码已发送');
      if (res?.debug_code) {
        message.info(`[开发模式] 验证码: ${res.debug_code}`, 10);
      }
      setCountdown(60);
      const timer = setInterval(() => {
        setCountdown((c) => {
          if (c <= 1) { clearInterval(timer); return 0; }
          return c - 1;
        });
      }, 1000);
    } catch (err: any) {
      message.error(err.message || '发送失败');
    }
  };

  return (
    <div className="h5-login-bg">
      <div style={{ textAlign: 'center', marginBottom: 32 }}>
        <div style={{
          width: 72, height: 72, borderRadius: '50%',
          background: 'rgba(255,255,255,0.15)', display: 'inline-flex',
          alignItems: 'center', justifyContent: 'center',
          fontSize: 32, color: '#fff',
        }}>👤</div>
        <h2 style={{ color: '#fff', margin: '16px 0 4px', fontSize: 22 }}>欢迎登录</h2>
      </div>

      <div className="h5-login-card">
        {/* Login tabs */}
        <div className="h5-login-tabs">
          <div className={`h5-login-tab ${mode === 'password' ? 'active' : ''}`} onClick={() => setMode('password')}>
            账号登录
          </div>
          <div className={`h5-login-tab ${mode === 'sms' ? 'active' : ''}`} onClick={() => setMode('sms')}>
            验证码登录
          </div>
        </div>

        {mode === 'password' ? (
          <Form layout="horizontal" onFinish={handlePasswordLogin}>
            <div className="h5-input-group">
              <span style={{ fontSize: 18 }}>👤</span>
              <Form.Item name="username" noStyle rules={[{ required: true, message: '请输入用户名' }]}>
                <input placeholder="用户名或手机号" style={{ border: 'none', outline: 'none', flex: 1, fontSize: 14 }} />
              </Form.Item>
            </div>
            <div className="h5-input-group">
              <span style={{ fontSize: 18 }}>🔒</span>
              <Form.Item name="password" noStyle rules={[{ required: true, message: '请输入密码' }]}>
                <input type="password" placeholder="请输入密码" style={{ border: 'none', outline: 'none', flex: 1, fontSize: 14 }} />
              </Form.Item>
            </div>
            <div style={{ textAlign: 'right', marginBottom: 16 }}>
              <span style={{ fontSize: 12, color: '#1677ff', cursor: 'pointer' }}>忘记密码？</span>
            </div>
            <Button block color="primary" type="submit" size="large" loading={loading}
              style={{ borderRadius: 24, height: 44, fontWeight: 600, background: 'linear-gradient(135deg, #4096ff 0%, #1677ff 100%)' }}>
              登 录
            </Button>
            <div style={{ textAlign: 'center', marginTop: 16 }}>
              <span style={{ fontSize: 13, color: '#999' }}>还没有账号？</span>
              <span style={{ fontSize: 13, color: '#1677ff', cursor: 'pointer', marginLeft: 4 }} onClick={() => navigate('/h5/register')}>
                立即注册
              </span>
            </div>
          </Form>
        ) : (
          <Form layout="horizontal" onFinish={handleSmsLogin}>
            <div className="h5-input-group">
              <span style={{ fontSize: 18 }}>📱</span>
              <Form.Item name="phone" noStyle rules={[{ required: true, message: '请输入手机号' }]}>
                <input id="sms_phone" placeholder="请输入手机号" maxLength={11} style={{ border: 'none', outline: 'none', flex: 1, fontSize: 14 }} />
              </Form.Item>
            </div>
            <div className="h5-input-group">
              <span style={{ fontSize: 18 }}>🔢</span>
              <Form.Item name="code" noStyle rules={[{ required: true, message: '请输入验证码' }]}>
                <input placeholder="请输入验证码" maxLength={6} style={{ border: 'none', outline: 'none', flex: 1, fontSize: 14 }} />
              </Form.Item>
              <button className="h5-sms-btn" disabled={countdown > 0} onClick={handleSendSms}>
                {countdown > 0 ? `${countdown}s` : '获取验证码'}
              </button>
            </div>
            <Button block color="primary" type="submit" size="large" loading={loading}
              style={{ borderRadius: 24, height: 44, fontWeight: 600, marginTop: 8, background: 'linear-gradient(135deg, #4096ff 0%, #1677ff 100%)' }}>
              登 录
            </Button>
            <div style={{ textAlign: 'center', marginTop: 16 }}>
              <span style={{ fontSize: 13, color: '#999' }}>还没有账号？</span>
              <span style={{ fontSize: 13, color: '#1677ff', cursor: 'pointer', marginLeft: 4 }} onClick={() => navigate('/h5/register')}>
                立即注册
              </span>
            </div>
          </Form>
        )}
      </div>
    </div>
  );
}
