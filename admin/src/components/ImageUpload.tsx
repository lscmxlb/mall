import React, { useState, useCallback } from 'react';
import { Upload, Button, Progress, message, Modal } from 'antd';
import { UploadOutlined, PictureOutlined } from '@ant-design/icons';
import type { RcFile, UploadProps } from 'antd/es/upload/interface';
import { getCsrfToken } from '../utils/csrf';

interface ImageUploadProps {
  value?: string;
  onChange?: (url: string) => void;
  multiple?: boolean;
  accept?: string;
  maxSize?: number; // in MB
}

const ImageUpload: React.FC<ImageUploadProps> = ({
  value,
  onChange,
  multiple = false,
  accept = 'image/*',
  maxSize = 5 // 5MB default
}) => {
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [previewVisible, setPreviewVisible] = useState(false);
  const [previewImage, setPreviewImage] = useState('');

  const handleBeforeUpload = (file: RcFile) => {
    const isLtMaxSize = file.size / 1024 / 1024 < maxSize;
    if (!isLtMaxSize) {
      message.error(`文件大小不能超过 ${maxSize}MB!`);
      return false;
    }
    
    const isValidType = accept === 'image/*' 
      ? file.type.startsWith('image/')
      : accept.split(',').some(type => file.type === type.trim());
      
    if (!isValidType) {
      message.error('文件类型不支持!');
      return false;
    }
    
    return true;
  };

  const handleUploadChange: UploadProps['onChange'] = async (info) => {
    if (info.file.status === 'uploading') {
      setUploading(true);
    }
    
    if (info.file.status === 'done') {
      setUploading(false);
      setProgress(0);
      // In real implementation, this would be the actual uploaded URL
      // For now, we'll use a mock response
      if (onChange) {
        onChange(info.file.response?.url || info.file.url);
      }
      message.success(`${info.file.name} 上传成功`);
    } else if (info.file.status === 'error') {
      setUploading(false);
      setProgress(0);
      message.error(`${info.file.name} 上传失败`);
    }
  };

  const customRequest = async ({ file, onSuccess, onError, onProgress }: any) => {
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', '/api/content/media/');
      
      // Add CSRF token
      const csrfToken = getCsrfToken();
      if (csrfToken) {
        xhr.setRequestHeader('X-CSRFToken', csrfToken);
      }
      
      // Add auth token
      const token = localStorage.getItem('token');
      if (token) {
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
      }
      
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          const percentComplete = (event.loaded / event.total) * 100;
          setProgress(percentComplete);
          onProgress({ percent: percentComplete });
        }
      };
      
      xhr.onload = () => {
        if (xhr.status === 200 || xhr.status === 201) {
          const response = JSON.parse(xhr.responseText);
          onSuccess(response, xhr);
        } else {
          onError(new Error('Upload failed'));
        }
      };
      
      xhr.onerror = () => {
        onError(new Error('Upload failed'));
      };
      
      xhr.send(formData);
    } catch (error) {
      onError(error);
    }
  };

  const handlePreview = (file: any) => {
    if (!file.url && !file.preview) {
      file.preview = URL.createObjectURL(file.originFileObj);
    }
    setPreviewImage(file.url || file.preview);
    setPreviewVisible(true);
  };

  const handleCancelPreview = () => {
    setPreviewVisible(false);
  };

  const uploadButton = (
    <div>
      <UploadOutlined />
      <div style={{ marginTop: 8 }}>上传图片</div>
    </div>
  );

  return (
    <div>
      <Upload
        name="file"
        listType="picture-card"
        className="image-uploader"
        showUploadList={false}
        multiple={multiple}
        accept={accept}
        beforeUpload={handleBeforeUpload}
        onChange={handleUploadChange}
        customRequest={customRequest}
        disabled={uploading}
      >
        {value ? (
          <img src={value} alt="avatar" style={{ width: '100%' }} />
        ) : (
          uploadButton
        )}
      </Upload>
      
      {uploading && (
        <div style={{ marginTop: 16 }}>
          <Progress percent={progress} />
        </div>
      )}
      
      <Modal
        open={previewVisible}
        footer={null}
        onCancel={handleCancelPreview}
      >
        <img alt="example" style={{ width: '100%' }} src={previewImage} />
      </Modal>
    </div>
  );
};

export default ImageUpload;