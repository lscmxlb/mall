import React from 'react';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import enUS from 'antd/locale/en_US';
import { adminTheme } from './index';
import { useI18n } from '../i18n';
import '../theme/global.css';

// 全局主题注入：antd token + 中文语言包，后台所有页面共用一套视觉变量
const AppTheme: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { locale } = useI18n();
  const antdLocale = locale && !locale.toLowerCase().startsWith('zh') ? enUS : zhCN;

  return (
    <ConfigProvider theme={adminTheme} locale={antdLocale} componentSize="middle">
      {children}
    </ConfigProvider>
  );
};

export default AppTheme;
