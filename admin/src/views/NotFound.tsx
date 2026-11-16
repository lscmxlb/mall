import React from 'react';
import { Button, Result } from 'antd';
import { withBase } from '../utils/basePath';

/**
 * 路由兜底页（BUG-008）。
 *
 * 之前路由表没有 `*`，访问未注册路径时 React Router 会抛
 * "No routes matched location ..." 原始报错，或直接白屏，既难看又暴露框架信息。
 * 现在租户侧与控制台侧各自挂一个 `*`，统一渲染这里这一页。
 */
const NotFound: React.FC = () => {
  const path = window.location.pathname;
  // 控制台侧（/platform/*）没有租户后台菜单，回控制台首页；其余回租户仪表盘。
  const inConsole = path.startsWith(withBase('/platform'));
  const home = inConsole ? withBase('/platform/dashboard') : withBase('/');

  return (
    <Result
      status="404"
      title="页面不存在"
      subTitle={
        <>
          地址 <code>{path}</code> 没有对应的功能页，可能是链接过期或拼写有误。
          常用入口：商品管理 <code>{withBase('/products')}</code>、订单管理{' '}
          <code>{withBase('/orders')}</code>、应付管理 <code>{withBase('/payables')}</code>。
        </>
      }
      extra={
        <Button type="primary" href={home}>
          返回首页
        </Button>
      }
    />
  );
};

export default NotFound;
