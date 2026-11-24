import React, { useEffect, useMemo, useState } from 'react';
import '@wangeditor/editor/dist/css/style.css';
import { Editor, Toolbar } from '@wangeditor/editor-for-react';
import type { IDomEditor, IEditorConfig, IToolbarConfig } from '@wangeditor/editor';
import { message } from 'antd';
import { productApi } from '../../../services/api';

interface RichTextEditorProps {
  value?: string;
  onChange?: (html: string) => void;
  placeholder?: string;
  height?: number;
}

const TOOLBAR_KEYS = [
  'headerSelect',
  'bold',
  'italic',
  'underline',
  'through',
  'color',
  'bgColor',
  'fontSize',
  '|',
  'bulletedList',
  'numberedList',
  'justifyLeft',
  'justifyCenter',
  'justifyRight',
  '|',
  'insertLink',
  'uploadImage',
  'divider',
  '|',
  'undo',
  'redo',
  'clearStyle',
];

const RichTextEditor: React.FC<RichTextEditorProps> = ({
  value,
  onChange,
  placeholder = '请输入商品详情，可插入图片',
  height = 520,
}) => {
  const [editor, setEditor] = useState<IDomEditor | null>(null);

  useEffect(() => {
    return () => {
      editor?.destroy();
    };
  }, [editor]);

  const toolbarConfig: Partial<IToolbarConfig> = useMemo(
    () => ({ toolbarKeys: TOOLBAR_KEYS }),
    [],
  );

  const editorConfig: Partial<IEditorConfig> = useMemo(
    () => ({
      placeholder,
      MENU_CONF: {
        uploadImage: {
          async customUpload(
            file: File,
            insertFn: (url: string, alt: string, href: string) => void,
          ) {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('title', file.name);
            formData.append('file_type', 'image');
            try {
              const res = await productApi.uploadMedia(formData);
              const media = res.data;
              insertFn(media.absolute_url || media.url, file.name, '');
            } catch (err: any) {
              message.error(err?.message || '图片上传失败');
            }
          },
        },
      },
    }),
    [placeholder],
  );

  return (
    <div style={{ border: '1px solid #d9d9d9', borderRadius: 6, overflow: 'hidden' }}>
      <Toolbar
        editor={editor}
        defaultConfig={toolbarConfig}
        mode="default"
        style={{ borderBottom: '1px solid #f0f0f0' }}
      />
      <Editor
        defaultConfig={editorConfig}
        value={value || ''}
        onCreated={setEditor}
        onChange={(ed) => onChange?.(ed.getHtml())}
        mode="default"
        style={{ height, overflowY: 'hidden' }}
      />
    </div>
  );
};

export default RichTextEditor;