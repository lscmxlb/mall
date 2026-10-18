import React, { useState } from 'react';
import { Button, ColorPicker, Input, Space, Upload, message } from 'antd';
import { DeleteOutlined, UploadOutlined } from '@ant-design/icons';
import { productApi } from '../../services/api';
import { assetUrl } from './utils';

interface ImageFieldProps {
  value?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
}

export const ImageField: React.FC<ImageFieldProps> = ({ value, onChange, placeholder }) => {
  const [uploading, setUploading] = useState(false);

  const handleUpload = async (options: any) => {
    const file = options.file as File;
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', file.name);
    formData.append('file_type', 'image');
    setUploading(true);
    try {
      const res = await productApi.uploadMedia(formData);
      const url = res.data?.url;
      if (!url) throw new Error('上传结果缺少图片地址');
      onChange?.(url);
      message.success('上传成功');
      options.onSuccess?.(res.data);
    } catch (err: any) {
      message.error(err?.message || '上传失败');
      options.onError?.(err);
    } finally {
      setUploading(false);
    }
  };

  return (
    <Space direction="vertical" style={{ width: '100%' }} size={6}>
      {value && (
        <div style={{ position: 'relative', width: '100%' }}>
          <img
            src={assetUrl(value)}
            alt=""
            style={{
              width: '100%',
              height: 72,
              objectFit: 'cover',
              borderRadius: 6,
              border: '1px solid #eee',
              display: 'block',
            }}
          />
          <Button
            size="small"
            danger
            icon={<DeleteOutlined />}
            style={{ position: 'absolute', top: 4, right: 4 }}
            onClick={() => onChange?.('')}
          />
        </div>
      )}
      <Input
        size="small"
        value={value}
        placeholder={placeholder || '图片地址，或点击上传'}
        onChange={(e) => onChange?.(e.target.value)}
      />
      <Upload accept="image/*" showUploadList={false} customRequest={handleUpload}>
        <Button size="small" icon={<UploadOutlined />} loading={uploading}>
          上传图片
        </Button>
      </Upload>
    </Space>
  );
};

interface ColorFieldProps {
  value?: string;
  onChange?: (value: string) => void;
}

export const ColorField: React.FC<ColorFieldProps> = ({ value, onChange }) => (
  <Space.Compact style={{ width: '100%' }}>
    <ColorPicker
      value={value || '#ffffff'}
      onChange={(color: any) => onChange?.(color.toHexString())}
      onClear={() => onChange?.('')}
      allowClear
    />
    <Input
      size="small"
      value={value}
      placeholder="留空使用默认"
      onChange={(e) => onChange?.(e.target.value)}
    />
  </Space.Compact>
);
