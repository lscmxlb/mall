import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';

const root = ReactDOM.createRoot(document.getElementById('root')!);
root.render(
  React.createElement('div', { style: { background: '#ffffcc', padding: '40px', textAlign: 'center', fontSize: '24px', color: 'red' } },
    'H5 React 加载成功！',
    React.createElement('br'),
    React.createElement('span', { style: { fontSize: '16px', color: '#333' } },
      '如果看到黄色背景和红色文字，说明 React 正常工作'
    )
  )
);
console.log('[H5] React mounted successfully');
