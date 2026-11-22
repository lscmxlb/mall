<template>
  <view class="page">
    <view class="hero">
      <view class="hero-top">
        <view class="hero-id">
          <view class="avatar">{{ avatarText }}</view>
          <view class="hero-meta">
            <text class="hero-name">{{ displayName }}</text>
            <text class="hero-sub">{{ tenantName }} · {{ scopeText }}</text>
          </view>
        </view>
        <text class="hero-exit" @click="logout">{{ $t("退出") }}</text>
      </view>
      <view class="hero-roles">
        <text v-for="role in roleNames" :key="role" class="role-chip">{{ role }}</text>
        <text v-if="!roleNames.length" class="role-empty">{{ $t("未分配角色") }}</text>
      </view>
    </view>

    <view class="stats">
      <view class="stat" @click="openModule('approvals')">
        <text class="stat-num">{{ badges.approvals }}</text>
        <text class="stat-label">{{ $t("待办审批") }}</text>
      </view>
      <view class="stat" @click="goNotifications">
        <text class="stat-num">{{ badges.messages }}</text>
        <text class="stat-label">{{ $t("未读消息") }}</text>
      </view>
      <view class="stat" @click="openModule('tickets')">
        <text class="stat-num">{{ badges.tickets }}</text>
        <text class="stat-label">{{ $t("我的工单") }}</text>
      </view>
    </view>

    <view class="section-head">
      <text class="section-title">{{ $t("工作台") }}</text>
      <text class="section-more" @click="refresh">{{ loading ? $t("刷新中...") : $t("刷新") }}</text>
    </view>

    <view class="grid">
      <view
        v-for="item in modules"
        :key="item.key"
        class="module"
        :class="{ disabled: !item.available }"
        @click="openModule(item.key)"
      >
        <view class="module-icon" :style="{ background: item.color }">{{ item.icon }}</view>
        <view class="module-body">
          <view class="module-title-row">
            <text class="module-title">{{ $t(item.label) }}</text>
            <text v-if="item.badge" class="module-badge">{{ item.badge }}</text>
          </view>
          <text class="module-desc">{{ item.available ? $t(item.desc) : $t("下一阶段接入") }}</text>
        </view>
      </view>
    </view>

    <view v-if="loading && !data" class="loading">{{ $t("加载工作台...") }}</view>

    <view class="footer">
      <text class="footer-line">{{ $t("权限键") }} {{ permissionCount }} · {{ $t("菜单") }} {{ menuCount }}</text>
      <text class="footer-line">{{ $t("数据范围") }}：{{ scopeText }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpBootstrap } from '@/api/erp';
