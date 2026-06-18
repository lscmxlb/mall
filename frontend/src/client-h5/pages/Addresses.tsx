import React, { useState, useEffect } from 'react';
import { List, Button, Toast, Form, Input, Switch, Popup } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { message } from 'antd';
import { userApi, type UserAddress } from '../api/user';

const iconBtnStyle: React.CSSProperties = { fontSize: 20, cursor: 'pointer' };

export default function AddressesPage() {
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<UserAddress | null>(null);

  useEffect(() => {
    loadAddresses();
  }, []);

  const loadAddresses = async () => {
    setLoading(true);
    try {
      const res = await userApi.getAddresses();
      setAddresses(res.results || []);
    } catch {
      setAddresses([]);
    }
    setLoading(false);
  };

  const handleDelete = async (id: number) => {
    try {
      await userApi.deleteAddress(id);
      Toast.show({ icon: 'success', content: '已删除' });
      loadAddresses();
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const handleSave = async (values: any) => {
    try {
      if (editing) {
        await userApi.updateAddress(editing.id, values);
        Toast.show({ icon: 'success', content: '修改成功' });
      } else {
        await userApi.createAddress(values);
        Toast.show({ icon: 'success', content: '添加成功' });
      }
      setShowForm(false);
      setEditing(null);
      loadAddresses();
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const openAdd = () => {
    setEditing(null);
    setShowForm(true);
  };

  const openEdit = (addr: UserAddress) => {
    setEditing(addr);
    setShowForm(true);
  };

  return (
    <div className="h5-page h5-addresses">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={iconBtnStyle}>←</span>
        <span>收货地址</span>
        <span onClick={openAdd} style={iconBtnStyle}>＋</span>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}>加载中...</div>
      ) : addresses.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无地址
          <Button fill="none" onClick={openAdd}>添加地址</Button>
        </div>
      ) : (
        <List>
          {addresses.map((addr) => (
            <List.Item
              key={addr.id}
              description={`${addr.name} ${addr.phone}`}
              extra={
                <div style={{ display: 'flex', gap: 8 }}>
                  <span onClick={() => openEdit(addr)} style={{ cursor: 'pointer' }}>✏️</span>
                  <span onClick={() => handleDelete(addr.id)} style={{ cursor: 'pointer' }}>🗑️</span>
                </div>
              }
            >
              {addr.is_default && <span style={{ color: '#f50', marginRight: 4 }}>默认</span>}
              {addr.province} {addr.city} {addr.district} {addr.detail}
            </List.Item>
          ))}
        </List>
      )}

      {/* Address form popup */}
      <Popup
        visible={showForm}
        onMaskClick={() => setShowForm(false)}
        position="bottom"
        bodyStyle={{ borderTopLeftRadius: '12px', borderTopRightRadius: '12px', minHeight: '40vh' }}
      >
        <div style={{ padding: 16 }}>
          <h4 style={{ marginBottom: 16 }}>{editing ? '编辑地址' : '新增地址'}</h4>
          <Form
            initialValues={editing || {}}
            onFinish={handleSave}
            footer={
              <Button block type="submit" color="primary">
                {editing ? '保存修改' : '添加地址'}
              </Button>
            }
          >
            <Form.Item name="name" label="收货人" rules={[{ required: true }]}>
              <Input placeholder="收货人姓名" />
            </Form.Item>
            <Form.Item name="phone" label="手机号" rules={[{ required: true }]}>
              <Input placeholder="联系电话" maxLength={11} />
            </Form.Item>
            <Form.Item name="province" label="省份" rules={[{ required: true }]}>
              <Input placeholder="省份" />
            </Form.Item>
            <Form.Item name="city" label="城市" rules={[{ required: true }]}>
              <Input placeholder="城市" />
            </Form.Item>
            <Form.Item name="district" label="区县" rules={[{ required: true }]}>
              <Input placeholder="区县" />
            </Form.Item>
            <Form.Item name="detail" label="详细地址" rules={[{ required: true }]}>
              <Input placeholder="街道、门牌号等" />
            </Form.Item>
            <Form.Item name="postal_code" label="邮编">
              <Input placeholder="邮编（可选）" />
            </Form.Item>
            <Form.Item name="is_default" label="默认地址" trigger="onChecked">
              <Switch />
            </Form.Item>
          </Form>
        </div>
      </Popup>
    </div>
  );
}
