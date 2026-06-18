import React, { useState, useEffect } from 'react';
import { Table, Button, Input, InputNumber, Form, message, Tag, Space, Collapse, Modal } from 'antd';
import { PlusOutlined, SaveOutlined } from '@ant-design/icons';
import { skuApi } from '../../services/api';

const { Panel } = Collapse;

interface SpecType {
  id: number;
  name: string;
  sort_order: number;
  values?: SpecValue[];
}

interface SpecValue {
  id: number;
  name: string;
  sort_order: number;
}

interface SkuData {
  id?: number;
  specs: string[];
  spec_value_ids: number[];
  price: string;
  original_price?: string;
  inventory: number;
  weight?: string;
  coding: string;
  barcode: string;
}

interface SkuManagementProps {
  productId: number;
}

const SkuManagement: React.FC<SkuManagementProps> = ({ productId }) => {
  const [specTypes, setSpecTypes] = useState<SpecType[]>([]);
  const [skus, setSkus] = useState<SkuData[]>([]);
  const [loading, setLoading] = useState(false);
  const [newSpecName, setNewSpecName] = useState('');

  const fetchSpecTypes = async () => {
    try {
      const res: any = await skuApi.getSpecTypes(productId);
      // Fetch values for each spec type
      const typesWithValues = await Promise.all(
        (res.data || []).map(async (st: SpecType) => {
          try {
            const vr: any = await skuApi.getSpecValues(st.id);
            return { ...st, values: vr.data || [] };
          } catch {
            return { ...st, values: [] };
          }
        })
      );
      setSpecTypes(typesWithValues);
    } catch {
      // 静默失败，规格可能还未创建
    }
  };

  const fetchSkus = async () => {
    setLoading(true);
    try {
      const res: any = await skuApi.getSkus(productId);
      setSkus((res.data || []).map((sku: any) => ({
        ...sku,
        price: sku.price || '0',
        original_price: sku.original_price || '',
        inventory: sku.inventory || 0,
        weight: sku.weight || '',
        coding: sku.coding || '',
        barcode: sku.barcode || '',
      })));
    } catch {
      // 静默失败
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSpecTypes();
    fetchSkus();
  }, [productId]);

  const handleAddSpecType = async () => {
    if (!newSpecName.trim()) return;
    try {
      await skuApi.addSpecType(productId, { name: newSpecName, sort_order: specTypes.length });
      setNewSpecName('');
      fetchSpecTypes();
      message.success('规格类型已添加');
    } catch {
      message.error('添加失败');
    }
  };

  const handleAddSpecValue = async (specTypeId: number) => {
    Modal.confirm({
      title: '添加规格值',
      content: (
        <Form.Item label="规格值名称">
          <Input id="spec-value-name" placeholder="如：红色、XL" />
        </Form.Item>
      ),
      onOk: async () => {
        const input = document.getElementById('spec-value-name') as HTMLInputElement;
        if (!input?.value.trim()) return;
        try {
          await skuApi.addSpecValue(specTypeId, { name: input.value.trim(), sort_order: 0 });
          fetchSpecTypes();
          message.success('规格值已添加');
        } catch {
          message.error('添加失败');
        }
      },
    });
  };

  // Generate SKU matrix from spec combinations
  const generateSkuMatrix = () => {
    if (specTypes.length === 0) return [];

    const allValues: { id: number; name: string }[][] = specTypes.map((st) => st.values || []);

    // Cartesian product
    const combinations: { ids: number[]; names: string[] }[] = [];
    const generate = (index: number, current: { ids: number[]; names: string[] }) => {
      if (index === allValues.length) {
        combinations.push(current);
        return;
      }
      if (allValues[index].length === 0) return;
      for (const val of allValues[index]) {
        generate(index + 1, {
          ids: [...current.ids, val.id],
          names: [...current.names, val.name],
        });
      }
    };
    generate(0, { ids: [], names: [] });

    return combinations.map((c) => ({
      specs: c.names,
      spec_value_ids: c.ids,
      price: '0',
      original_price: '',
      inventory: 0,
      weight: '',
      coding: '',
      barcode: '',
    }));
  };

  const handleBulkSave = async () => {
    setLoading(true);
    try {
      const results = [];
      for (const sku of skus) {
        results.push(await skuApi.saveSku(productId, sku));
      }
      message.success(`成功保存 ${results.length} 个SKU`);
      fetchSkus();
    } catch {
      message.error('批量保存失败');
    } finally {
      setLoading(false);
    }
  };

  const updateSku = (index: number, field: string, value: any) => {
    const newSkus = [...skus];
    newSkus[index] = { ...newSkus[index], [field]: value };
    setSkus(newSkus);
  };

  const matrixSkus = skus.length === 0 && specTypes.length > 0 ? generateSkuMatrix() : skus;

  const columns = [
    { title: '规格组合', render: (__: any, _r: any, index: number) => (matrixSkus[index]?.specs.join(' / ') || '') },
    {
      title: '价格',
      render: (__: any, _r: any, index: number) => (
        <InputNumber
          min={0}
          precision={2}
          size="small"
          value={parseFloat(matrixSkus[index]?.price) || 0}
          onChange={(v) => updateSku(index, 'price', v?.toString() || '0')}
        />
      ),
    },
    {
      title: '原价',
      render: (__: any, _r: any, index: number) => (
        <InputNumber
          min={0}
          precision={2}
          size="small"
          value={matrixSkus[index]?.original_price ? parseFloat(matrixSkus[index].original_price) || undefined : undefined}
          onChange={(v) => updateSku(index, 'original_price', v ? v.toString() : '')}
        />
      ),
    },
    {
      title: '库存',
      render: (__: any, _r: any, index: number) => (
        <InputNumber
          min={0}
          size="small"
          value={matrixSkus[index]?.inventory || 0}
          onChange={(v) => updateSku(index, 'inventory', v || 0)}
        />
      ),
    },
    {
      title: 'SKU编码',
      render: (__: any, _r: any, index: number) => (
        <Input size="small" value={matrixSkus[index]?.coding || ''} onChange={(e) => updateSku(index, 'coding', e.target.value)} />
      ),
    },
    {
      title: '条形码',
      render: (__: any, _r: any, index: number) => (
        <Input size="small" value={matrixSkus[index]?.barcode || ''} onChange={(e) => updateSku(index, 'barcode', e.target.value)} />
      ),
    },
  ];

  return (
    <Collapse defaultActiveKey={['specs']}>
      <Panel header="规格管理" key="specs">
        <Space style={{ marginBottom: 12 }}>
          <Input
            placeholder="规格类型名称（如颜色、尺码）"
            value={newSpecName}
            onChange={(e) => setNewSpecName(e.target.value)}
            onPressEnter={handleAddSpecType}
            style={{ width: 200 }}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleAddSpecType}>
            添加规格类型
          </Button>
        </Space>

        {specTypes.map((st) => (
          <div key={st.id} style={{ marginBottom: 8 }}>
            <Tag color="blue">{st.name}</Tag>
            {(st.values || []).map((v) => (
              <Tag key={v.id} style={{ margin: '4px 4px 4px 0' }}>{v.name}</Tag>
            ))}
            <Button
              type="dashed"
              size="small"
              icon={<PlusOutlined />}
              onClick={() => handleAddSpecValue(st.id)}
              style={{ marginLeft: 4 }}
            >
              添加值
            </Button>
          </div>
        ))}
      </Panel>

      <Panel header={`SKU矩阵 (${matrixSkus.length} 个SKU)`} key="matrix">
        {matrixSkus.length > 0 ? (
          <>
            <Table
              rowKey={(_, index) => index?.toString() || ''}
              columns={columns}
              dataSource={matrixSkus}
              loading={loading}
              size="small"
              pagination={false}
            />
            <Button
              type="primary"
              icon={<SaveOutlined />}
              onClick={handleBulkSave}
              loading={loading}
              style={{ marginTop: 12 }}
            >
              批量保存
            </Button>
          </>
        ) : (
          <p style={{ color: '#999' }}>请先添加规格类型和规格值</p>
        )}
      </Panel>
    </Collapse>
  );
};

export default SkuManagement;
