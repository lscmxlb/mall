import React, { useState, useEffect } from 'react';
import { Tabs, Button, Loading } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { reviewApi, type AftersaleItem } from '../api/review';
import EmptyState from '../components/EmptyState';

const statusTabs = [
  { key: '', title: '全部' },
  { key: 'pending', title: '待审核' },
  { key: 'reviewing', title: '审核中' },
  { key: 'waiting_return', title: '待退货' },
  { key: 'completed', title: '已完成' },
  { key: 'cancelled', title: '已取消' },
  { key: 'rejected', title: '已拒绝' },
];

const typeLabels: Record<string, string> = {
  only_refund: '仅退款',
  return_refund: '退货退款',
};

export default function AftersaleListPage() {
  const navigate = useNavigate();
  const [list, setList] = useState<AftersaleItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState('');

  useEffect(() => {
    loadList(status);
  }, [status]);

  const loadList = async (s: string) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: 1, page_size: 20 };
      if (s) params.status = s;
      const res = await reviewApi.getAftersaleList(params);
      setList(res.results || []);
    } catch {
      setList([]);
    }
    setLoading(false);
  };

  const handleCancel = async (id: number) => {
    try {
      await reviewApi.cancelAftersale(id);
      loadList(status);
    } catch (err: any) {
      alert(err.message);
    }
  };

  return (
    <div className="h5-page h5-aftersale-list">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>我的售后</span>
        <div style={{ width: 20 }} />
      </div>

      <Tabs
        activeKey={status}
        onChange={setStatus}
        activeLineMode="fixed"
      >
        {statusTabs.map((t) => (
          <Tabs.Tab title={t.title} key={t.key} />
        ))}
      </Tabs>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Loading /></div>
      ) : list.length === 0 ? (
        <EmptyState description="暂无售后记录" />
      ) : (
        <div className="h5-aftersale-list-items">
          {list.map((item) => (
            <div key={item.id} className="h5-aftersale-card" onClick={() => {}}>
              <div className="h5-aftersale-card-header">
                <span>订单 {item.order_number}</span>
                <span className="h5-aftersale-type">{typeLabels[item.type]}</span>
              </div>
              <div className="h5-aftersale-card-body">
                <div>退款金额: ¥{Number(item.amount).toFixed(2)}</div>
                <div>原因: {item.reason}</div>
              </div>
              <div className="h5-aftersale-card-footer">
                <span className={`h5-aftersale-status h5-aftersale-status-${item.status}`}>
                  {item.status}
                </span>
                <span className="h5-aftersale-time">{new Date(item.created_at).toLocaleString('zh-CN')}</span>
                {item.status === 'pending' && (
                  <Button size="mini" fill="outline" onClick={(e) => { e.stopPropagation(); handleCancel(item.id); }}>
                    取消申请
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
