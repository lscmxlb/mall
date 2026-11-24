import React, { useMemo } from 'react';

export interface ProductParam {
  name: string;
  value: string;
}

interface ProductPreviewProps {
  title?: string;
  price?: string;
  summary?: string;
  content?: string;
  params?: ProductParam[];
  serviceTags?: string[];
  imageUrl?: string;
}

const PHONE_WIDTH = 375;

// 编辑态预览不信任富文本内容：去掉脚本、样式块与事件属性
function stripUnsafe(html: string): string {
  if (!html) return '';
  const doc = new DOMParser().parseFromString(html, 'text/html');
  doc.querySelectorAll('script,style,iframe,object,embed').forEach((el) => el.remove());
  doc.querySelectorAll('*').forEach((el) => {
    Array.from(el.attributes).forEach((attr) => {
      const name = attr.name.toLowerCase();
      if (name.startsWith('on')) el.removeAttribute(attr.name);
      if ((name === 'href' || name === 'src') && /^\s*javascript:/i.test(attr.value)) {
        el.removeAttribute(attr.name);
      }
    });
  });
  return doc.body.innerHTML;
}

const ProductPreview: React.FC<ProductPreviewProps> = ({
  title,
  price,
  summary,
  content,
  params = [],
  serviceTags = [],
  imageUrl,
}) => {
  const safeContent = useMemo(() => stripUnsafe(content || ''), [content]);
  const visibleParams = params.filter((p) => p.name?.trim());
  const visibleTags = serviceTags.filter((t) => t?.trim());

  return (
    <div
      style={{
        width: PHONE_WIDTH,
        border: '8px solid #222',
        borderRadius: 28,
        background: '#f5f5f5',
        overflow: 'hidden',
        boxShadow: '0 6px 24px rgba(0,0,0,0.12)',
      }}
    >
      <div style={{ height: 24, background: '#222', color: '#fff', fontSize: 11, textAlign: 'center', lineHeight: '24px' }}>
        手机预览
      </div>
      <div style={{ height: 560, overflowY: 'auto', background: '#f5f5f5' }}>
        <div style={{ height: 240, background: '#e8e8e8', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          {imageUrl ? (
            <img src={imageUrl} alt="主图" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
          ) : (
            <span style={{ color: '#bbb', fontSize: 13 }}>商品主图</span>
          )}
        </div>

        <div style={{ margin: '8px 8px 0', padding: 12, background: '#fff', borderRadius: 8 }}>
          <div style={{ color: '#ff5000', fontSize: 22, fontWeight: 700 }}>¥{price || '0.00'}</div>
          <div style={{ marginTop: 8, fontSize: 15, fontWeight: 600, color: '#333', lineHeight: '22px' }}>
            {title || '商品标题'}
          </div>
          {summary ? (
            <div style={{ marginTop: 6, fontSize: 12, color: '#999', lineHeight: '18px' }}>{summary}</div>
          ) : null}
        </div>

        {visibleTags.length ? (
          <div style={{ margin: '8px 8px 0', padding: '10px 12px', background: '#fff', borderRadius: 8, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {visibleTags.map((tag, index) => (
              <span
                key={`${tag}-${index}`}
                style={{
                  fontSize: 11,
                  color: '#ff5000',
                  border: '1px solid #ffd3bd',
                  background: '#fff7f3',
                  borderRadius: 10,
                  padding: '1px 8px',
                }}
              >
                {tag}
              </span>
            ))}
          </div>
        ) : null}

        {visibleParams.length ? (
          <div style={{ margin: '8px 8px 0', padding: '10px 12px', background: '#fff', borderRadius: 8 }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: '#333', marginBottom: 8 }}>商品参数</div>
            {visibleParams.map((p, index) => (
              <div
                key={`${p.name}-${index}`}
                style={{
                  display: 'flex',
                  fontSize: 12,
                  lineHeight: '20px',
                  borderBottom: index === visibleParams.length - 1 ? 'none' : '1px solid #f5f5f5',
                }}
              >
                <span style={{ width: 90, color: '#999', flexShrink: 0 }}>{p.name}</span>
                <span style={{ color: '#333', wordBreak: 'break-all' }}>{p.value || '-'}</span>
              </div>
            ))}
          </div>
        ) : null}

        <div style={{ margin: '8px 8px 16px', padding: '10px 12px', background: '#fff', borderRadius: 8 }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: '#333', marginBottom: 8 }}>商品详情</div>
          {safeContent ? (
            <div
              style={{ fontSize: 13, lineHeight: '21px', color: '#666', wordBreak: 'break-word' }}
              dangerouslySetInnerHTML={{ __html: safeContent }}
            />
          ) : (
            <div style={{ fontSize: 12, color: '#bbb' }}>暂无详情内容</div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProductPreview;