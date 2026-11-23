import { useEffect, useState } from 'react';
import { Button, Loading, Tag, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { waterApi, type WaterSummary } from '../api/water';

const formatDate = (value?: string | null) => (value ? value.slice(0, 10) : '-');

export default function WaterAccountPage() {
  const navigate = useNavigate();
  const { user, loading: authLoading } = useAuth();
  const [summary, setSummary] = useState<WaterSummary | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!user) {
      setSummary(null);
      return;
    }
    setLoading(true);
    waterApi.getMySummary()
      .then(setSummary)
      .catch((error: any) => Toast.show({ content: error?.message || '水账户加载失败' }))
      .finally(() => setLoading(false));
  }, [user?.id]);

  if (!authLoading && !user) {
    return (
      <div className="h5-page">
        <div className="h5-detail-header">
          <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
          <span>我的水账户</span>
          <div style={{ width: 20 }} />
        </div>
        <div className="h5-login-bg">
          <div className="h5-login-card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>请先登录</div>
            <p style={{ color: '#999', marginBottom: 20 }}>登录后可查看水票、押桶与欠桶</p>
            <Button color="primary" block onClick={() => navigate('/h5/login')}>登录/注册</Button>
          </div>
        </div>
      </div>
    );
  }

  const accounts = summary?.accounts || [];
  const credits = summary?.credits || [];
  const debts = summary?.pending_debts || [];
  const deposits = summary?.paid_deposits || [];
  const logs = summary?.recent_logs || [];
  const availableTickets = accounts.reduce((sum, item) => sum + Number(item.available_buckets || 0), 0);
  const owedBuckets = debts.reduce((sum, item) => sum + Number(item.debt_buckets || 0), 0);
  const creditBuckets = credits.reduce((sum, item) => sum + Number(item.available || 0), 0);

  return (
    <div className="h5-page">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>‹</span>
        <span>我的水账户</span>
        <div style={{ width: 20 }} />
      </div>

      <div className="h5-gradient-header" style={{ paddingBottom: 40 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', position: 'relative', zIndex: 1 }}>
          <div style={{ textAlign: 'center', flex: 1 }}>
            <div style={{ fontSize: 26, fontWeight: 700 }}>{availableTickets}</div>
            <div style={{ fontSize: 12, opacity: 0.85, marginTop: 4 }}>可用水票</div>
          </div>
          <div style={{ textAlign: 'center', flex: 1, borderLeft: '1px solid rgba(255,255,255,.25)', borderRight: '1px solid rgba(255,255,255,.25)' }}>
            <div style={{ fontSize: 26, fontWeight: 700 }}>{summary?.deposit_balance?.remaining || 0}</div>
            <div style={{ fontSize: 12, opacity: 0.85, marginTop: 4 }}>押桶数</div>
          </div>
          <div style={{ textAlign: 'center', flex: 1 }}>
            <div style={{ fontSize: 26, fontWeight: 700 }}>{owedBuckets}</div>
            <div style={{ fontSize: 12, opacity: 0.85, marginTop: 4 }}>待补桶</div>
          </div>
        </div>
      </div>

      {loading && (
        <div style={{ display: 'flex', justifyContent: 'center', padding: 24 }}>
          <Loading />
        </div>
      )}

      {!loading && (
        <>
          <div className="h5-card">
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
              <span>水票账户</span>
              <span className="h5-section-header-more">{accounts.length} 个</span>
            </div>
            {accounts.length === 0 && <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无有效水票，购买桶装水套餐后自动到账</div>}
            {accounts.map((account) => (
              <div key={account.id} style={{ padding: '10px 0', borderTop: '1px solid #f5f5f5' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 600 }}>{account.product_name || '通用水票'}</span>
                  <Tag color={account.status === 1 ? 'success' : 'default'}>
                    {account.status_display || (account.status === 1 ? '有效' : '已过期')}
                  </Tag>
                </div>
                <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>水票号 {account.ticket_no}</div>
                <div style={{ display: 'flex', gap: 16, marginTop: 8, fontSize: 13 }}>
                  <span>可用 <b style={{ color: '#1677ff' }}>{account.available_buckets}</b> 桶</span>
                  <span>已用 {account.used_buckets} 桶</span>
                  <span>剩余 {account.remaining_buckets} 桶</span>
                </div>
                <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>
                  有效期至 {formatDate(account.valid_end)}
                </div>
              </div>
            ))}
          </div>

          {credits.length > 0 && (
            <div className="h5-card">
              <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
                <span>信用额度</span>
                <span className="h5-section-header-more">可用 {creditBuckets} 桶</span>
              </div>
              {credits.map((credit) => (
                <div key={credit.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderTop: '1px solid #f5f5f5', fontSize: 13 }}>
                  <span>{credit.product_name || '通用额度'}</span>
                  <span style={{ color: '#1677ff' }}>{credit.available} / {credit.credit_total} 桶</span>
                </div>
              ))}
            </div>
          )}

          {debts.length > 0 && (
            <div className="h5-card">
              <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
                <span>待补桶</span>
                <span className="h5-section-header-more">{debts.length} 笔</span>
              </div>
              {debts.map((debt) => (
                <div key={debt.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderTop: '1px solid #f5f5f5', fontSize: 13 }}>
                  <div>
                    <div>{debt.store_name || debt.product_name || '欠桶记录'}</div>
                    <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>{formatDate(debt.created_at)}</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ color: '#cf1322' }}>{debt.debt_buckets} 桶</div>
                    <div style={{ color: '#999', fontSize: 12 }}>¥{debt.debt_amount}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {deposits.length > 0 && (
            <div className="h5-card">
              <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
                <span>押金记录</span>
                <span className="h5-section-header-more">{deposits.length} 笔</span>
              </div>
              {deposits.map((deposit) => (
                <div key={deposit.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderTop: '1px solid #f5f5f5', fontSize: 13 }}>
                  <span>{formatDate(deposit.created_at)} · {deposit.deposit_count} 桶</span>
                  <span style={{ color: '#1677ff' }}>¥{deposit.paid_amount}</span>
                </div>
              ))}
            </div>
          )}

          <div className="h5-card" style={{ marginBottom: 24 }}>
            <div className="h5-section-header" style={{ padding: '0 0 10px' }}>
              <span>最近水票流水</span>
            </div>
            {logs.length === 0 && <div style={{ color: '#999', fontSize: 13, padding: '8px 0' }}>暂无流水</div>}
            {logs.map((log) => (
              <div key={log.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderTop: '1px solid #f5f5f5', fontSize: 13 }}>
                <div>
                  <div>{log.type_display}</div>
                  <div style={{ color: '#999', fontSize: 12, marginTop: 2 }}>{log.created_at?.replace('T', ' ').slice(0, 16)}</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ color: log.change_buckets >= 0 ? '#389e0d' : '#cf1322', fontWeight: 600 }}>
                    {log.change_buckets > 0 ? '+' : ''}{log.change_buckets}
                  </div>
                  <div style={{ color: '#999', fontSize: 12 }}>{log.before_buckets} → {log.after_buckets}</div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}