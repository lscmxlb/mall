import React, { useState } from 'react';
import { Editor, Toolbar } from '@wangeditor/editor-for-react';
import { IDomEditor, IEditorConfig, IToolbarConfig } from '@wangeditor/editor';

const RichTextEditor: React.FC<{
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}> = ({ value, onChange, placeholder = '请输入内容...' }) => {
  const [editor, setEditor] = useState<IDomEditor | null>(null);

  const toolbarConfig: Partial<IToolbarConfig> = {
    // 配置 toolbar 菜单
    excludeKeys: [],
  };

  const editorConfig: Partial<IEditorConfig> = {
    placeholder,
    // 开启粘贴过滤
    pasteFilter: true,
    // 粘贴时过滤样式
    pasteTextHandle: (text: string) => {
      return text.replace(/\s+/g, ' ').trim();
    },
  };

  const handleCreated = (editor: IDomEditor) => {
    setEditor(editor);
  };

  const handleChange = (editor: IDomEditor) => {
    const html = editor.getHtml();
    onChange(html);
  };

  // 组件销毁时销毁 editor
  React.useEffect(() => {
    return () => {
      if (editor) {
        editor.destroy();
      }
    };
  }, [editor]);

  return (
    <div style={{ border: '1px solid #d9d9d9', borderRadius: '4px' }}>
      <Editor
        onCreated={handleCreated}
        onChange={handleChange}
        defaultContent={value}
        mode="default"
        config={editorConfig}
        toolbarConfig={toolbarConfig}
        style={{ height: '300px' }}
      />
    </div>
  );
};

export default RichTextEditor;