import { clearErpSession, getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

interface WorkbenchModule {
  key: string;
  label: string;
  desc: string;
  icon: string;
  color: string;
  badge?: number;
  available: boolean;
  url?: string;
}

const data = ref<ErpBootstrap | null>(null);
const loading = ref(false);

const displayName = computed(
  () => data.value?.user?.first_name || data.value?.user?.username || t('ERP 用户'),
);
const avatarText = computed(() => displayName.value.slice(0, 1).toUpperCase());
const tenantName = computed(() => data.value?.tenant?.name || t('默认租户'));
const scopeText = computed(() => data.value?.data_scope_display || '-');
const roleNames = computed(() => (data.value?.roles || []).map((role) => role.name));
const badges = computed(
  () => data.value?.badges || { approvals: 0, messages: 0, tickets: 0, todo_total: 0 },
);
const permissionCount = computed(() => data.value?.permission_keys.length || 0);
const menuCount = computed(() => countMenus(data.value?.menu_tree || []));

const modules = computed<WorkbenchModule[]>(() => {
  const features = data.value?.features;
  if (!features) return [];
  const items: WorkbenchModule[] = [];

  if (features.approvals) {
    items.push({
      key: 'approvals', label: '审批中心', desc: '待办与审批流转', icon: '审',
      color: '#2f54eb', badge: badges.value.approvals, available: true,
      url: '/pages/erp/approvals/index',
    });
  }
  if (features.inventory) {
    items.push({
      key: 'inventory', label: '库存查询', desc: '仓库 / 库位 / 批次', icon: '库',
      color: '#13a8a8', available: true, url: '/pages/erp/inventory/stock',
    });
  }
  if (features.reports) {
    items.push({
      key: 'reports', label: '经营报表', desc: '销售 / 库存 / 应收应付', icon: '报',
      color: '#d46b08', available: true, url: '/pages/erp/reports/index',
    });
  }
  if (features.tickets) {
    items.push({
      key: 'tickets', label: '服务工单', desc: '我的工单与升级', icon: '单',
      color: '#722ed1', badge: badges.value.tickets, available: true,
      url: '/pages/erp/tickets/index',
    });
  }
  if (features.inout) {
    items.push({
      key: 'inout', label: '扫码出入库', desc: '快捷收发货', icon: '收',
      color: '#c41d7f', available: true, url: '/pages/erp/inventory/inout',
    });
  }
  items.push({
    key: 'scan', label: '扫码识别', desc: '物料 / 批次 / 订单', icon: '扫',
    color: '#1f2a44', available: true, url: '/pages/erp/scan',
  });
  items.push({
    key: 'messages', label: '消息中心', desc: '系统与业务通知', icon: '信',
    color: '#08979c', badge: badges.value.messages, available: true,
    url: '/pages/erp/notifications',
  });
  items.push({
    key: 'profile', label: '我的工作台', desc: '租户 / 角色 / 权限', icon: '我',
    color: '#5b7cfa', available: true, url: '/pages/erp/profile',
  });
  return items;
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  load();
});

onPullDownRefresh(async () => {
  await load(true);
  uni.stopPullDownRefresh();
});

async function load(silent = false) {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  loading.value = !silent;
  try {
    data.value = await erpApi.bootstrap();
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

function refresh() {
  if (loading.value) return;
  load();
}

function countMenus(nodes: any[]): number {
  return nodes.reduce(
    (total, node) => total + 1 + countMenus(node.children || []),
    0,
  );
}

function openModule(key: string) {
  const item = modules.value.find((module) => module.key === key);
  if (!item) {
    uni.showToast({ title: t('当前账号无该模块权限'), icon: 'none' });
    return;
  }
  if (!item.available) {
    uni.showToast({ title: `${t(item.label)}${t('将在业务页阶段开放')}`, icon: 'none' });
    return;
  }
  if (item.url) uni.navigateTo({ url: item.url });
}

function goNotifications() {
  uni.navigateTo({ url: '/pages/erp/notifications' });
}

function logout() {
  uni.showModal({
    title: t('退出工作台'),
    content: t('将清除本机的 ERP 登录态，商城会话不受影响'),
    success: (res) => {
      if (!res.confirm) return;
      clearErpSession();
      uni.redirectTo({ url: '/pages/erp/login' });
    },
  });
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  background: #f2f4f8;
  padding-bottom: 48rpx;
}
.hero {
  padding: 40rpx 32rpx 56rpx;
  background: linear-gradient(135deg, #2f54eb 0%, #5b7cfa 70%, #7c96ff 100%);
  color: #fff;
}
.hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.hero-id {
  display: flex;
  align-items: center;
}
.avatar {
  width: 104rpx;
  height: 104rpx;
  border-radius: 26rpx;
  background: rgba(255, 255, 255, 0.22);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 42rpx;
  font-weight: 700;
}
.hero-meta {
  margin-left: 24rpx;
  display: flex;
  flex-direction: column;
}
.hero-name {
  font-size: 36rpx;
  font-weight: 600;
}
.hero-sub {
  margin-top: 10rpx;
  font-size: 24rpx;
  opacity: 0.82;
}
.hero-exit {
  padding: 8rpx 20rpx;
  border: 1rpx solid rgba(255, 255, 255, 0.5);
  border-radius: 999rpx;
  font-size: 22rpx;
}
.hero-roles {
  display: flex;
  flex-wrap: wrap;
  margin-top: 28rpx;
}
.role-chip {
  margin-right: 12rpx;
  margin-bottom: 12rpx;
  padding: 6rpx 18rpx;
  background: rgba(255, 255, 255, 0.18);
  border-radius: 999rpx;
  font-size: 22rpx;
}
.role-empty {
  font-size: 22rpx;
  opacity: 0.75;
}
.stats {
  display: flex;
  margin: -36rpx 24rpx 0;
  background: #fff;
  border-radius: 20rpx;
  box-shadow: 0 10rpx 30rpx rgba(31, 42, 68, 0.08);
}
.stat {
  flex: 1;
  padding: 28rpx 0;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.stat + .stat {
  border-left: 1rpx solid #f0f2f5;
}
.stat-num {
  font-size: 40rpx;
  font-weight: 700;
  color: #1f2a44;
}
.stat-label {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 40rpx 32rpx 20rpx;
}
.section-title {
  font-size: 30rpx;
  font-weight: 600;
  color: #1f2a44;
}
.section-more {
  font-size: 24rpx;
  color: #2f54eb;
}
.grid {
  display: flex;
  flex-wrap: wrap;
  padding: 0 16rpx;
}
.module {
  width: calc(50% - 16rpx);
  margin: 8rpx;
  padding: 24rpx;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  background: #fff;
  border-radius: 18rpx;
}
.module.disabled {
  opacity: 0.55;
}
.module-icon {
  width: 76rpx;
  height: 76rpx;
  border-radius: 20rpx;
  color: #fff;
  font-size: 30rpx;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.module-body {
  margin-left: 18rpx;
  min-width: 0;
}
.module-title-row {
  display: flex;
  align-items: center;
}
.module-title {
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.module-badge {
  margin-left: 10rpx;
  min-width: 32rpx;
  padding: 0 8rpx;
  border-radius: 999rpx;
  background: #ff4d4f;
  color: #fff;
  font-size: 20rpx;
  line-height: 32rpx;
  text-align: center;
}
.module-desc {
  display: block;
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #9aa4b5;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.loading {
  padding: 40rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #9aa4b5;
}
.footer {
  margin: 40rpx 32rpx 0;
  display: flex;
  flex-direction: column;
}
.footer-line {
  font-size: 22rpx;
  color: #b0b8c6;
  line-height: 1.8;
}
</style>