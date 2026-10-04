import React, { useEffect } from 'react';
import { Menu, Badge } from 'antd';
import { HomeOutlined, UserOutlined, TeamOutlined, AuditOutlined, FileTextOutlined, ShoppingOutlined, ShopOutlined, AppstoreOutlined, ToolOutlined, SettingOutlined, DatabaseOutlined, ClockCircleOutlined, DollarOutlined, MessageOutlined, BarChartOutlined, ShoppingCartOutlined, SwapOutlined, StarOutlined, CloudServerOutlined, CarOutlined, NotificationOutlined, FileOutlined, GoldOutlined, PictureOutlined, BranchesOutlined, EnvironmentOutlined, BellOutlined, LayoutOutlined, FormOutlined, ThunderboltOutlined, TranslationOutlined, MobileOutlined, FolderOutlined, MoneyCollectOutlined, LinkOutlined, SearchOutlined, SafetyOutlined, RiseOutlined, WarningOutlined, CalculatorOutlined } from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';
import { hasPermission } from '../../utils/permissions';
import { checkSessionExpiry } from '../../utils/sessionManager';

const AppSidebar: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();

  // 检查会话是否过期
  useEffect(() => {
    if (checkSessionExpiry()) {
      navigate('/login');
    }
  }, [navigate]);

  // 定义菜单项及其所需权限
  const menuItems = [
    {
      key: '/',
      icon: <HomeOutlined />,
      label: '仪表盘',
      onClick: () => navigate('/'),
      permission: 'view_dashboard'
    },
    {
      key: '/users',
      icon: <UserOutlined />,
      label: '用户管理',
      onClick: () => navigate('/users'),
      permission: 'view_users'
    },
    {
      key: '/admin/users',
      icon: <TeamOutlined />,
      label: '管理员管理',
      onClick: () => navigate('/admin/users'),
      permission: 'view_users'
    },
    {
      key: '/roles',
      icon: <TeamOutlined />,
      label: '角色管理',
      onClick: () => navigate('/roles'),
      permission: 'view_roles'
    },
    {
      key: '/articles',
      icon: <FileTextOutlined />,
      label: '文章管理',
      onClick: () => navigate('/articles'),
      permission: 'view_articles'
    },
    {
      key: 'product-menu',
      icon: <ShoppingOutlined />,
      label: '产品管理',
      permission: 'view_products',
      children: [
        { key: '/products', label: '产品列表', onClick: () => navigate('/products') },
        { key: '/categories', label: '商品分类', onClick: () => navigate('/categories') },
        { key: '/specs', label: '商品规格', onClick: () => navigate('/specs') },
        { key: '/brands', label: '品牌管理', onClick: () => navigate('/brands') },
      ],
    },
    {
      key: '/cart',
      icon: <ShoppingCartOutlined />,
      label: '购物车',
      onClick: () => navigate('/cart'),
      permission: 'view_orders'
    },
    {
      key: '/orders',
      icon: <ShopOutlined />,
      label: '订单管理',
      onClick: () => navigate('/orders'),
      permission: 'view_orders'
    },
    {
      key: '/aftersales',
      icon: <SwapOutlined />,
      label: '售后管理',
      onClick: () => navigate('/aftersales'),
      permission: 'view_orders'
    },
    {
      key: 'merchants',
      icon: <AppstoreOutlined />,
      label: '商户管理',
      permission: 'view_merchants',
      children: [
        { key: '/merchants', label: '商户列表', onClick: () => navigate('/merchants') },
        { key: '/merchants/applications', label: '入驻申请', onClick: () => navigate('/merchants/applications') },
      ],
    },
    {
      key: 'settlement',
      icon: <DollarOutlined />,
      label: '财务管理',
      permission: 'view_settlement',
      children: [
        { key: '/settlement', label: '结算单', onClick: () => navigate('/settlement') },
        { key: '/settlement/transactions', label: '交易流水', onClick: () => navigate('/settlement/transactions') },
        { key: '/settlement/commission-rules', label: '抽佣规则', onClick: () => navigate('/settlement/commission-rules') },
      ],
    },
    {
      key: '/reviews',
      icon: <MessageOutlined />,
      label: '评价管理',
      onClick: () => navigate('/reviews'),
      permission: 'view_reviews'
    },
    {
      key: 'merchant-dashboard',
      icon: <BarChartOutlined />,
      label: '商户看板',
      permission: 'view_merchant_dashboard',
      children: [
        { key: '/merchant-dashboard/1', label: '商户看板', onClick: () => navigate('/merchant-dashboard/1') },
      ],
    },
    {
      key: '/audit-logs',
      icon: <AuditOutlined />,
      label: '操作日志',
      onClick: () => navigate('/audit-logs'),
      permission: 'view_audit_logs'
    },
    {
      key: '/batch/operations',
      icon: <FileTextOutlined />,
      label: '批量操作',
      onClick: () => navigate('/batch/operations'),
      permission: 'view_batch_operations'
    },
    {
      key: '/system/configs',
      icon: <SettingOutlined />,
      label: '系统配置',
      onClick: () => navigate('/system/configs'),
      permission: 'view_system_configs'
    },
    {
      key: '/cache/entries',
      icon: <DatabaseOutlined />,
      label: '缓存管理',
      onClick: () => navigate('/cache/entries'),
      permission: 'view_cache_entries'
    },
    {
      key: '/tools/tasks',
      icon: <ClockCircleOutlined />,
      label: '定时任务',
      onClick: () => navigate('/tools/tasks'),
      permission: 'view_scheduled_tasks'
    },
    {
      key: 'product-management',
      icon: <AppstoreOutlined />,
      label: '运营管理',
      permission: 'view_products',
      children: [
        { key: '/warehouses', label: '仓库管理', onClick: () => navigate('/warehouses') },
        { key: '/express', label: '快递公司', onClick: () => navigate('/express') },
        { key: '/templates', label: '模板管理', onClick: () => navigate('/templates') },
        { key: '/config', label: '全局配置', onClick: () => navigate('/config') },
        { key: '/inventory-logs', label: '库存日志', onClick: () => navigate('/inventory-logs') },
        { key: '/pay-requests', label: '支付日志', onClick: () => navigate('/pay-requests') },
        { key: '/notifications', label: '通知日志', onClick: () => navigate('/notifications') },
      ],
    },
    {
      key: '/user-center',
      icon: <UserOutlined />,
      label: '个人中心',
      onClick: () => navigate('/user-center'),
      permission: 'view_users'
    },
    {
      key: '/favors',
      icon: <StarOutlined />,
      label: '我的收藏',
      onClick: () => navigate('/favors'),
      permission: 'view_products'
    },
    {
      key: 'marketing',
      icon: <PictureOutlined />,
      label: '营销展示',
      permission: 'view_products',
      children: [
        { key: '/slides', label: '轮播图管理', onClick: () => navigate('/slides') },
        { key: '/navigation', label: '导航菜单', onClick: () => navigate('/navigation') },
      ],
    },
    {
      key: '/messages',
      icon: <BellOutlined />,
      label: '消息中心',
      onClick: () => navigate('/messages'),
      permission: 'view_users'
    },
    {
      key: '/stores',
      icon: <EnvironmentOutlined />,
      label: '门店管理',
      onClick: () => navigate('/stores'),
      permission: 'view_products'
    },
    {
      key: '/trace-sources',
      icon: <BranchesOutlined />,
      label: '订单溯源',
      onClick: () => navigate('/trace-sources'),
      permission: 'view_orders'
    },
    // P3 menu items
    {
      key: 'p3-tools',
      icon: <ToolOutlined />,
      label: '高级工具',
      permission: 'view_system_configs',
      children: [
        { key: '/diy-pages', label: 'DIY页面', onClick: () => navigate('/diy-pages') },
        { key: '/form-designer', label: '表单设计器', onClick: () => navigate('/form-designer') },
        { key: '/plugin-market', label: '插件市场', onClick: () => navigate('/plugin-market') },
        { key: '/languages', label: '多语言', onClick: () => navigate('/languages') },
        { key: '/app-nav', label: 'APP导航', onClick: () => navigate('/app-nav') },
      ],
    },
    // P4 menu items
    {
      key: 'p4-commerce',
      icon: <MoneyCollectOutlined />,
      label: '电商增强',
      permission: 'view_system_configs',
      children: [
        { key: '/coupons', label: '优惠券', onClick: () => navigate('/coupons') },
        { key: '/screening-prices', label: '价格筛选', onClick: () => navigate('/screening-prices') },
        { key: '/links', label: '友情链接', onClick: () => navigate('/links') },
        { key: '/seo', label: 'SEO设置', onClick: () => navigate('/seo') },
      ],
    },
    // P5 menu items
    {
      key: 'p5-advanced',
      icon: <RiseOutlined />,
      label: '高级功能',
      permission: 'view_system_configs',
      children: [
        { key: '/stats', label: '数据统计', onClick: () => navigate('/stats') },
        { key: '/product-filter', label: '商品筛选', onClick: () => navigate('/product-filter') },
        { key: '/cart-invalid', label: '失效商品', onClick: () => navigate('/cart-invalid') },
        { key: '/integral-deduction', label: '积分抵扣', onClick: () => navigate('/integral-deduction') },
        { key: '/user-soft-delete', label: '用户管理', onClick: () => navigate('/user-soft-delete') },
      ],
    },
  ];

  // 过滤用户有权限的菜单项
  const filteredMenuItems = menuItems.filter(item =>
    hasPermission(item.permission)
  );

  return (
    <div style={{ height: '100vh', overflowY: 'auto' }}>
      <Menu
        mode="inline"
        selectedKeys={[location.pathname]}
        items={filteredMenuItems}
        style={{ borderRight: 0 }}
      />
    </div>
  );
};

export default AppSidebar;
