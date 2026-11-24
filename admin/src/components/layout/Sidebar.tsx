import React, { useEffect, useMemo, useState } from 'react';
import { Menu } from 'antd';
import type { MenuProps } from 'antd';
import {
  HomeOutlined, UserOutlined, TeamOutlined, SafetyOutlined, FileTextOutlined,
  ShoppingOutlined, ShoppingCartOutlined, ShopOutlined, SwapOutlined, MessageOutlined,
  AppstoreOutlined, DollarOutlined, ClusterOutlined, ToolOutlined, PictureOutlined,
  BellOutlined, EnvironmentOutlined, BranchesOutlined, StarOutlined, IdcardOutlined,
  AuditOutlined, PartitionOutlined, BuildOutlined, MoneyCollectOutlined, RiseOutlined,
  SettingOutlined, MenuOutlined, ApartmentOutlined, AccountBookOutlined,
  VideoCameraOutlined, ProjectOutlined, ImportOutlined, FieldTimeOutlined,
  TagsOutlined, GoldOutlined, BankOutlined, LineChartOutlined, DeleteRowOutlined,
  PrinterOutlined, FilePdfOutlined, UserAddOutlined, ScheduleOutlined, BarsOutlined,
  ShareAltOutlined,
  SolutionOutlined, CustomerServiceOutlined, BookOutlined, ReadOutlined,
  AlertOutlined, WarningOutlined, ContainerOutlined, SafetyCertificateOutlined,
  TrophyOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';
import { rbacApi, MenuNode } from '../../services/rbacApi';
import { setPermissionKeys, RBAC_MENU_CACHE } from '../../utils/permissions';
import { readCachedTree } from './menuTree';

const ICONS: Record<string, React.ReactNode> = {
  HomeOutlined: <HomeOutlined />,
  UserOutlined: <UserOutlined />,
  TeamOutlined: <TeamOutlined />,
  SafetyOutlined: <SafetyOutlined />,
  FileTextOutlined: <FileTextOutlined />,
  ShoppingOutlined: <ShoppingOutlined />,
  ShoppingCartOutlined: <ShoppingCartOutlined />,
  ShopOutlined: <ShopOutlined />,
  SwapOutlined: <SwapOutlined />,
  MessageOutlined: <MessageOutlined />,
  AppstoreOutlined: <AppstoreOutlined />,
  DollarOutlined: <DollarOutlined />,
  ClusterOutlined: <ClusterOutlined />,
  ToolOutlined: <ToolOutlined />,
  PictureOutlined: <PictureOutlined />,
  BellOutlined: <BellOutlined />,
  EnvironmentOutlined: <EnvironmentOutlined />,
  BranchesOutlined: <BranchesOutlined />,
  StarOutlined: <StarOutlined />,
  IdcardOutlined: <IdcardOutlined />,
  AuditOutlined: <AuditOutlined />,
  PartitionOutlined: <PartitionOutlined />,
  BuildOutlined: <BuildOutlined />,
  MoneyCollectOutlined: <MoneyCollectOutlined />,
  RiseOutlined: <RiseOutlined />,
  SettingOutlined: <SettingOutlined />,
  MenuOutlined: <MenuOutlined />,
  ApartmentOutlined: <ApartmentOutlined />,
  AccountBookOutlined: <AccountBookOutlined />,
  VideoCameraOutlined: <VideoCameraOutlined />,
  ProjectOutlined: <ProjectOutlined />,
  ImportOutlined: <ImportOutlined />,
  FieldTimeOutlined: <FieldTimeOutlined />,
  TagsOutlined: <TagsOutlined />,
  GoldOutlined: <GoldOutlined />,
  BankOutlined: <BankOutlined />,
  LineChartOutlined: <LineChartOutlined />,
  DeleteRowOutlined: <DeleteRowOutlined />,
  PrinterOutlined: <PrinterOutlined />,
  FilePdfOutlined: <FilePdfOutlined />,
  UserAddOutlined: <UserAddOutlined />,
  ScheduleOutlined: <ScheduleOutlined />,
  BarsOutlined: <BarsOutlined />,
  ShareAltOutlined: <ShareAltOutlined />,
  SolutionOutlined: <SolutionOutlined />,
  CustomerServiceOutlined: <CustomerServiceOutlined />,
  BookOutlined: <BookOutlined />,
  ReadOutlined: <ReadOutlined />,
  AlertOutlined: <AlertOutlined />,
  WarningOutlined: <WarningOutlined />,
  ContainerOutlined: <ContainerOutlined />,
  SafetyCertificateOutlined: <SafetyCertificateOutlined />,
  TrophyOutlined: <TrophyOutlined />,
};

type MenuItems = Exclude<MenuProps['items'], undefined>;

// 目录节点在菜单里渲染成分组标题，叶子节点渲染成可点击项
const toLeafItems = (nodes: MenuNode[], navigate: (path: string) => void): MenuItems =>
  nodes.reduce<MenuItems>((acc, node) => {
    const children = node.children || [];
    if (children.length > 0) {
      acc.push(...toLeafItems(children, navigate));
      return acc;
    }
    if (!node.route_path) return acc;
    acc.push({
      key: node.route_path,
      icon: node.icon ? ICONS[node.icon] : null,
      label: node.menu_name,
      onClick: () => navigate(node.route_path),
    });
    return acc;
  }, []);

const toMenuItems = (nodes: MenuNode[], navigate: (path: string) => void): MenuItems =>
  nodes.reduce<MenuItems>((acc, node) => {
    const children = node.children || [];
    if (children.length > 0) {
      acc.push({
        type: 'group',
        label: node.menu_name,
        children: toLeafItems(children, navigate),
      });
      return acc;
    }
    acc.push({
      key: node.route_path,
      icon: node.icon ? ICONS[node.icon] : null,
      label: node.menu_name,
      onClick: () => navigate(node.route_path),
    });
    return acc;
  }, []);

const AppSidebar: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [tree, setTree] = useState<MenuNode[]>(() => readCachedTree());

  useEffect(() => {
    let cancelled = false;
    rbacApi.fetchMyMenuTree()
      .then((payload) => {
        if (cancelled) return;
        setPermissionKeys(payload.permission_keys || []);
        localStorage.setItem(RBAC_MENU_CACHE, JSON.stringify(payload));
        setTree(payload.results || []);
      })
      .catch((err) => {
        console.error('[Sidebar] 菜单加载失败，使用本地缓存:', err);
      });
    return () => { cancelled = true; };
  }, []);

  const items = useMemo(() => toMenuItems(tree, navigate), [tree, navigate]);

  const userStr = localStorage.getItem('user_info');
  const orgName = (() => {
    try {
      const user = userStr ? JSON.parse(userStr) : null;
      return user?.org_name || user?.organization || user?.tenant_name || '总部门店';
    } catch {
      return '总部门店';
    }
  })();

  return (
    <>
      <div className="admin-sider-brand">
        <div className="admin-sider-logo">云</div>
        <div>
          <div className="admin-sider-title">云河优选</div>
          <div className="admin-sider-sub">商贸管理后台</div>
        </div>
      </div>
      <div className="admin-sider-tenant">
        <span className="dot" />
        <b>{orgName}</b>
        <span className="switch">切换</span>
      </div>
      <div className="admin-sider-nav">
        <Menu
          mode="inline"
          selectedKeys={[location.pathname]}
          items={items}
          style={{ borderRight: 0 }}
        />
      </div>
    </>
  );
};

export default AppSidebar;
