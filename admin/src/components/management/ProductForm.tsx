import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Select, Space, message, Checkbox, InputNumber, Alert, Divider, Image } from 'antd';
import { DollarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi, categoryApi, tagApi, uomApi } from '../../services/api';
import SkuManagement from './SkuManagement';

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
}

const ProductForm: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<any[]>([]);
  const [tags, setTags] = useState<any[]>([]);
  const [uoms, setUoms] = useState<any[]>([]);
  const [featuredImageUrl, setFeaturedImageUrl] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const hasSpecs = Form.useWatch('has_specs', form);

  // 分类与标签选项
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

  // 加载产品详情（编辑模式）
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
      });
      setFeaturedImageUrl(product.featured_image?.url || null);
    } catch (error) {
      console.error('加载产品详情失败:', error);
      message.error('加载产品详情失败');
    }
  };

  // 提交表单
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
      };
      if (values.weight !== undefined && values.weight !== null && values.weight !== '') {
        payload.weight = values.weight;
      } else {
        payload.weight = null;
      }
      if (values.featured_image) {
        payload.featured_image = values.featured_image;
      }

      if (isEditing) {
        await productApi.update(Number(params.id), payload);
        message.success('产品更新成功');
        loadProduct(Number(params.id));
      } else {
        // 无规格商品需带默认价格；多规格商品价格在 SKU 矩阵维护
        if (!values.has_specs) {
          payload.price = values.price;
        }
        const res = await productApi.create(payload);
        const newId = res.data?.id;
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

  useEffect(() => {
    fetchCategoriesAndTags();
    if (params.id) {
      setIsEditing(true);
      loadProduct(Number(params.id));
    }
  }, [params.id]);

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>{isEditing ? '编辑产品' : '新建产品'}</h2>
      </div>

      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        initialValues={{
          status: 'draft',
          material_type: 'finished',
          has_specs: false,
          is_featured: false,
          min_order_quantity: 1,
          max_purchase_quantity: 0,
        }}
      >
        {isEditing && (
          <Alert
            style={{ marginBottom: 24 }}
            type="info"
            showIcon
            message="价格为 SKU 粒度：请在页面下方「SKU 矩阵」中维护价格/成本/编码；库存调整请到「仓库管理」操作。"
          />
        )}

        {/* 基本信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="title"
            label="标题"
            rules={[{ required: true, message: '请输入产品标题' }]}
          >
            <Input placeholder="请输入产品标题" />
          </Form.Item>

          <Form.Item
            name="status"
            label="状态"
            rules={[{ required: true, message: '请选择产品状态' }]}
          >
            <Select placeholder="请选择状态">
              <Option value="draft">草稿</Option>
              <Option value="published">已发布</Option>
              <Option value="archived">已归档</Option>
            </Select>
          </Form.Item>
        </div>

        {/* 物料类型、单位与规格 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="material_type"
            label="物料类型"
            rules={[{ required: true, message: '请选择物料类型' }]}
          >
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

        {/* 价格（仅创建且无规格时）与推荐 */}
        {!isEditing && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
            {!hasSpecs && (
              <Form.Item
                name="price"
                label="价格"
                rules={[{ required: true, message: '无规格商品必须填写价格' }]}
              >
                <Input prefix={<DollarOutlined />} type="number" step="0.01" placeholder="默认 SKU 价格" />
              </Form.Item>
            )}
            <Form.Item name="is_featured" label="是否推荐" valuePropName="checked">
              <Checkbox>推荐到首页</Checkbox>
            </Form.Item>
          </div>
        )}

        {isEditing && (
          <Form.Item name="is_featured" label="是否推荐" valuePropName="checked">
            <Checkbox>推荐到首页</Checkbox>
          </Form.Item>
        )}

        {hasSpecs && !isEditing && (
          <Alert
            style={{ marginBottom: 24 }}
            type="warning"
            showIcon
            message="多规格商品：创建后将跳转到编辑页，在「SKU 矩阵」中配置各规格组合的价格与编码。"
          />
        )}

        {/* 分类和标签 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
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
        </div>

        {/* 重量、尺寸与起购限购 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 24, marginBottom: 24 }}>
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

        {/* 摘要和内容 */}
        <Form.Item name="summary" label="摘要">
          <TextArea rows={3} placeholder="请输入产品摘要" />
        </Form.Item>

        <Form.Item
          name="content"
          label="详细描述"
          rules={[{ required: true, message: '请输入产品详细描述' }]}
        >
          <TextArea rows={6} placeholder="请输入产品详细描述" />
        </Form.Item>

        {/* 特色图片（素材库 ID；暂未提供在线传图） */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="featured_image"
            label="特色图片（素材ID）"
            tooltip="填写素材库（MediaFile）ID；在线传图待素材模块接入"
          >
            <InputNumber min={1} style={{ width: '100%' }} placeholder="素材ID（可选）" />
          </Form.Item>
          {featuredImageUrl && (
            <div style={{ paddingTop: 30 }}>
              <Image src={featuredImageUrl} alt="特色图片" width={120} height={90} style={{ objectFit: 'cover', borderRadius: 4 }} />
            </div>
          )}
        </div>

        {/* 操作按钮 */}
        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={loading}>
              {isEditing ? '保存修改' : '创建产品'}
            </Button>
            <Button onClick={() => navigate('/products')}>
              返回列表
            </Button>
          </Space>
        </Form.Item>
      </Form>

      {/* 编辑模式：SKU 矩阵 */}
      {isEditing && (
        <>
          <Divider />
          <SkuManagement productId={Number(params.id)} />
        </>
      )}
    </div>
  );
};

export default ProductForm;
