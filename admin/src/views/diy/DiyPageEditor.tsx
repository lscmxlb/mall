import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button, Empty, Input, Modal, Popconfirm, Space, Spin, Tag, Tooltip, message,
} from 'antd';
import {
  ArrowDownOutlined, ArrowLeftOutlined, ArrowUpOutlined, CloudUploadOutlined, CopyOutlined,
  DeleteOutlined, EyeOutlined, HolderOutlined, SaveOutlined, StopOutlined,
} from '@ant-design/icons';
import { categoryApi, couponApi, diyApi, productApi } from '../../services/api';
import { hasPermissionKey } from '../../utils/permissions';
import {
  COMPONENT_GROUPS, COMPONENT_META, newComponent, uid,
  type ComponentType, type DiyComponent, type DiyPage,
} from './types';
import { diyPreviewUrl, moveItem, validateComponents } from './utils';
import BlockPreview from './BlockPreview';
import PropertyPanel from './PropertyPanel';
import type { RefCategory, RefCoupon, RefProduct } from './reference';
import './diy.css';

const STATUS_META: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  published: { color: 'success', text: '已发布' },
  offline: { color: 'error', text: '已下线' },
};

const DiyPageEditor: React.FC = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const pageId = Number(id);

  const [page, setPage] = useState<DiyPage | null>(null);
  const [components, setComponents] = useState<DiyComponent[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const [now, setNow] = useState(Date.now());
  const [products, setProducts] = useState<Map<number, RefProduct>>(new Map());
  const [categories, setCategories] = useState<RefCategory[]>([]);
  const [coupons, setCoupons] = useState<RefCoupon[]>([]);

  const canUpdate = hasPermissionKey('core:diy_page:update');
  const canPublish = hasPermissionKey('core:diy_page:publish');

  const selectedComponent = useMemo(
    () => components.find((item) => item.id === selectedId) || null,
    [components, selectedId],
  );

  const couponMap = useMemo(
    () => new Map(coupons.map((item) => [item.id, item])),
    [coupons],
  );

  const loadPage = async () => {
    setLoading(true);
    try {
      const res = await diyApi.detail(pageId);
      const data: DiyPage = res.data;
      setPage(data);
      setComponents(data.components || []);
      setSelectedId((data.components || [])[0]?.id || null);
      setDirty(false);
    } catch (err: any) {
      message.error(err?.message || '页面加载失败');
      navigate('/diy-pages');
    } finally {
      setLoading(false);
    }
  };

  const loadReferences = async () => {
    try {
      const [productRes, categoryRes, couponRes] = await Promise.all([
        productApi.list({ page: 1, page_size: 500 }),
        categoryApi.listFlat(),
        couponApi.listCouponsAdmin(),
      ]);
      const productList: RefProduct[] = productRes.data?.results || [];
      setProducts(new Map(productList.map((item) => [item.id, item])));
      setCategories(categoryRes.data?.results || []);
      setCoupons(couponRes.data?.results || []);
    } catch {
      // 预览素材加载失败不阻塞编辑
    }
  };

  useEffect(() => {
    if (!Number.isFinite(pageId) || pageId <= 0) {
      navigate('/diy-pages');
      return;
    }
    loadPage();
    loadReferences();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pageId]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const handler = (event: BeforeUnloadEvent) => {
      if (!dirty) return;
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [dirty]);

  const handleBack = () => {
    if (!dirty) {
      navigate('/diy-pages');
      return;
    }
    Modal.confirm({
      title: '有未保存的修改',
      content: '离开后当前修改将丢失，确认离开？',
      okText: '离开',
      cancelText: '继续编辑',
      onOk: () => navigate('/diy-pages'),
    });
  };

  const addComponent = (type: ComponentType) => {
    const component = newComponent(type);
    setComponents((prev) => [...prev, component]);
    setSelectedId(component.id);
    setDirty(true);
    window.setTimeout(() => {
      document.getElementById(`diy-block-${component.id}`)?.scrollIntoView({
        block: 'nearest',
        behavior: 'smooth',
      });
    }, 0);
  };

  const updateComponent = (updated: DiyComponent) => {
    setComponents((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    setDirty(true);
  };

  const reorder = (index: number, offset: number) => {
    const next = moveItem(components, index, index + offset);
    if (next === components) return;
    setComponents(next);
    setDirty(true);
  };

  const duplicateComponent = (index: number) => {
    const source = components[index];
    const copy: DiyComponent = {
      ...source,
      id: uid(),
      props: JSON.parse(JSON.stringify(source.props)),
    };
    const next = [...components];
    next.splice(index + 1, 0, copy);
    setComponents(next);
    setSelectedId(copy.id);
    setDirty(true);
  };

  const removeComponent = (component: DiyComponent) => {
    Modal.confirm({
      title: `删除「${COMPONENT_META[component.type]?.label || component.type}」区块？`,
      okText: '删除',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: () => {
        setComponents((prev) => prev.filter((item) => item.id !== component.id));
        if (selectedId === component.id) setSelectedId(null);
        setDirty(true);
      },
    });
  };

  const persist = async (silent = false): Promise<boolean> => {
    if (!page) return false;
    if (!String(page.name || '').trim()) {
      message.warning('页面名称不能为空');
      return false;
    }
    const error = validateComponents(components);
    if (error) {
      message.warning(error);
      return false;
    }
    setSaving(true);
    try {
      const res = await diyApi.update(page.id, { name: page.name, components });
      const updated: DiyPage = res.data;
      setPage(updated);
      setComponents(updated.components || components);
      setDirty(false);
      if (!silent) message.success('草稿已保存');
      return true;
    } catch (err: any) {
      message.error(err?.message || '保存失败');
      return false;
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    if (!page) return;
    if (dirty) {
      const saved = await persist(true);
      if (!saved) return;
    }
    setPublishing(true);
    try {
      await diyApi.publish(page.id);
      message.success('发布成功，线上页面已更新');
      await loadPage();
    } catch (err: any) {
      message.error(err?.message || '发布失败');
    } finally {
      setPublishing(false);
    }
  };

  const handleOffline = async () => {
    if (!page) return;
    try {
      await diyApi.offline(page.id);
      message.success('页面已下线');
      await loadPage();
    } catch (err: any) {
      message.error(err?.message || '下线失败');
    }
  };

  const previewUrl = page ? diyPreviewUrl(page.page_code) : '';

  const handlePreview = () => {
    if (!previewUrl) return;
    if (page?.status !== 'published') {
      message.warning('页面发布后才能在 H5 预览');
      return;
    }
    window.open(previewUrl, '_blank');
  };

  const handleCopyLink = async () => {
    if (!previewUrl) return;
    try {
      await navigator.clipboard.writeText(previewUrl);
      message.success(`链接已复制：${previewUrl}`);
    } catch {
      message.info(previewUrl);
    }
  };

  if (loading) {
    return (
      <div style={{ padding: 80, textAlign: 'center' }}>
        <Spin size="large" />
      </div>
    );
  }

  if (!page) return null;

  const statusMeta = STATUS_META[page.status] || { color: 'default', text: page.status };

  return (
    <div>
      <div className="diy-editor-toolbar">
        <Space size={8} wrap>
          <Button icon={<ArrowLeftOutlined />} onClick={handleBack}>
            返回
          </Button>
          <Input
            value={page.name}
            onChange={(event) => {
              setPage({ ...page, name: event.target.value });
              setDirty(true);
            }}
            style={{ width: 220, fontWeight: 600 }}
            maxLength={100}
          />
          <Tag>{page.page_code}</Tag>
          <Tag color={statusMeta.color}>{statusMeta.text}</Tag>
          <span style={{ color: '#999', fontSize: 12 }}>
            /diy/{page.page_code}
            {page.publish_at ? ` · 上次发布 ${new Date(page.publish_at).toLocaleString()}` : ''}
          </span>
        </Space>
        <Space size={8} wrap>
          <Button icon={<EyeOutlined />} onClick={handlePreview}>
            预览
          </Button>
          <Tooltip title="复制 H5 页面链接">
            <Button icon={<CopyOutlined />} onClick={handleCopyLink}>
              复制链接
            </Button>
          </Tooltip>
          {canUpdate && (
            <Button icon={<SaveOutlined />} loading={saving} onClick={() => persist()}>
              保存草稿
            </Button>
          )}
          {canPublish && (
            <Button
              type="primary"
              icon={<CloudUploadOutlined />}
              loading={publishing}
              onClick={handlePublish}
            >
              {page.status === 'published' ? '重新发布' : '发布'}
            </Button>
          )}
          {canPublish && page.status === 'published' && (
            <Popconfirm title="确认下线该页面？" onConfirm={handleOffline}>
              <Button danger icon={<StopOutlined />}>
                下线
              </Button>
            </Popconfirm>
          )}
        </Space>
      </div>

      <div className="diy-editor">
        <div className="diy-palette">
          {COMPONENT_GROUPS.map((group) => (
            <div key={group} style={{ marginBottom: 14 }}>
              <div className="diy-palette-group">{group}</div>
              {(Object.keys(COMPONENT_META) as ComponentType[])
                .filter((type) => COMPONENT_META[type].group === group)
                .map((type) => (
                  <button
                    key={type}
                    type="button"
                    className="diy-palette-item"
                    onClick={() => addComponent(type)}
                  >
                    <span style={{ fontSize: 16 }}>{COMPONENT_META[type].icon}</span>
                    <span>{COMPONENT_META[type].label}</span>
                  </button>
                ))}
            </div>
          ))}
        </div>

        <div className="diy-canvas">
          <div className="diy-phone">
            <div className="diy-phone-status">
              <span>{new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}</span>
              <span>DIY · {page.name}</span>
              <span>100%</span>
            </div>
            <div className="diy-phone-screen" onClick={() => setSelectedId(null)}>
              {components.length === 0 ? (
                <div className="diy-empty-canvas">
                  <Empty description="从左侧添加区块开始设计" />
                </div>
              ) : (
                components.map((component, index) => {
                  const meta = COMPONENT_META[component.type];
                  return (
                    <div
                      key={component.id}
                      id={`diy-block-${component.id}`}
                      className={`diy-block${selectedId === component.id ? ' is-selected' : ''}`}
                      draggable
                      onDragStart={() => setDragIndex(index)}
                      onDragEnd={() => setDragIndex(null)}
                      onDragOver={(event) => event.preventDefault()}
                      onDrop={(event) => {
                        event.preventDefault();
                        if (dragIndex !== null) {
                          const next = moveItem(components, dragIndex, index);
                          if (next !== components) {
                            setComponents(next);
                            setDirty(true);
                          }
                        }
                        setDragIndex(null);
                      }}
                      onClick={(event) => {
                        event.stopPropagation();
                        setSelectedId(component.id);
                      }}
                    >
                      <div className="diy-block-bar">
                        <span className="diy-block-bar-label">
                          <HolderOutlined />
                          {meta.icon} {meta.label}
                        </span>
                        <Space size={0}>
                          <Button
                            type="text"
                            size="small"
                            icon={<ArrowUpOutlined />}
                            disabled={index === 0}
                            title="上移"
                            onClick={(event) => {
                              event.stopPropagation();
                              reorder(index, -1);
                            }}
                          />
                          <Button
                            type="text"
                            size="small"
                            icon={<ArrowDownOutlined />}
                            disabled={index === components.length - 1}
                            title="下移"
                            onClick={(event) => {
                              event.stopPropagation();
                              reorder(index, 1);
                            }}
                          />
                          <Button
                            type="text"
                            size="small"
                            icon={<CopyOutlined />}
                            title="复制"
                            onClick={(event) => {
                              event.stopPropagation();
                              duplicateComponent(index);
                            }}
                          />
                          <Button
                            type="text"
                            size="small"
                            danger
                            icon={<DeleteOutlined />}
                            title="删除"
                            onClick={(event) => {
                              event.stopPropagation();
                              removeComponent(component);
                            }}
                          />
                        </Space>
                      </div>
                      <BlockPreview
                        component={component}
                        products={products}
                        categories={categories}
                        coupons={couponMap}
                        now={now}
                      />
                    </div>
                  );
                })
              )}
            </div>
          </div>
          <div className="diy-canvas-tip">
            拖动区块可排序，也可用区块右上角的上下箭头调整；点击区块编辑属性
          </div>
        </div>

        <div className="diy-props">
          <PropertyPanel
            component={selectedComponent}
            onChange={updateComponent}
            products={products}
            categories={categories}
            coupons={coupons}
          />
        </div>
      </div>
    </div>
  );
};

export default DiyPageEditor;
