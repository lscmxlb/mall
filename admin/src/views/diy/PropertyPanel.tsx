import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Card, DatePicker, Empty, Form, Input, InputNumber, Modal, Radio, Select,
  Space, Switch, Table, Tag, Typography, message,
} from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { productApi } from '../../services/api';
import { COMPONENT_META, ALIGN_OPTIONS, type DiyComponent } from './types';
import { ColorField, ImageField } from './fields';
import { couponValueText, productSpecText, type RefCategory, type RefCoupon, type RefProduct } from './reference';

const { TextArea } = Input;

function cleanCategoryName(name?: string): string {
  return (name || '').replace(/^(—\s*)+/, '').trim();
}

interface ProductPickerProps {
  value: number[];
  onChange: (ids: number[]) => void;
  productMap: Map<number, RefProduct>;
  categoryId?: number | null;
}

const ProductPicker: React.FC<ProductPickerProps> = ({ value, onChange, productMap, categoryId }) => {
  const [visible, setVisible] = useState(false);
  const [loading, setLoading] = useState(false);
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [keyword, setKeyword] = useState('');
  const [selected, setSelected] = useState<number[]>(value);

  const fetchProducts = async (nextPage = 1, search = keyword) => {
    setLoading(true);
    try {
      const res = await productApi.list({
        page: nextPage,
        page_size: 10,
        title: search || undefined,
        category_id: categoryId || undefined,
      });
      setRows(res.data?.results || []);
      setTotal(res.data?.count || 0);
      setPage(nextPage);
    } catch {
      message.error('商品列表加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (visible) {
      setSelected(value);
      fetchProducts(1, keyword);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  return (
    <Space direction="vertical" style={{ width: '100%' }} size={6}>
      <Space wrap size={4}>
        {value.length === 0 && <span style={{ color: '#999', fontSize: 12 }}>未选择商品，将展示空橱窗</span>}
        {value.map((id) => (
          <Tag
            key={id}
            closable
            onClose={() => onChange(value.filter((item) => item !== id))}
          >
            {productMap.get(id)?.title || `商品 #${id}`}
          </Tag>
        ))}
      </Space>
      <Button size="small" icon={<PlusOutlined />} onClick={() => setVisible(true)}>
        选择商品
      </Button>
      <Modal
        title="选择商品"
        open={visible}
        width={760}
        onCancel={() => setVisible(false)}
        onOk={() => {
          onChange(selected);
          setVisible(false);
        }}
        okText={`确定（${selected.length}）`}
      >
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message={`${categoryId ? '已按所选分类筛选商品。' : ''}仅“已发布且在商城在售”的商品会显示在 H5 页面`}
        />
        <Space style={{ marginBottom: 12 }}>
          <Input.Search
            allowClear
            placeholder="搜索商品标题"
            style={{ width: 280 }}
            onSearch={(value) => {
              setKeyword(value);
              fetchProducts(1, value);
            }}
          />
        </Space>
        <Table
          size="small"
          rowKey="id"
          loading={loading}
          dataSource={rows}
          rowSelection={{
            selectedRowKeys: selected,
            preserveSelectedRowKeys: true,
            onChange: (keys) => setSelected(keys as number[]),
          }}
          pagination={{
            current: page,
            total,
            pageSize: 10,
            showSizeChanger: false,
            onChange: (nextPage) => fetchProducts(nextPage, keyword),
          }}
          columns={[
            {
              title: '商品',
              dataIndex: 'title',
              render: (title: string, row: any) => (
                <Space>
                  {row.featured_image?.url ? (
                    <img
                      src={row.featured_image.url}
                      alt=""
                      style={{ width: 36, height: 36, objectFit: 'cover', borderRadius: 4 }}
                    />
                  ) : (
                    <div
                      style={{
                        width: 36,
                        height: 36,
                        borderRadius: 4,
                        background: '#f5f5f5',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      📦
                    </div>
                  )}
                  <span>{title}</span>
                </Space>
              ),
            },
            {
              title: '规格',
              width: 140,
              render: (_: any, row: any) => {
                const spec = productSpecText(row);
                return spec ? <Tag>{spec}</Tag> : <span style={{ color: '#bbb' }}>默认</span>;
              },
            },
            {
              title: '状态',
              width: 180,
              render: (_: any, row: any) => (
                <Space size={4}>
                  <Tag color={row.status === 'published' ? 'green' : 'default'}>{row.status}</Tag>
                  <Tag color={row.listing_status === 'on_sale' ? 'blue' : 'default'}>
                    {row.listing_status === 'on_sale' ? '商城在售' : '未在售'}
                  </Tag>
                </Space>
              ),
            },
            {
              title: '价格',
              width: 100,
              render: (_: any, row: any) => `¥${Number(row.price_min || 0).toFixed(2)}`,
            },
          ]}
        />
      </Modal>
    </Space>
  );
};

interface PropertyPanelProps {
  component: DiyComponent | null;
  onChange: (component: DiyComponent) => void;
  products: Map<number, RefProduct>;
  categories: RefCategory[];
  coupons: RefCoupon[];
}

const PropertyPanel: React.FC<PropertyPanelProps> = ({
  component,
  onChange,
  products,
  categories,
  coupons,
}) => {
  if (!component) {
    return (
      <div style={{ padding: 24 }}>
        <Empty description="从左侧添加区块，或点击预览区选择区块" />
      </div>
    );
  }

  const { type, props } = component;
  const meta = COMPONENT_META[type];

  const setProp = (key: string, value: any) => {
    onChange({ ...component, props: { ...component.props, [key]: value } });
  };

  const setItemProp = (listKey: string, index: number, patch: Record<string, any>) => {
    const list = [...(component.props[listKey] || [])];
    list[index] = { ...list[index], ...patch };
    setProp(listKey, list);
  };

  const removeItem = (listKey: string, index: number) => {
    const list = [...(component.props[listKey] || [])];
    list.splice(index, 1);
    setProp(listKey, list);
  };

  const setGroupProp = (index: number, patch: Record<string, any>) => {
    const groups = [...(component.props.groups || [])];
    groups[index] = { ...groups[index], ...patch };
    setProp('groups', groups);
  };

  const removeGroup = (index: number) => {
    const groups = [...(component.props.groups || [])];
    groups.splice(index, 1);
    setProp('groups', groups);
  };

  const addGroup = () => {
    const groups = component.props.groups || [];
    setProp('groups', [
      ...groups,
      {
        category_id: null,
        title: '',
        subtitle: '',
        badge: '',
        icon: '',
        product_ids: [],
      },
    ]);
  };

  const topCategories = categories.filter((item) => !item.parent_id);
  const categoryOptions = categories.map((item) => {
    const parent = categories.find((category) => category.id === item.parent_id);
    return {
      label: parent
        ? `${cleanCategoryName(parent.name)} / ${cleanCategoryName(item.name)}`
        : cleanCategoryName(item.name),
      value: item.id,
    };
  });

  return (
    <div style={{ padding: 16 }}>
      <Space style={{ marginBottom: 12 }}>
        <span style={{ fontSize: 18 }}>{meta.icon}</span>
        <Typography.Text strong>{meta.label}</Typography.Text>
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          #{component.id}
        </Typography.Text>
      </Space>
      <Form layout="vertical" size="small">
        {type === 'banner' && (
          <>
            {(props.items || []).map((item: any, index: number) => (
              <Card
                key={index}
                size="small"
                title={`轮播项 ${index + 1}`}
                extra={
                  <Button
                    type="text"
                    danger
                    size="small"
                    icon={<DeleteOutlined />}
                    onClick={() => removeItem('items', index)}
                  />
                }
                style={{ marginBottom: 10 }}
              >
                <Form.Item label="图片" required>
                  <ImageField
                    value={item.image}
                    onChange={(value) => setItemProp('items', index, { image: value })}
                  />
                </Form.Item>
                <Form.Item label="标题">
                  <Input
                    value={item.title}
                    maxLength={60}
                    onChange={(e) => setItemProp('items', index, { title: e.target.value })}
                  />
                </Form.Item>
                <Form.Item label="跳转链接">
                  <Input
                    value={item.link}
                    placeholder="/h5/products 或 https://..."
                    onChange={(e) => setItemProp('items', index, { link: e.target.value })}
                  />
                </Form.Item>
              </Card>
            ))}
            <Button
              block
              icon={<PlusOutlined />}
              disabled={(props.items || []).length >= 10}
              onClick={() =>
                setProp('items', [...(props.items || []), { image: '', title: '', link: '' }])
              }
            >
              添加轮播图
            </Button>
            <Form.Item label="高度（px）" style={{ marginTop: 12 }}>
              <InputNumber
                min={80}
                max={600}
                value={props.height}
                style={{ width: '100%' }}
                onChange={(value) => setProp('height', value)}
              />
            </Form.Item>
            <Form.Item label="圆角（px）">
              <InputNumber
                min={0}
                max={32}
                value={props.radius}
                style={{ width: '100%' }}
                onChange={(value) => setProp('radius', value)}
              />
            </Form.Item>
          </>
        )}

        {type === 'image' && (
          <>
            <Form.Item label="图片" required>
              <ImageField value={props.image} onChange={(value) => setProp('image', value)} />
            </Form.Item>
            <Form.Item label="跳转链接">
              <Input
                value={props.link}
                placeholder="/h5/products 或 https://..."
                onChange={(e) => setProp('link', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="图片描述（alt）">
              <Input value={props.alt} maxLength={100} onChange={(e) => setProp('alt', e.target.value)} />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'text' && (
          <>
            <Form.Item label="文本内容" required>
              <TextArea
                rows={4}
                value={props.content}
                maxLength={2000}
                showCount
                onChange={(e) => setProp('content', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="对齐方式">
              <Select
                value={props.align}
                options={ALIGN_OPTIONS}
                onChange={(value) => setProp('align', value)}
              />
            </Form.Item>
            <Form.Item label="文字颜色">
              <ColorField value={props.color} onChange={(value) => setProp('color', value)} />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
            <Form.Item label="字号">
              <InputNumber
                min={12}
                max={40}
                value={props.font_size}
                style={{ width: '100%' }}
                onChange={(value) => setProp('font_size', value)}
              />
            </Form.Item>
            <Form.Item label="内边距（px）">
              <InputNumber
                min={0}
                max={40}
                value={props.padding}
                style={{ width: '100%' }}
                onChange={(value) => setProp('padding', value)}
              />
            </Form.Item>
          </>
        )}

        {type === 'nav' && (
          <>
            {(props.items || []).map((item: any, index: number) => (
              <Card
                key={index}
                size="small"
                title={`导航项 ${index + 1}`}
                extra={
                  <Button
                    type="text"
                    danger
                    size="small"
                    icon={<DeleteOutlined />}
                    onClick={() => removeItem('items', index)}
                  />
                }
                style={{ marginBottom: 10 }}
              >
                <Form.Item label="标题" required>
                  <Input
                    value={item.title}
                    maxLength={20}
                    onChange={(e) => setItemProp('items', index, { title: e.target.value })}
                  />
                </Form.Item>
                <Form.Item label="图标" extra="支持 emoji 或图片地址">
                  <Input
                    value={item.icon}
                    placeholder="📌 或 /media/..."
                    onChange={(e) => setItemProp('items', index, { icon: e.target.value })}
                  />
                </Form.Item>
                <Form.Item label="跳转链接">
                  <Input
                    value={item.link}
                    placeholder="/h5/products"
                    onChange={(e) => setItemProp('items', index, { link: e.target.value })}
                  />
                </Form.Item>
              </Card>
            ))}
            <Button
              block
              icon={<PlusOutlined />}
              disabled={(props.items || []).length >= 12}
              onClick={() =>
                setProp('items', [...(props.items || []), { title: '', icon: '📌', link: '' }])
              }
            >
              添加导航项
            </Button>
            <Form.Item label="每行数量" style={{ marginTop: 12 }}>
              <Radio.Group
                optionType="button"
                value={props.columns}
                options={[3, 4, 5].map((n) => ({ label: `${n} 个`, value: n }))}
                onChange={(e) => setProp('columns', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'product_grid' && (
          <>
            <Form.Item label="标题">
              <Input value={props.title} maxLength={60} onChange={(e) => setProp('title', e.target.value)} />
            </Form.Item>
            <Form.Item label="商品">
              <ProductPicker
                value={props.product_ids || []}
                onChange={(ids) => setProp('product_ids', ids)}
                productMap={products}
              />
            </Form.Item>
            <Form.Item label="每行数量">
              <Radio.Group
                optionType="button"
                value={props.columns}
                options={[2, 3].map((n) => ({ label: `${n} 个`, value: n }))}
                onChange={(e) => setProp('columns', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="显示价格">
              <Switch checked={props.show_price !== false} onChange={(value) => setProp('show_price', value)} />
            </Form.Item>
          </>
        )}

        {type === 'category_nav' && (
          <>
            <Form.Item label="标题">
              <Input value={props.title} maxLength={60} onChange={(e) => setProp('title', e.target.value)} />
            </Form.Item>
            <Form.Item label="分类" extra="留空时展示全部一级分类">
              <Select
                mode="multiple"
                value={props.category_ids || []}
                placeholder="选择分类"
                options={topCategories.map((item) => ({ label: item.name, value: item.id }))}
                onChange={(ids) => setProp('category_ids', ids)}
              />
            </Form.Item>
            <Form.Item label="每行数量">
              <Radio.Group
                optionType="button"
                value={props.columns}
                options={[4, 5].map((n) => ({ label: `${n} 个`, value: n }))}
                onChange={(e) => setProp('columns', e.target.value)}
              />
            </Form.Item>
          </>
        )}

        {type === 'menu_products' && (
          <>
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 12 }}
              message="左侧为分类栏，右侧为当前分类商品。选择分类会自动带入分类名称；选择商品后，名称、规格、价格、描述与标签均从商品档案自动读取。"
            />
            {(props.groups || []).map((group: any, index: number) => {
              const selectedProducts = (group.product_ids || [])
                .map((id: number) => products.get(id))
                .filter(Boolean) as RefProduct[];
              return (
                <Card
                  key={index}
                  size="small"
                  title={`分类分组 ${index + 1}`}
                  extra={
                    <Button
                      type="text"
                      danger
                      size="small"
                      icon={<DeleteOutlined />}
                      onClick={() => removeGroup(index)}
                    />
                  }
                  style={{ marginBottom: 10 }}
                >
                  <Form.Item label="商品分类">
                    <Select
                      allowClear
                      showSearch
                      optionFilterProp="label"
                      value={group.category_id || undefined}
                      placeholder="选择分类（自动带入分组名称）"
                      options={categoryOptions}
                      onChange={(value) => {
                        const next = categories.find((item) => item.id === value);
                        const prev = categories.find((item) => item.id === group.category_id);
                        const currentTitle = String(group.title || '').trim();
                        const shouldFill =
                          !currentTitle || currentTitle === cleanCategoryName(prev?.name);
                        setGroupProp(index, {
                          category_id: value ?? null,
                          ...(shouldFill && next
                            ? { title: cleanCategoryName(next.name) }
                            : {}),
                        });
                      }}
                    />
                  </Form.Item>
                  <Form.Item label="左侧分组名称" required>
                    <Input
                      value={group.title}
                      maxLength={20}
                      placeholder="选择分类后自动带入，可自定义"
                      onChange={(e) => setGroupProp(index, { title: e.target.value })}
                    />
                  </Form.Item>
                  <Form.Item label="右侧分组副标题">
                    <Input
                      value={group.subtitle}
                      maxLength={60}
                      onChange={(e) => setGroupProp(index, { subtitle: e.target.value })}
                    />
                  </Form.Item>
                  <Space style={{ display: 'flex' }} align="start">
                    <Form.Item label="分组角标" extra="如：2周年上">
                      <Input
                        value={group.badge}
                        maxLength={10}
                        style={{ width: 130 }}
                        onChange={(e) => setGroupProp(index, { badge: e.target.value })}
                      />
                    </Form.Item>
                    <Form.Item label="分组图标" extra="emoji 或图片地址">
                      <Input
                        value={group.icon}
                        maxLength={20}
                        style={{ width: 130 }}
                        placeholder="🔥"
                        onChange={(e) => setGroupProp(index, { icon: e.target.value })}
                      />
                    </Form.Item>
                  </Space>
                  <Form.Item label="分组商品" extra="商品列表已按所选分类筛选">
                    <ProductPicker
                      value={group.product_ids || []}
                      onChange={(ids) => setGroupProp(index, { product_ids: ids })}
                      productMap={products}
                      categoryId={group.category_id}
                    />
                  </Form.Item>
                  {selectedProducts.length > 0 && (
                    <div className="diy-menu-auto">
                      <div className="diy-menu-auto-title">自动带入的商品信息</div>
                      {selectedProducts.map((product) => (
                        <div className="diy-menu-auto-row" key={product.id}>
                          <span className="diy-menu-auto-name">{product.title}</span>
                          <span className="diy-menu-auto-spec">
                            {productSpecText(product) || '默认规格'}
                          </span>
                          <span className="diy-menu-auto-price">
                            ¥{Number(product.price_min || 0).toFixed(2)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              );
            })}
            <Button
              block
              icon={<PlusOutlined />}
              disabled={(props.groups || []).length >= 15}
              onClick={addGroup}
            >
              添加分类分组
            </Button>
            <Form.Item label="显示商品描述" style={{ marginTop: 12 }}>
              <Switch
                checked={props.show_description !== false}
                onChange={(value) => setProp('show_description', value)}
              />
            </Form.Item>
            <Form.Item label="显示商品标签">
              <Switch
                checked={props.show_tags !== false}
                onChange={(value) => setProp('show_tags', value)}
              />
            </Form.Item>
            <Form.Item label="显示划线原价">
              <Switch
                checked={props.show_original_price !== false}
                onChange={(value) => setProp('show_original_price', value)}
              />
            </Form.Item>
            <Form.Item label="区块高度（px）">
              <InputNumber
                min={300}
                max={900}
                value={props.height}
                style={{ width: '100%' }}
                onChange={(value) => setProp('height', value)}
              />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'spacer' && (
          <>
            <Form.Item label="高度（px）">
              <InputNumber
                min={4}
                max={200}
                value={props.height}
                style={{ width: '100%' }}
                onChange={(value) => setProp('height', value)}
              />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'notice' && (
          <>
            <Form.Item label="公告内容" required>
              <TextArea
                rows={2}
                value={props.text}
                maxLength={200}
                onChange={(e) => setProp('text', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="图标" extra="支持 emoji">
              <Input value={props.icon} maxLength={20} onChange={(e) => setProp('icon', e.target.value)} />
            </Form.Item>
            <Form.Item label="跳转链接">
              <Input value={props.link} onChange={(e) => setProp('link', e.target.value)} />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
            <Form.Item label="文字颜色">
              <ColorField value={props.color} onChange={(value) => setProp('color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'countdown' && (
          <>
            <Form.Item label="标题">
              <Input value={props.title} maxLength={60} onChange={(e) => setProp('title', e.target.value)} />
            </Form.Item>
            <Form.Item label="结束时间" required>
              <DatePicker
                showTime
                style={{ width: '100%' }}
                value={props.end_time ? dayjs(props.end_time) : null}
                onChange={(value) => setProp('end_time', value ? value.toISOString() : '')}
              />
            </Form.Item>
            <Form.Item label="背景色">
              <ColorField value={props.bg_color} onChange={(value) => setProp('bg_color', value)} />
            </Form.Item>
            <Form.Item label="文字颜色">
              <ColorField value={props.text_color} onChange={(value) => setProp('text_color', value)} />
            </Form.Item>
          </>
        )}

        {type === 'video' && (
          <>
            <Form.Item label="视频标题">
              <Input value={props.title} maxLength={60} onChange={(e) => setProp('title', e.target.value)} />
            </Form.Item>
            <Form.Item label="视频地址" required extra="支持 mp4 直链或 https 地址">
              <Input
                value={props.url}
                placeholder="https://.../video.mp4"
                onChange={(e) => setProp('url', e.target.value)}
              />
            </Form.Item>
            <Form.Item label="封面图">
              <ImageField value={props.poster} onChange={(value) => setProp('poster', value)} />
            </Form.Item>
          </>
        )}

        {type === 'coupon' && (
          <>
            <Form.Item label="标题">
              <Input value={props.title} maxLength={60} onChange={(e) => setProp('title', e.target.value)} />
            </Form.Item>
            <Form.Item label="优惠券" extra="留空时展示全部可领取优惠券">
              <Select
                mode="multiple"
                value={props.coupon_ids || []}
                placeholder="选择优惠券"
                options={coupons.map((item) => ({
                  label: `${item.name}（${couponValueText(item)}）`,
                  value: item.id,
                }))}
                onChange={(ids) => setProp('coupon_ids', ids)}
              />
            </Form.Item>
            <Form.Item label="每行数量">
              <Radio.Group
                optionType="button"
                value={props.columns}
                options={[1, 2].map((n) => ({ label: `${n} 个`, value: n }))}
                onChange={(e) => setProp('columns', e.target.value)}
              />
            </Form.Item>
          </>
        )}

        {type === 'rich_text' && (
          <>
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 12 }}
              message="支持 p、br、strong、em、a、img、ul、ol、li、h1-h4 等标签；script、iframe、事件属性等会被服务端过滤。"
            />
            <Form.Item label="HTML 内容" required>
              <TextArea
                rows={12}
                value={props.html}
                maxLength={20000}
                style={{ fontFamily: 'monospace' }}
                onChange={(e) => setProp('html', e.target.value)}
              />
            </Form.Item>
          </>
        )}
      </Form>
    </div>
  );
};

export default PropertyPanel;
