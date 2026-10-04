import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Button, Modal, message, Spin, Empty, Image, Space, Input, Select } from 'antd';
import { UploadOutlined, DeleteOutlined, SearchOutlined, FolderOutlined, PictureOutlined } from '@ant-design/icons';
import { mediaApi } from '../services/api';
import ImageUpload from './ImageUpload';

const { Search } = Input;
const { Option } = Select;

interface MediaItem {
  id: number;
  file: string;
  title: string;
  file_type: string;
  created_at: string;
  size: number;
}

const MediaLibrary: React.FC<{ onSelect?: (url: string) => void; onClose?: () => void }> = ({ onSelect, onClose }) => {
  const [mediaItems, setMediaItems] = useState<MediaItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [fileTypeFilter, setFileTypeFilter] = useState('all');
  const [selectedMedia, setSelectedMedia] = useState<MediaItem | null>(null);
  const [showUploadModal, setShowUploadModal] = useState(false);

  useEffect(() => {
    fetchMedia();
  }, []);

  const fetchMedia = async () => {
    try {
      setLoading(true);
      const response = await mediaApi.list();
      setMediaItems(response.data.results || response.data);
    } catch (error) {
      message.error('获取媒体文件失败');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (mediaId: number) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除这个媒体文件吗？此操作不可恢复！',
      onOk: async () => {
        try {
          await mediaApi.delete(mediaId);
          message.success('媒体文件删除成功');
          fetchMedia();
        } catch (error) {
          message.error('删除媒体文件失败');
        }
      },
    });
  };

  const handleSelect = (media: MediaItem) => {
    if (onSelect) {
      onSelect(media.file);
    }
    if (onClose) {
      onClose();
    }
  };

  const filteredMedia = mediaItems.filter(item => {
    const matchesSearch = !searchText || 
      item.title.toLowerCase().includes(searchText.toLowerCase()) ||
      item.file.toLowerCase().includes(searchText.toLowerCase());
    
    const matchesType = fileTypeFilter === 'all' || item.file_type === fileTypeFilter;
    
    return matchesSearch && matchesType;
  });

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return bytes + ' B';
    else if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    else return (bytes / 1048576).toFixed(1) + ' MB';
  };

  return (
    <div style={{ padding: '16px' }}>
      <div style={{ marginBottom: 16, display: 'flex', gap: 12, flexWrap: 'wrap' }}>
        <Search
          placeholder="搜索媒体文件"
          allowClear
          onChange={(e) => setSearchText(e.target.value)}
          style={{ width: 200 }}
          suffix={<SearchOutlined />}
        />
        <Select
          value={fileTypeFilter}
          onChange={(value) => setFileTypeFilter(value)}
          style={{ width: 120 }}
        >
          <Option value="all">全部类型</Option>
          <Option value="image">图片</Option>
          <Option value="video">视频</Option>
          <Option value="document">文档</Option>
        </Select>
        <Button 
          icon={<UploadOutlined />} 
          type="primary"
          onClick={() => setShowUploadModal(true)}
        >
          上传文件
        </Button>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '40px' }}>
          <Spin size="large" />
        </div>
      ) : filteredMedia.length === 0 ? (
        <Empty 
          description="暂无媒体文件"
          image={<FolderOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />}
        />
      ) : (
        <Row gutter={[16, 16]}>
          {filteredMedia.map(item => (
            <Col key={item.id} xs={24} sm={12} md={8} lg={6}>
              <Card
                hoverable
                cover={
                  item.file_type === 'image' ? (
                    <Image 
                      src={item.file} 
                      alt={item.title}
                      preview={false}
                      style={{ height: 150, objectFit: 'cover' }}
                    />
                  ) : (
                    <div style={{ 
                      height: 150, 
                      display: 'flex', 
                      alignItems: 'center', 
                      justifyContent: 'center',
                      backgroundColor: '#f5f5f5'
                    }}>
                      <PictureOutlined style={{ fontSize: 48, color: '#999' }} />
                    </div>
                  )
                }
                actions={[
                  <Button 
                    key="select" 
                    type="link" 
                    size="small"
                    onClick={() => handleSelect(item)}
                  >
                    选择
                  </Button>,
                  <Button 
                    key="delete" 
                    type="text" 
                    danger 
                    size="small"
                    icon={<DeleteOutlined />}
                    onClick={() => handleDelete(item.id)}
                  />
                ]}
              >
                <Card.Meta 
                  title={item.title}
                  description={
                    <Space size="small">
                      <span>{formatFileSize(item.size)}</span>
                      <span>{new Date(item.created_at).toLocaleDateString()}</span>
                    </Space>
                  }
                />
              </Card>
            </Col>
          ))}
        </Row>
      )}

      <Modal
        title="上传新文件"
        open={showUploadModal}
        onCancel={() => setShowUploadModal(false)}
        footer={null}
        width={600}
      >
        <ImageUpload 
          multiple={true}
          onChange={(url) => {
            message.success('文件上传成功');
            fetchMedia();
          }}
        />
      </Modal>
    </div>
  );
};

export default MediaLibrary;