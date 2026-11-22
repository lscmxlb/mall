import React, { useEffect, useMemo, useRef, useState } from 'react';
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

// 后端下发的图标名（antd 组件名）→ 图标元素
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
  AlertOutlined: <AlertOutlined />,
  WarningOutlined: <WarningOutlined />,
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
  ContainerOutlined: <ContainerOutlined />,
  SafetyCertificateOutlined: <SafetyCertificateOutlined />,
  TrophyOutlined: <TrophyOutlined />,
};

const dirKey = (node: MenuNode) => `dir-${node.id}`;

const readCachedTree = (): MenuNode[] | null => {
  try {
    const raw = localStorage.getItem(RBAC_MENU_CACHE);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed.results) ? parsed.results : null;
  } catch {
    return null;
  }
};

// 找到包含当前路径的祖先目录 key 链，用于默认展开
const findOpenKeys = (nodes: MenuNode[], pathname: string, acc: string[] = []): string[] | null => {
  for (const node of nodes) {
    const isDir = node.children && node.children.length > 0;
    if (isDir) {
      const found = findOpenKeys(node.children, pathname, [...acc, dirKey(node)]);
      if (found) return found;
    } else if (node.route_path === pathname) {
      return acc;
    }
  }
  return null;
};

const toMenuItems = (nodes: MenuNode[], navigate: (path: string) => void): MenuProps['items'] =>
  nodes.map((node) => {
    const isDir = node.children && node.children.length > 0;
    if (isDir) {
      return {
        key: dirKey(node),
        icon: node.icon ? ICONS[node.icon] : null,
        label: node.menu_name,
        children: toMenuItems(node.children, navigate),
      };
    }
    return {
      key: node.route_path,
      icon: node.icon ? ICONS[node.icon] : null,
      label: node.menu_name,
      onClick: () => navigate(node.route_path),
    };
  });

const AppSidebar: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [tree, setTree] = useState<MenuNode[]>(() => readCachedTree() || []);
  const [openKeys, setOpenKeys] = useState<string[]>([]);
  const openKeysInit = useRef(false);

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

  // 首次拿到菜单树后，自动展开当前路径所在目录
  useEffect(() => {
    if (openKeysInit.current || tree.length === 0) return;
    openKeysInit.current = true;
    const keys = findOpenKeys(tree, location.pathname);
    if (keys && keys.length) setOpenKeys(keys);
  }, [tree, location.pathname]);

  const items = useMemo(() => toMenuItems(tree, navigate), [tree, navigate]);

  return (
    <div style={{ height: '100vh', overflowY: 'auto' }}>
      <Menu
        mode="inline"
        selectedKeys={[location.pathname]}
        openKeys={openKeys}
        onOpenChange={setOpenKeys}
        items={items}
        style={{ borderRight: 0 }}
      />
    </div>
  );
};

export default AppSidebar;
