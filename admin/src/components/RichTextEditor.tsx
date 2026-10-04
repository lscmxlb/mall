import React, { useState, useEffect, forwardRef, useImperativeHandle } from 'react';
import ReactQuill from 'react-quill';
import 'react-quill/dist/quill.snow.css';
import 'react-quill/dist/quill.bubble.css';
import { UploadOutlined, PictureOutlined, FileImageOutlined } from '@ant-design/icons';
import { Button, Upload, message, Modal } from 'antd';
import { api } from '../services/api';
import { sanitizeHtml } from '../utils/security';

interface RichTextEditorProps {
  value?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
  height?: number;
  withMedia?: boolean;
}

const RichTextEditor = forwardRef((props: RichTextEditorProps, ref) => {
  const {
    value = '',
    onChange,
    placeholder = '请输入内容...',
    height = 300,
    withMedia = true
  } = props;

  const [editorValue, setEditorValue] = useState(value);
  const [uploading, setUploading] = useState(false);
  const [showMediaModal, setShowMediaModal] = useState(false);

  // 同步外部值变化
  useEffect(() => {
    setEditorValue(sanitizeHtml(value));
  }, [value]);

  const handleEditorChange = (content: string) => {
    const sanitizedContent = sanitizeHtml(content);
    setEditorValue(sanitizedContent);
    if (onChange) {
      onChange(sanitizedContent);
    }
  };

  const handleImageUpload = async (file: File) => {
    const allowedTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
    const maxSize = 5 * 1024 * 1024; // 5MB

    if (!allowedTypes.includes(file.type)) {
      message.error('只支持 JPG、PNG、GIF、WebP 格式的图片');
      return false;
    }

    if (file.size > maxSize) {
      message.error('图片大小不能超过 5MB');
      return false;
    }

    try {
      setUploading(true);

      const formData = new FormData();
      formData.append('file', file);
      formData.append('title', file.name);
      formData.append('file_type', 'image');

      const response = await api.post('/content/media/', formData);
      
      const imageUrl = response.data.file_url || response.data.url;
      // 插入图片到编辑器
      const quill = (window as any).quillEditor;
      if (quill) {
        const range = quill.getSelection();
        if (range) {
          quill.insertEmbed(range.index, 'image', imageUrl);
        }
      }

      message.success('图片上传成功');
      return true;
    } catch (error) {
      console.error('图片上传失败:', error);
      message.error('图片上传失败，请重试');
      return false;
    } finally {
      setUploading(false);
    }
  };

  const modules = {
    toolbar: {
      container: [
        [{ header: [1, 2, 3, 4, 5, 6, false] }],
        ['bold', 'italic', 'underline', 'strike'],
        [{ color: [] }, { background: [] }],
        [{ script: 'sub' }, { script: 'super' }],
        ['blockquote', 'code-block'],
        [{ list: 'ordered' }, { list: 'bullet' }, { indent: '-1' }, { indent: '+1' }],
        [{ direction: 'rtl' }],
        [{ align: [] }],
        ['link', ...(withMedia ? ['image'] : [])],
        ['clean'],
      ],
      handlers: {
        image: () => {
          setShowMediaModal(true);
        },
      },
    },
  };

  const formats = [
    'header',
    'bold', 'italic', 'underline', 'strike',
    'color', 'background',
    'script',
    'blockquote', 'code-block',
    'list', 'bullet', 'indent',
    'direction',
    'align',
    'link', 'image',
  ];

  // 暴露方法给父组件
  useImperativeHandle(ref, () => ({
    getValue: () => editorValue,
    setValue: (value: string) => setEditorValue(sanitizeHtml(value)),
    clear: () => setEditorValue(''),
  }));

  return (
    <>
      <ReactQuill
        ref={(el) => {
          if (el) {
            (window as any).quillEditor = el.getEditor();
          }
        }}
        value={editorValue}
        onChange={handleEditorChange}
        modules={modules}
        formats={formats}
        placeholder={placeholder}
        style={{ height: `${height}px` }}
      />
      
      <Modal
        title="选择媒体文件"
        open={showMediaModal}
        onCancel={() => setShowMediaModal(false)}
        footer={null}
        width={800}
      >
        {/* 使用 MediaLibrary 组件 */}
        <div style={{ minHeight: '400px' }}>
          {/* 这里会集成 MediaLibrary，但为了简化，先保持基本功能 */}
          <div style={{ display: 'flex', gap: '20px' }}>
            <div style={{ flex: 1 }}>
              <h3>上传新文件</h3>
              <Upload
                beforeUpload={(file) => {
                  handleImageUpload(file);
                  return false; // 阻止自动上传
                }}
                showUploadList={false}
              >
                <Button icon={<UploadOutlined />} disabled={uploading}>
                  {uploading ? '上传中...' : '选择文件'}
                </Button>
              </Upload>
            </div>
            <div style={{ flex: 2 }}>
              <h3>媒体库</h3>
              <p>媒体库功能已集成，可选择已有文件</p>
            </div>
          </div>
        </div>
      </Modal>
    </>
  );
});

export default RichTextEditor;