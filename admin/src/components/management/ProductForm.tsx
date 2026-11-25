import React, { useState, useEffect, useMemo } from 'react';
import {
  Form, Input, Button, Select, Space, message, Checkbox, InputNumber, Alert, Image, Tabs, Upload, Tag,
} from 'antd';
import type { TabsProps } from 'antd';
import {
  ArrowLeftOutlined, DollarOutlined, UploadOutlined, DeleteOutlined,
} from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi, categoryApi, tagApi, uomApi, waterProductConfigApi } from '../../services/api';
import SkuManagement from './SkuManagement';
import RichTextEditor from './product/RichTextEditor';
import ProductPreview from './product/ProductPreview';
import ParamsEditor from './product/ParamsEditor';

const { Option } = Select;
const { TextArea } = Input;

interface ProductFormData {
  title: string;
  summary: string;
  content: string;
  status: 'draft' | 'published' | 'archived';
  material_type: 'raw' | 'semi' | 'finished';
  uom?: number;
  has_specs: boolean;
  is_featured: boolean;
  categories: number[];
  tags: number[];
  price?: string;
  weight?: string;
  dimensions?: string;
  min_order_quantity: number;
  max_purchase_quantity: number;
  featured_image?: number;
  video_url?: string;
  share_image_url?: string;
  origin?: string;
  manufacturer?: string;
  approval_number?: string;
  batch_number?: string;
  params?: { name: string; value: string }[];
  service_tags?: string[];
  water_type?: number;
  base_product?: number;
  is_bucket_deposit?: boolean;
  deposit_price?: number;
  buy_count?: number;
  give_buckets?: number;
  expire_days?: number;
  delivery_fee?: number;
  delivery_fee_once?: boolean;
  min_delivery_buckets?: number;
  credit_amount?: number;
  allow_pickup?: boolean;
}

const WATER_BUSINESS_FIELDS = new Set([
  'water_type', 'base_product', 'is_bucket_deposit', 'deposit_price', 'buy_count', 'give_buckets',
  'expire_days', 'delivery_fee', 'delivery_fee_once', 'min_delivery_buckets',
  'credit_amount', 'allow_pickup',
]);

const SERVICE_TAG_PRESETS = [
  '正品保证', '快速配送', '售后无忧', '本地极速达',
  '7 天无理由退换', '支持货到付款', '免费配送',
];
const DEFAULT_SERVICE_TAGS = ['正品保证', '快速配送', '售后无忧'];

const DETAIL_FIELDS = new Set([
  'summary', 'content', 'params', 'service_tags', 'video_url', 'share_image_url',
  'origin', 'manufacturer', 'approval_number', 'batch_number',
]);

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  published: { label: '已发布', color: 'green' },
  archived: { label: '已归档', color: 'orange' },
};

