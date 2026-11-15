import { useEffect, useState } from 'react';
import { Result, Spin } from 'antd';
import { rbacApi } from '../../services/rbacApi';
import { getPermissionKeys, setPermissionKeys, RBAC_MENU_CACHE } from '../../utils/permissions';
import { withBase } from '../../utils/basePath';

// 入驻商工作台路由守卫（P4-5）：需持有 merchant:* 权限键；权限键未初始化时先拉菜单树
const MerchantRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [keys, setKeys] = useState<string[] | null>(() => getPermissionKeys());

  useEffect(() => {
    if (keys !== null) return;
    let cancelled = false;
    rbacApi.fetchMyMenuTree()
      .then((payload) => {
        if (cancelled) return;
        setPermissionKeys(payload.permission_keys || []);
        localStorage.setItem(RBAC_MENU_CACHE, JSON.stringify(payload));
        setKeys(payload.permission_keys || []);
      })
      .catch(() => {
        if (!cancelled) setKeys([]);
      });
    return () => { cancelled = true; };
  }, [keys]);

  if (keys === null) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!keys.some((k) => k.startsWith('merchant:'))) {
    return (
      <Result
        status="403"
        title="403"
        subTitle="当前账号无入驻商工作台权限"
        extra={<a href={withBase('/')} onClick={(e) => { e.preventDefault(); window.location.href = withBase('/'); }}>返回首页</a>}
      />
    );
  }
  return <>{children}</>;
};

export default MerchantRoute;
