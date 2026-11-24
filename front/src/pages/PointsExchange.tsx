import { useEffect, useState } from 'react';
import { Button, Loading, Tag, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { waterApi, type AdExchangePayload } from '../api/water';

const formatTime = (value?: string) => (value ? value.replace('T', ' ').slice(0, 16) : '-');

export default function PointsExchangePage() {
  const navigate = useNavigate();
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<AdExchangePayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [exchanging, setExchanging] = useState<number | null>(null);

  const load = () => {
    setLoading(true);
    waterApi.getAdExchange()
      .then(setData)
      .catch((error: any) => Toast.show({ content: error?.message || '积分换水加载失败' }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!user) {
      setData(null);
      return;
    }
    load();
  }, [user?.id]);

  const handleExchange = async (ruleId: number) => {
    setExchanging(ruleId);
    try {
      await waterApi.exchangeAdPoints(ruleId);
      Toast.show({ icon: 'success', content: '兑换成功，水票已到账' });
      load();
    } catch (error: any) {
      Toast.show({ content: error?.message || '兑换失败' });
    } finally {
      setExchanging(null);
    }
  };

  if (!authLoading && !user) {
    return (
      <div className="h5-page">
        <div className="h5-detail-header">
          <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
          <span>积分换水</span>
          <div style={{ width: 20 }} />
        </div>
        <div className="h5-login-bg">
          <div className="h5-login-card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>请先登录</div>
            <p style={{ color: '#999', marginBottom: 20 }}>登录后可用积分兑换桶装水</p>
            <Button color="primary" block onClick={() => navigate('/h5/login')}>登录/注册</Button>
          </div>
        </div>
      </div>
    );
  }

  const rules = data?.rules || [];
  const records = data?.records || [];

  return (
    <div className="h5-page">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
        <span>积分换水</span>
        <div style={{ width: 20 }} />
      </div>

      <div className="h5-gradient-header" style={{ paddingBottom: 36 }}>
        <div style={{ position: 'relative', zIndex: 1 }}>
          <div style={{ fontSize: 30, fontWeight: 700 }}>{data?.points_balance ?? 0}</div>
          <div style={{ fontSize: 12, opacity: 0.85, marginTop: 4 }}>可用积分</div>
        </div>
      </div>

      {(loading || authLoading) && (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}>
          <Loading />
        </div>
      )}

      {!loading && !authLoading && (
        <>
          <div className="h5-card">
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
              <span>兑换套餐</span>
              <span className="h5-section-header-more">{rules.length} 项</span>
            </div>
            {rules.length === 0 && (
              <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无可兑换套餐</div>
            )}
            {rules.map((rule) => {
              const disabled = (data?.points_balance ?? 0) < rule.points_cost;
              return (
                <div key={rule.id} style={{ padding: '12px 0', borderTop: '1px solid #f5f5f5' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <div style={{ fontWeight: 600 }}>{rule.name}</div>
                      <div style={{ fontSize: 12, color: '#999', marginTop: 2 }}>
                        {rule.product_name || '水票'} · {rule.buckets} 桶
                        {rule.daily_limit > 0 ? ` · 每日限 ${rule.daily_limit} 次` : ''}
                      </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ color: '#fa8c16', fontWeight: 600 }}>{rule.points_cost} 积分</div>
                      <Button
                        size="mini"
                        color="primary"
                        disabled={disabled}
                        loading={exchanging === rule.id}
                        onClick={() => handleExchange(rule.id)}
                        style={{ marginTop: 6 }}
                      >
                        {disabled ? '积分不足' : '立即兑换'}
                      </Button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="h5-card" style={{ marginBottom: 24 }}>
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
              <span>兑换记录</span>
              <span className="h5-section-header-more">{records.length} 条</span>
            </div>
            {records.length === 0 && (
              <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无兑换记录</div>
            )}
            {records.map((record) => (
              <div
                key={record.id}
                style={{
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                  padding: '8px 0', borderTop: '1px solid #f5f5f5', fontSize: 13,
                }}
              >
                <div>
                  <div>{record.rule_name} · {record.buckets} 桶</div>
                  <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>{formatTime(record.created_at)}</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <Tag color={record.status === 1 ? 'success' : record.status === 2 ? 'danger' : 'warning'}>
                    {record.status_display || (record.status === 1 ? '兑换成功' : record.status === 2 ? '兑换失败' : '待处理')}
                  </Tag>
                  <div style={{ color: '#fa8c16', fontSize: 12, marginTop: 2 }}>-{record.points_cost} 积分</div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}