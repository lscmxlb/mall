import React, { useState, useEffect } from 'react';
import { Card, Button, Tag, Divider, Space, Table, Typography, Tabs, Modal, Form, Input, message, Popconfirm } from 'antd';
import { EditOutlined, ArrowLeftOutlined, PlusOutlined, ReloadOutlined, StopOutlined, LinkOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { orderApi } from '../../services/api';
import OrderOperations from './OrderOperations';

const { Text } = Typography;
const { TabPane } = Tabs;

const OrderDetail: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [order, setOrder] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [orderItems, setOrderItems] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState('info');
  // 电子合同（PLG-5：大鸿签）
  const [contract, setContract] = useState<any>(null);
  const [contractEnabled, setContractEnabled] = useState(false);
  const [contractLoading, setContractLoading] = useState(false);
  const [contractModalOpen, setContractModalOpen] = useState(false);
  const [contractSubmitting, setContractSubmitting] = useState(false);
  const [contractForm] = Form.useForm();

  // 获取订单详情
  const fetchOrder = async (id: number) => {
    setLoading(true);
    try {
      const response = await orderApi.detail(id);
      const data = response.data;
      setOrder(data);
      // 订单项随详情一起返回（含 SKU 快照）
      setOrderItems(data?.items || []);
    } catch (error) {
      console.error('获取订单详情失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchContract = async (id: number) => {
    setContractLoading(true);
    try {
      const response = await orderApi.getContract(id);
      const data = response.data;
      setContract(data?.contract || null);
      setContractEnabled(!!data?.plugin_enabled);
    } catch (error) {
      console.error('获取电子合同失败:', error);
    } finally {
      setContractLoading(false);
    }
  };

  useEffect(() => {
    if (params.id) {
      fetchOrder(Number(params.id));
      fetchContract(Number(params.id));
    }
  }, [params.id]);

  const handleCreateContract = async () => {
    let values: any;
    try {
      values = await contractForm.validateFields();
    } catch {
      return;
    }
    setContractSubmitting(true);
    try {
      await orderApi.createContract(Number(params.id), values);
      message.success('已发起签署');
      setContractModalOpen(false);
      contractForm.resetFields();
      fetchContract(Number(params.id));
    } catch (error: any) {
      message.error(error?.message || '发起签署失败');
    } finally {
      setContractSubmitting(false);
    }
  };

  const handleSyncContract = async () => {
    try {
      const response = await orderApi.syncContract(Number(params.id));
      setContract(response.data);
      message.success('合同状态已同步');
    } catch (error: any) {
      message.error(error?.message || '同步失败');
    }
  };

  const handleRevokeContract = async () => {
    try {
      const response = await orderApi.revokeContract(Number(params.id));
      setContract(response.data);
      message.success('合同已撤销');
    } catch (error: any) {
      message.error(error?.message || '撤销失败');
    }
  };

  const getContractStatusTag = (status: string) => {
    switch (status) {
      case 'created':
        return <Tag>已创建</Tag>;
      case 'signing':
        return <Tag color="processing">签署中</Tag>;
      case 'signed':
        return <Tag color="success">已签署</Tag>;
      case 'revoked':
        return <Tag color="default">已撤销</Tag>;
      case 'failed':
        return <Tag color="error">签署失败</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  if (loading) {
    return <div>加载中...</div>;
  }

  if (!order) {
    return <div>订单不存在</div>;
  }

  // 状态标签
  const getStatusTag = () => {
    switch (order.status) {
      case 'pending':
        return <Tag color="blue">待处理</Tag>;
      case 'confirmed':
        return <Tag color="cyan">已确认</Tag>;
      case 'shipped':
        return <Tag color="orange">已发货</Tag>;
      case 'delivered':
        return <Tag color="green">已送达</Tag>;
      case 'cancelled':
        return <Tag color="red">已取消</Tag>;
      case 'refunded':
        return <Tag color="purple">已退款</Tag>;
      default:
        return <Tag>{order.status}</Tag>;
    }
  };

  // 订单类型标签
  const getOrderTypeTag = () => {
    switch (order.order_type) {
      case 'product':
        return <Tag color="geekblue">产品订单</Tag>;
      case 'service':
        return <Tag color="volcano">服务订单</Tag>;
      case 'subscription':
        return <Tag color="magenta">订阅订单</Tag>;
      default:
        return <Tag>{order.order_type}</Tag>;
    }
  };

  // 订单项表格列配置
  const orderItemColumns = [
    {
      title: '产品',
      dataIndex: 'product_name',
      key: 'product_name',
    },
    {
      title: 'SKU编码',
      dataIndex: 'sku_code',
      key: 'sku_code',
    },
    {
      title: '规格',
      dataIndex: 'specs_snapshot',
      key: 'specs_snapshot',
      render: (specs: { type: string; value: string }[]) =>
        Array.isArray(specs) && specs.length > 0 ? specs.map((s) => s.value).join(' / ') : '-',
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
    },
    {
      title: '单价',
      dataIndex: 'unit_price',
      key: 'unit_price',
      render: (price: string) => `¥${price}`,
    },
    {
      title: '总价',
      dataIndex: 'total_price',
      key: 'total_price',
      render: (price: string) => `¥${price}`,
    },
  ];

  // 子订单状态标签（P4-3 拆单）
  const getSubStatusTag = (status: string) => {
    switch (status) {
      case 'pending':
        return <Tag color="blue">待处理</Tag>;
      case 'confirmed':
        return <Tag color="cyan">已确认</Tag>;
      case 'shipped':
        return <Tag color="orange">已发货</Tag>;
      case 'delivered':
        return <Tag color="green">已送达</Tag>;
      case 'cancelled':
        return <Tag color="red">已取消</Tag>;
      case 'refunded':
        return <Tag color="purple">已退款</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  // 子订单表格列配置（P4-3 拆单：主单按商家拆分后的履约单元）
  const subOrderColumns = [
    {
      title: '子订单号',
      dataIndex: 'order_number',
      key: 'order_number',
      render: (text: string, record: any) => (
        <a onClick={() => navigate(`/orders/${record.id}`)}>{text}</a>
      ),
    },
    {
      title: '商家',
      dataIndex: 'merchant_name',
      key: 'merchant_name',
      render: (name: string) => <Tag color={name === '自营' ? 'green' : 'purple'}>{name || '自营'}</Tag>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => getSubStatusTag(status),
    },
    {
      title: '商品数',
      dataIndex: 'items_count',
      key: 'items_count',
    },
    {
      title: '总金额',
      dataIndex: 'total_amount',
      key: 'total_amount',
      render: (amount: string) => `¥${amount}`,
    },
    {
      title: '折扣',
      dataIndex: 'discount_amount',
      key: 'discount_amount',
      render: (amount: string) => `¥${amount}`,
    },
    {
      title: '实付金额',
      dataIndex: 'final_amount',
      key: 'final_amount',
      render: (amount: string) => `¥${amount}`,
    },
  ];

  // 刷新订单数据
  const refreshOrderData = () => {
    fetchOrder(Number(params.id));
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Button 
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/orders')}
          style={{ marginBottom: 12 }}
        >
          返回列表
        </Button>
        <Space>
          <Button 
            icon={<EditOutlined />}
            onClick={() => navigate(`/orders/${order.id}/edit`)}
          >
            编辑
          </Button>
        </Space>
      </div>

      <Card title={`订单 #${order.order_number}`} extra={getStatusTag()}>
        <Tabs activeKey={activeTab} onChange={(key) => setActiveTab(key)}>
          <TabPane tab="订单信息" key="info">
            <div style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 16 }}>
                <div>
                  <strong>用户:</strong> {order.user?.username || '未登录用户'} {order.user?.email ? `(${order.user.email})` : ''}
                </div>
                <div>
                  <strong>渠道:</strong> <Tag color="purple">{order.channel_name || order.channel_code || '-'}</Tag>
                </div>
                <div>
                  <strong>类型:</strong> {getOrderTypeTag()}
                </div>
                <div>
                  <strong>状态:</strong> {getStatusTag()}
                </div>
                {order.parent_order_id && (
                  <div>
                    <Tag color="gold">子单</Tag>
                    <a onClick={() => navigate(`/orders/${order.parent_order_id}`)}>查看主订单</a>
                  </div>
                )}
                {order.sub_orders && order.sub_orders.length > 0 && (
                  <div>
                    <Tag color="blue">{order.sub_orders.length} 子单</Tag>
                    <span style={{ color: '#999' }}>按商家拆分，见「子订单」页签</span>
                  </div>
                )}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
                <div>
                  <strong>总金额:</strong> <Text strong>¥{order.total_amount}</Text>
                </div>
                <div>
                  <strong>折扣金额:</strong> <Text strong>¥{order.discount_amount}</Text>
                </div>
                <div>
                  <strong>实付金额:</strong> <Text strong style={{ color: '#52c41a' }}>¥{order.final_amount}</Text>
                </div>
                <div>
                  <strong>支付方式:</strong> {order.payment_method}
                </div>
              </div>

              <Divider />

              <div>
                <strong>收货信息:</strong>
                {order.receiver ? (
                  <p style={{ marginTop: 8, whiteSpace: 'pre-line' }}>
                    {order.receiver.name} {order.receiver.phone}
                    {'\n'}
                    {order.receiver.full_address || order.shipping_address}
                  </p>
                ) : (
                  <p style={{ marginTop: 8, whiteSpace: 'pre-line' }}>{order.shipping_address || '-'}</p>
                )}
              </div>

              {order.notes && (
                <>
                  <Divider />
                  <div>
                    <strong>备注:</strong>
                    <p style={{ marginTop: 8 }}>{order.notes}</p>
                  </div>
                </>
              )}

              <Divider />

              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 16 }}>
                <div>
                  <strong>创建时间:</strong> {new Date(order.created_at).toLocaleString()}
                </div>
                <div>
                  <strong>更新时间:</strong> {new Date(order.updated_at).toLocaleString()}
                </div>
              </div>
            </div>
          </TabPane>
          
          <TabPane tab="订单操作" key="operations">
            <OrderOperations order={order} onOrderUpdated={refreshOrderData} />
          </TabPane>
          
          {order.sub_orders && order.sub_orders.length > 0 && (
            <TabPane tab={`子订单 (${order.sub_orders.length})`} key="sub_orders">
              <div style={{ marginBottom: 12, color: '#999' }}>
                按商家自动拆分：主订单为支付/聚合容器，子订单为各商家履约单元（含自营）。
              </div>
              <Table
                columns={subOrderColumns}
                dataSource={order.sub_orders}
                pagination={false}
                rowKey="id"
              />
            </TabPane>
          )}

          <TabPane tab="订单项" key="items">
            <Table
              columns={orderItemColumns}
              dataSource={orderItems}
              pagination={false}
              rowKey="id"
            />
          </TabPane>
          
          <TabPane tab="电子合同" key="contract">
            <Space style={{ marginBottom: 16 }}>
              {(!contract || contract.status === 'revoked' || contract.status === 'failed') && (
                <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  disabled={!contractEnabled}
                  onClick={() => setContractModalOpen(true)}
                >
                  发起签署
                </Button>
              )}
              <Button icon={<ReloadOutlined />} loading={contractLoading} onClick={() => fetchContract(Number(params.id))}>
                刷新状态
              </Button>
              {contract && (contract.status === 'created' || contract.status === 'signing') && (
                <Popconfirm title="确认撤销该合同？" okText="撤销" cancelText="取消" onConfirm={handleRevokeContract}>
                  <Button danger icon={<StopOutlined />}>撤销</Button>
                </Popconfirm>
              )}
            </Space>
            {!contractEnabled && (
              <div style={{ color: '#999', marginBottom: 12 }}>
                该店铺未开通电子签：可在「大厅 → 插件管理」开通「大鸿签电子签」后再发起签署。
              </div>
            )}
            {contract ? (
              <div>
                <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 16 }}>
                  <div><strong>合同编号:</strong> {contract.contract_no || '-'}</div>
                  <div><strong>状态:</strong> {getContractStatusTag(contract.status)}</div>
                  <div><strong>签署人:</strong> {contract.signer_name || '-'} {contract.signer_phone || ''}</div>
                </div>
                <div style={{ marginBottom: 16 }}><strong>标题:</strong> {contract.title || '-'}</div>
                {contract.sign_url && (
                  <div style={{ marginBottom: 16 }}>
                    <strong>签署链接:</strong>{' '}
                    <a href={contract.sign_url} target="_blank" rel="noreferrer">
                      <LinkOutlined /> 打开签署页
                    </a>
                  </div>
                )}
                <Divider />
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <div><strong>创建时间:</strong> {new Date(contract.created_at).toLocaleString()}</div>
                  <div><strong>签署完成:</strong> {contract.signed_at ? new Date(contract.signed_at).toLocaleString() : '-'}</div>
                </div>
              </div>
            ) : (
              <div style={{ textAlign: 'center', color: '#999', padding: '20px' }}>暂无电子合同</div>
            )}
          </TabPane>

          <TabPane tab="操作日志" key="logs">
            <div style={{ maxHeight: 300, overflowY: 'auto' }}>
              {order.logs && order.logs.length > 0 ? (
                order.logs.map((log: any, index: number) => (
                  <div key={index} style={{ marginBottom: 16, padding: '12px', border: '1px solid #f0f0f0', borderRadius: 4 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                      <strong>{log.action}</strong>
                      <span style={{ color: '#999', fontSize: '12px' }}>
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    {log.description && (
                      <div style={{ color: '#666' }}>{log.description}</div>
                    )}
                    {log.user && (
                      <div style={{ marginTop: 4, fontSize: '12px', color: '#999' }}>
                        操作人: {log.user.username}
                      </div>
                    )}
                  </div>
                ))
              ) : (
                <div style={{ textAlign: 'center', color: '#999', padding: '20px' }}>
                  暂无操作日志
                </div>
              )}
            </div>
          </TabPane>
        </Tabs>
      </Card>

      <Modal
        title="发起电子合同签署"
        open={contractModalOpen}
        onOk={handleCreateContract}
        onCancel={() => setContractModalOpen(false)}
        confirmLoading={contractSubmitting}
        okText="发起签署"
        cancelText="取消"
      >
        <Form form={contractForm} layout="vertical">
          <Form.Item name="title" label="合同标题">
            <Input placeholder={`默认：销售合同 ${order.order_number}`} />
          </Form.Item>
          <Form.Item name="signer_name" label="签署人姓名" extra="留空默认取订单收货人">
            <Input placeholder={order.receiver?.name || ''} />
          </Form.Item>
          <Form.Item name="signer_phone" label="签署人手机号" extra="留空默认取订单收货人手机号">
            <Input placeholder={order.receiver?.phone || ''} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default OrderDetail;