const ProductForm: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [form] = Form.useForm<ProductFormData>();
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<any[]>([]);
  const [tags, setTags] = useState<any[]>([]);
  const [uoms, setUoms] = useState<any[]>([]);
  const [featuredImageUrl, setFeaturedImageUrl] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [activeTab, setActiveTab] = useState('basic');
  const [videoUploading, setVideoUploading] = useState(false);
  const [waterConfigId, setWaterConfigId] = useState<number | null>(null);
  const [waterConfigs, setWaterConfigs] = useState<any[]>([]);

  useEffect(() => {
    waterProductConfigApi.list({ page_size: 200 })
      .then((res: any) => {
        const body = res.data;
        setWaterConfigs(Array.isArray(body) ? body : body?.results || []);
      })
      .catch(() => setWaterConfigs([]));
  }, []);

  const baseProductOptions = useMemo(
    () => waterConfigs
      .filter((item: any) => item.water_type === 1 && String(item.product) !== String(params.id))
      .map((item: any) => ({ value: item.product, label: item.product_name || `#${item.product}` })),
    [waterConfigs, params.id],
  );

  const hasSpecs = Form.useWatch('has_specs', form);
  const watchStatus = Form.useWatch('status', form);
  const waterType = Form.useWatch('water_type', form);
  const bucketDeposit = Form.useWatch('is_bucket_deposit', form);
  const buyCount = Form.useWatch('buy_count', form);
  const giveBuckets = Form.useWatch('give_buckets', form);
  const waterTotalBuckets = Number(buyCount || 0) + Number(giveBuckets || 0);
  const watchTitle = Form.useWatch('title', form);
  const watchSummary = Form.useWatch('summary', form);
  const watchContent = Form.useWatch('content', form);
  const watchParams = Form.useWatch('params', form);
  const watchServiceTags = Form.useWatch('service_tags', form);
  const watchFeaturedImage = Form.useWatch('featured_image', form);
  const watchPrice = Form.useWatch('price', form);

  const [editPriceLabel, setEditPriceLabel] = useState('');
  const previewPrice = useMemo(() => {
    if (isEditing) return editPriceLabel;
    return watchPrice ? String(watchPrice) : '';
  }, [isEditing, editPriceLabel, watchPrice]);

  const previewImage = useMemo(() => {
    if (!watchFeaturedImage) return undefined;
    if (featuredImageUrl) return featuredImageUrl;
    return undefined;
  }, [watchFeaturedImage, featuredImageUrl]);

  const fetchCategoriesAndTags = async () => {
    try {
      const [catRes, tagRes, uomRes]: any = await Promise.all([
        categoryApi.listFlat(), tagApi.list(), uomApi.list({ is_active: 'true' }),
      ]);
      setCategories(catRes.data?.results || []);
      setTags(tagRes.data?.results || []);
      setUoms(uomRes.data?.results || []);
    } catch (error) {
      console.error('获取分类和标签失败:', error);
      message.error('获取分类和标签失败');
    }
  };

  const loadProduct = async (id: number) => {
    try {
      const response = await productApi.detail(id);
      const product = response.data;

      form.setFieldsValue({
        title: product.title,
        summary: product.summary,
        content: product.content,
        status: product.status,
        material_type: product.material_type,
        uom: product.uom,
        has_specs: product.has_specs,
        is_featured: product.is_featured,
        categories: (product.categories || []).map((cat: any) => cat.id),
        tags: (product.tags || []).map((tag: any) => tag.id),
        weight: product.weight ? product.weight.toString() : undefined,
        dimensions: product.dimensions || undefined,
        min_order_quantity: product.min_order_quantity,
        max_purchase_quantity: product.max_purchase_quantity,
        featured_image: product.featured_image?.id,
        video_url: product.video_url || undefined,
        share_image_url: product.share_image_url || undefined,
        origin: product.origin || undefined,
        manufacturer: product.manufacturer || undefined,
        approval_number: product.approval_number || undefined,
        batch_number: product.batch_number || undefined,
        params: Array.isArray(product.params) ? product.params : [],
        service_tags: Array.isArray(product.service_tags) ? product.service_tags : [],
        ...(product.water_config ? {
          water_type: product.water_config.water_type,
          base_product: product.water_config.base_product ?? undefined,
          is_bucket_deposit: product.water_config.is_bucket_deposit,
          deposit_price: Number(product.water_config.deposit_price) || 0,
          buy_count: product.water_config.buy_count,
          give_buckets: product.water_config.give_buckets,
          expire_days: product.water_config.expire_days,
          delivery_fee: Number(product.water_config.delivery_fee) || 0,
          delivery_fee_once: product.water_config.delivery_fee_once,
          min_delivery_buckets: product.water_config.min_delivery_buckets,
          credit_amount: Number(product.water_config.credit_amount) || 0,
          allow_pickup: product.water_config.allow_pickup,
        } : {}),
      });
      setWaterConfigId(product.water_config?.id ?? null);
      setFeaturedImageUrl(product.featured_image?.absolute_url || product.featured_image?.url || null);
      const min = product.price_min ?? product.price;
      setEditPriceLabel(min !== undefined && min !== null && min !== '' ? String(min) : '');
    } catch (error) {
      console.error('加载产品详情失败:', error);
      message.error('加载产品详情失败');
    }
  };

  const saveWaterConfig = async (productId: number, values: ProductFormData) => {
    const waterTypeValue = Number(values.water_type ?? 0);
    if (!waterTypeValue && !waterConfigId) return;
    const payload = {
      product: productId,
      water_type: waterTypeValue,
      base_product: waterTypeValue === 2 ? values.base_product : null,
      is_bucket_deposit: !!values.is_bucket_deposit,
      deposit_price: Number(values.deposit_price ?? 0),
      buy_count: Number(values.buy_count ?? 0),
      give_buckets: Number(values.give_buckets ?? 0),
      expire_days: Number(values.expire_days ?? 365),
      delivery_fee: Number(values.delivery_fee ?? 0),
      delivery_fee_once: values.delivery_fee_once !== false,
      min_delivery_buckets: Number(values.min_delivery_buckets ?? 0),
      credit_amount: Number(values.credit_amount ?? 0),
      allow_pickup: values.allow_pickup !== false,
    };
    if (waterConfigId) {
      await waterProductConfigApi.update(waterConfigId, payload);
    } else {
      const res: any = await waterProductConfigApi.create(payload);
      setWaterConfigId(res.data?.id ?? res.data?.data?.id ?? null);
    }
  };

  const onFinish = async (values: ProductFormData) => {
    setLoading(true);
    try {
      const payload: Record<string, any> = {
        title: values.title,
        summary: values.summary || '',
        content: values.content || '',
        status: values.status,
        material_type: values.material_type,
        uom: values.uom ?? null,
        has_specs: !!values.has_specs,
        is_featured: !!values.is_featured,
        categories: values.categories || [],
        tags: values.tags || [],
        min_order_quantity: values.min_order_quantity ?? 1,
        max_purchase_quantity: values.max_purchase_quantity ?? 0,
        dimensions: values.dimensions || null,
        featured_image: values.featured_image ?? null,
        video_url: values.video_url || '',
        share_image_url: values.share_image_url || '',
        origin: values.origin || '',
        manufacturer: values.manufacturer || '',
        approval_number: values.approval_number || '',
        batch_number: values.batch_number || '',
        params: (values.params || []).map((p) => ({
          name: (p.name || '').trim(),
          value: (p.value || '').trim(),
        })),
        service_tags: (values.service_tags || [])
          .map((t) => (t || '').trim())
          .filter(Boolean),
      };
      if (values.weight !== undefined && values.weight !== null && values.weight !== '') {
        payload.weight = values.weight;
      } else {
        payload.weight = null;
      }

      if (isEditing) {
        await productApi.update(Number(params.id), payload);
        await saveWaterConfig(Number(params.id), values);
        message.success('产品更新成功');
        loadProduct(Number(params.id));
      } else {
        if (!values.has_specs) {
          payload.price = values.price;
        }
        const res = await productApi.create(payload);
        const newId = res.data?.id;
        if (newId) {
          await saveWaterConfig(newId, values);
        }
        message.success(values.has_specs ? '产品创建成功，请在编辑页配置 SKU' : '产品创建成功');
        navigate(newId ? `/products/${newId}/edit` : '/products');
      }
    } catch (error: any) {
      console.error('提交产品失败:', error);
      const detail = error?.response?.data;
      message.error(typeof detail === 'object' ? JSON.stringify(detail) : '提交产品失败');
    } finally {
      setLoading(false);
    }
  };

  const onFinishFailed = ({ errorFields }: any) => {
    const first = errorFields?.[0]?.name?.[0];
    if (typeof first === 'string') {
      setActiveTab(
        DETAIL_FIELDS.has(first) ? 'detail' : WATER_BUSINESS_FIELDS.has(first) ? 'water' : 'basic',
      );
    }
  };

  const handleUpload = async (options: any) => {
    const { file, onSuccess, onError } = options;
    const formData = new FormData();
    formData.append('file', file as File);
    formData.append('title', (file as File).name);
    formData.append('file_type', 'image');
    try {
      const res = await productApi.uploadMedia(formData);
      const media = res.data;
      form.setFieldsValue({ featured_image: media.id });
      setFeaturedImageUrl(media.absolute_url || media.url || null);
      onSuccess?.(media);
      message.success('图片已上传');
    } catch (error: any) {
      onError?.(error);
      message.error(error?.message || '图片上传失败');
    }
  };

  const handleVideoUpload = async (options: any) => {
    const { file, onSuccess, onError } = options;
    setVideoUploading(true);
    const formData = new FormData();
    formData.append('file', file as File);
    formData.append('title', (file as File).name);
    formData.append('file_type', 'video');
    try {
      const res = await productApi.uploadMedia(formData);
      const media = res.data;
      form.setFieldsValue({ video_url: media.absolute_url || media.url });
      onSuccess?.(media);
      message.success('视频已上传');
    } catch (error: any) {
      onError?.(error);
      message.error(error?.message || '视频上传失败，可改用视频 URL');
    } finally {
      setVideoUploading(false);
    }
  };

  const clearFeaturedImage = () => {
    form.setFieldsValue({ featured_image: undefined });
    setFeaturedImageUrl(null);
  };

  useEffect(() => {
    fetchCategoriesAndTags();
    if (params.id) {
      setIsEditing(true);
      loadProduct(Number(params.id));
    }
  }, [params.id]);

  const contentValidator = (_: any, value: string) => {
    const html = (value || '').trim();
    const text = html.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim();
    const hasImage = /<img\b/i.test(html);
    if (!text && !hasImage) {
      return Promise.reject(new Error('请输入商品详情内容，或至少插入一张图片'));
    }
    if (/<img[^>]+src\s*=\s*["']\s*data:image/i.test(html)) {
      return Promise.reject(new Error('请使用工具栏上传图片后再保存，不支持 base64 内嵌图片'));
    }
    return Promise.resolve();
  };

  const tabItems: TabsProps['items'] = [
    {
      key: 'basic',
      label: '基础信息',
      forceRender: true,
      children: (
        <div>
          <div className="form-section">
            <div className="form-section-head">
              <h3>基本信息</h3>
              <span className="desc">商品标题、上架状态与计量方式</span>
            </div>
            <div className="form-grid">
              <Form.Item
                name="title"
                label="标题"
                style={{ gridColumn: 'span 2' }}
                rules={[{ required: true, message: '请输入产品标题' }]}
              >
                <Input placeholder="请输入产品标题" />
              </Form.Item>
              <Form.Item name="status" label="状态" rules={[{ required: true, message: '请选择产品状态' }]}>
                <Select placeholder="请选择状态">
                  <Option value="draft">草稿</Option>
                  <Option value="published">已发布</Option>
                  <Option value="archived">已归档</Option>
                </Select>
              </Form.Item>
              <Form.Item name="material_type" label="物料类型" rules={[{ required: true, message: '请选择物料类型' }]}>
                <Select placeholder="请选择物料类型">
                  <Option value="raw">原材料</Option>
                  <Option value="semi">半成品</Option>
                  <Option value="finished">成品</Option>
                </Select>
              </Form.Item>
              <Form.Item name="uom" label="计量单位" tooltip="库存/过账基本单位；采购等单据可录入其他单位并按换算折算">
                <Select allowClear placeholder="默认 件">
                  {uoms.map((uom) => (
                    <Option key={uom.id} value={uom.id}>{uom.name}（{uom.symbol}）</Option>
                  ))}
                </Select>
              </Form.Item>
              <Form.Item name="has_specs" label="多规格" valuePropName="checked">
                <Checkbox>启用多规格（SKU 组合，如颜色/尺码）</Checkbox>
              </Form.Item>
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>规格与包装</h3>
              <span className="desc">用于物流计费与下单数量限制</span>
            </div>
            <div className="form-grid cols-4">
              <Form.Item name="weight" label="重量（kg）">
                <Input type="number" step="0.01" placeholder="请输入重量" />
              </Form.Item>
              <Form.Item name="dimensions" label="尺寸">
                <Input placeholder="如：20x15x10cm" />
              </Form.Item>
              <Form.Item name="min_order_quantity" label="起购数量">
                <InputNumber min={1} style={{ width: '100%' }} />
              </Form.Item>
              <Form.Item name="max_purchase_quantity" label="限购数量" tooltip="0 表示不限购">
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>分类与推荐</h3>
              <span className="desc">决定商品出现在哪些频道与货架</span>
            </div>
            <div className="form-grid cols-3">
              <Form.Item name="categories" label="分类">
                <Select mode="multiple" placeholder="请选择分类" optionFilterProp="children">
                  {categories.map((category) => (
                    <Option key={category.id} value={category.id}>{category.name}</Option>
                  ))}
                </Select>
              </Form.Item>
              <Form.Item name="tags" label="标签">
                <Select mode="multiple" placeholder="请选择标签" optionFilterProp="children">
                  {tags.map((tag) => (
                    <Option key={tag.id} value={tag.id}>{tag.name}</Option>
                  ))}
                </Select>
              </Form.Item>
              <Form.Item name="is_featured" label="是否推荐" valuePropName="checked">
                <Checkbox>推荐到首页</Checkbox>
              </Form.Item>
              {!isEditing && !hasSpecs && (
                <Form.Item name="price" label="价格" rules={[{ required: true, message: '无规格商品必须填写价格' }]}>
                  <Input prefix={<DollarOutlined />} type="number" step="0.01" placeholder="默认 SKU 价格" />
                </Form.Item>
              )}
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>商品主图</h3>
              <span className="desc">展示在商品列表与详情页顶部；不上传则先使用图册首图</span>
            </div>
            <Space align="start" size={12}>
              <Upload accept="image/*" showUploadList={false} customRequest={handleUpload}>
                <Button icon={<UploadOutlined />}>{featuredImageUrl ? '替换图片' : '上传图片'}</Button>
              </Upload>
              {featuredImageUrl && (
                <>
                  <Image src={featuredImageUrl} alt="特色图片" width={120} height={90} style={{ objectFit: 'cover', borderRadius: 4 }} />
                  <Button type="text" danger icon={<DeleteOutlined />} onClick={clearFeaturedImage}>移除</Button>
                </>
              )}
            </Space>
            <Form.Item name="featured_image" hidden>
              <InputNumber />
            </Form.Item>
          </div>

          {hasSpecs && !isEditing && (
            <Alert
              type="warning"
              showIcon
              message="多规格商品：创建后将跳转到编辑页，在「规格库存」中配置各规格组合的价格与编码。"
            />
          )}
        </div>
      ),
    },
    {
      key: 'detail',
      label: '商品详情',
      forceRender: true,
      children: (
        <div style={{ display: 'flex', gap: 24, alignItems: 'flex-start' }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="form-section">
              <div className="form-section-head">
                <h3>卖点与图文</h3>
                <span className="desc">详情页正文与价格下方的一句话卖点</span>
              </div>
              <Form.Item name="summary" label="商品卖点摘要">
                <TextArea rows={2} maxLength={200} showCount placeholder="一句话卖点，展示在价格下方（可选）" />
              </Form.Item>

              <Form.Item
                name="content"
                label="图文详情"
                rules={[{ validator: contentValidator }]}
                extra="支持图片、文字、列表与链接；图片请用工具栏上传，小程序端会自动适配宽度。"
              >
                <RichTextEditor height={520} />
              </Form.Item>
            </div>

            <div className="form-section">
              <div className="form-section-head">
                <h3>服务与参数</h3>
                <span className="desc">展示在详情页的服务承诺与规格参数表</span>
              </div>
              <Form.Item
                name="service_tags"
                label="服务保障"
                extra="最多 8 个，可自定义；新建商品默认带正品保证 / 快速配送 / 售后无忧"
                rules={[{
                  validator: (_, value: string[]) => {
                    const tags = (value || []).map((t) => (t || '').trim()).filter(Boolean);
                    if (tags.length > 8) return Promise.reject(new Error('服务保障最多 8 个'));
                    if (tags.some((t) => t.length > 20)) return Promise.reject(new Error('单个服务保障不超过 20 字'));
                    return Promise.resolve();
                  },
                }]}
              >
                <Select
                  mode="tags"
                  placeholder="选择或输入服务保障标签"
                  maxTagCount="responsive"
                  options={SERVICE_TAG_PRESETS.map((t) => ({ value: t, label: t }))}
                />
              </Form.Item>

              <Form.Item
                name="params"
                label="商品参数"
                rules={[{
                  validator: (_, value: { name: string; value: string }[]) => {
                    const rows = value || [];
                    if (rows.length > 30) return Promise.reject(new Error('商品参数最多 30 条'));
                    const emptyIndex = rows.findIndex((row) => !(row.name || '').trim());
                    if (emptyIndex >= 0) return Promise.reject(new Error(`第 ${emptyIndex + 1} 条参数名不能为空`));
                    if (rows.some((row) => (row.name || '').trim().length > 50)) {
                      return Promise.reject(new Error('参数名不超过 50 字'));
                    }
                    if (rows.some((row) => (row.value || '').length > 500)) {
                      return Promise.reject(new Error('参数值不超过 500 字'));
                    }
                    return Promise.resolve();
                  },
                }]}
              >
                <ParamsEditor />
              </Form.Item>
            </div>

            <div className="form-section">
              <div className="form-section-head">
                <h3>产地与资质</h3>
                <span className="desc">用于详情页背书与售后追溯，均为选填</span>
              </div>
              <div className="form-grid">
                <Form.Item name="origin" label="产地">
                  <Input maxLength={100} placeholder="如：广东 广州" />
                </Form.Item>
                <Form.Item name="manufacturer" label="生产厂家">
                  <Input maxLength={200} placeholder="生产厂商名称" />
                </Form.Item>
                <Form.Item name="approval_number" label="批准文号">
                  <Input maxLength={100} placeholder="选填" />
                </Form.Item>
                <Form.Item name="batch_number" label="批号">
                  <Input maxLength={100} placeholder="选填" />
                </Form.Item>
              </div>
            </div>

            <div className="form-section">
              <div className="form-section-head">
                <h3>视频与分享</h3>
                <span className="desc">视频在详情页参数区之后展示；分享图用于转发卡片</span>
              </div>
              <Form.Item label="商品视频" extra="上传失败时可粘贴视频 URL">
                <Space.Compact style={{ width: '100%' }}>
                  <Form.Item name="video_url" noStyle>
                    <Input placeholder="视频 URL（https://...）" />
                  </Form.Item>
                  <Upload accept="video/*" showUploadList={false} customRequest={handleVideoUpload}>
                    <Button icon={<UploadOutlined />} loading={videoUploading}>上传视频</Button>
                  </Upload>
                </Space.Compact>
              </Form.Item>

              <Form.Item name="share_image_url" label="分享图 URL" tooltip="分享卡片使用的图片地址，选填">
                <Input placeholder="https://..." />
              </Form.Item>
            </div>
          </div>

          <div className="form-aside">
            <ProductPreview
              title={watchTitle}
              price={previewPrice}
              summary={watchSummary}
              content={watchContent}
              params={watchParams}
              serviceTags={watchServiceTags}
              imageUrl={previewImage}
            />
          </div>
        </div>
      ),
    },
    {
      key: 'water',
      label: '水业务',
      forceRender: true,
      children: (
        <div>
          <Alert
            style={{ marginBottom: 14 }}
            type="info"
            showIcon
            message="水票/促销套餐需配置买赠规则；押金与配送费在结算页自动计算，这里只定价格口径。"
          />

          <div className="form-section">
            <div className="form-section-head">
              <h3>业务类型</h3>
              <span className="desc">决定该商品在客户端的下单方式</span>
            </div>
            <div className="form-grid cols-3">
              <Form.Item name="water_type" label="业务类型">
                <Select>
                  <Option value={0}>普通商品</Option>
                  <Option value={1}>水票</Option>
                  <Option value={2}>促销套餐</Option>
                  <Option value={3}>配送费</Option>
                </Select>
              </Form.Item>
              <Form.Item
                name="base_product"
                label="归属基础水种"
                rules={[{ required: waterType === 2, message: '促销套餐必须归属水票类基础水种' }]}
                extra={waterType === 2 ? '水票到账、押金、配送与佣金按基础水种归集' : '仅促销套餐需要'}
              >
                <Select
                  showSearch
                  allowClear
                  optionFilterProp="label"
                  placeholder="选择水票类基础商品"
                  disabled={waterType !== 2}
                  options={baseProductOptions}
                />
              </Form.Item>
              <Form.Item name="allow_pickup" label="允许自提" valuePropName="checked">
                <Checkbox>支持网点自提</Checkbox>
              </Form.Item>
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>押金与账期</h3>
              <span className="desc">循环桶押金按桶收取，退桶时按单桶押金退回</span>
            </div>
            <div className="form-grid cols-3">
              <Form.Item name="is_bucket_deposit" label="循环桶押金" valuePropName="checked">
                <Checkbox>收取循环桶押金</Checkbox>
              </Form.Item>
              <Form.Item
                name="deposit_price"
                label="单桶押金（元）"
                extra={bucketDeposit ? undefined : '开启「收取循环桶押金」后可填'}
              >
                <InputNumber min={0} precision={2} style={{ width: '100%' }} disabled={!bucketDeposit} />
              </Form.Item>
              <Form.Item name="credit_amount" label="固定信用额度（元）" tooltip="0 表示不授予">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>买赠规则</h3>
              <span className="desc">
                {waterType === 1 || waterType === 2 ? '按「买 N 赠 M」生成水票桶数' : '业务类型选择「水票 / 促销套餐」后可填'}
              </span>
            </div>
            <div className="form-grid cols-4">
              <Form.Item name="buy_count" label="购买桶数">
                <InputNumber min={0} style={{ width: '100%' }} disabled={!(waterType === 1 || waterType === 2)} />
              </Form.Item>
              <Form.Item name="give_buckets" label="赠送桶数">
                <InputNumber min={0} style={{ width: '100%' }} disabled={!(waterType === 1 || waterType === 2)} />
              </Form.Item>
              <Form.Item label="到账总桶数" extra="购买 + 赠送，自动计算">
                <Input value={waterTotalBuckets} disabled />
              </Form.Item>
              <Form.Item name="expire_days" label="水票有效期（天）">
                <InputNumber min={1} style={{ width: '100%' }} disabled={!(waterType === 1 || waterType === 2)} />
              </Form.Item>
            </div>
          </div>

          <div className="form-section">
            <div className="form-section-head">
              <h3>配送与起送</h3>
              <span className="desc">配送费与起送桶数按订单中的该商品计</span>
            </div>
            <div className="form-grid cols-3">
              <Form.Item name="delivery_fee" label="单次配送费（元）" tooltip="0 表示免配送费">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
              <Form.Item name="min_delivery_buckets" label="起送桶数" tooltip="0 表示不限制">
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
              <Form.Item name="delivery_fee_once" label="配送费收取方式" valuePropName="checked">
                <Checkbox>一单一程只收一次</Checkbox>
              </Form.Item>
            </div>
          </div>
        </div>
      ),
    },
    ...(isEditing ? [{
      key: 'specs',
      label: '规格库存',
      forceRender: true,
      children: (
        <div>
          <Alert
            style={{ marginBottom: 14 }}
            type="info"
            showIcon
            message="价格为 SKU 粒度：在此维护价格/成本/编码；库存调整请到「仓库管理」操作。"
          />
          <SkuManagement productId={Number(params.id)} />
        </div>
      ),
    }] : []),
  ];

  return (
    <div>
      <div className="form-page-bar">
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/products')}>返回</Button>
        <h2 className="bar-title">{isEditing ? '编辑产品' : '新建产品'}</h2>
        {watchStatus && STATUS_META[watchStatus] ? (
          <Tag color={STATUS_META[watchStatus].color}>{STATUS_META[watchStatus].label}</Tag>
        ) : null}
        <div className="bar-meta">
          <Button type="primary" loading={loading} onClick={() => form.submit()}>
            {isEditing ? '保存修改' : '创建产品'}
          </Button>
        </div>
      </div>

      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        onFinishFailed={onFinishFailed}
        initialValues={{
          status: 'draft',
          material_type: 'finished',
          has_specs: false,
          is_featured: false,
          min_order_quantity: 1,
          max_purchase_quantity: 0,
          params: [],
          service_tags: isEditing ? [] : DEFAULT_SERVICE_TAGS,
          water_type: 0,
          is_bucket_deposit: false,
          deposit_price: 0,
          buy_count: 0,
          give_buckets: 0,
          expire_days: 365,
          delivery_fee: 0,
          delivery_fee_once: true,
          min_delivery_buckets: 0,
          credit_amount: 0,
          allow_pickup: true,
        }}
      >
        <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
      </Form>
    </div>
  );
};

export default ProductForm;