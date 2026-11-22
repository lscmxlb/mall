<template>
  <view class="page">
    <view class="card identity">
      <view class="avatar">{{ avatarText }}</view>
      <view class="identity-body">
        <text class="name">{{ displayName }}</text>
        <text class="sub">{{ tenantName }}<text v-if="tenantStatus"> · {{ tenantStatus }}</text></text>
        <text class="sub">{{ dataScopeText }}</text>
      </view>
    </view>

    <view class="card">
      <view class="row">
        <text class="row-label">{{ $t("数据范围") }}</text>
        <text class="row-value">{{ dataScopeText }}</text>
      </view>
      <view class="row">
        <text class="row-label">{{ $t("权限键") }}</text>
        <text class="row-value">{{ permissionCount }}</text>
      </view>
      <view class="row">
        <text class="row-label">{{ $t("菜单节点") }}</text>
        <text class="row-value">{{ menuCount }}</text>
      </view>
      <view class="row">
        <text class="row-label">{{ $t("账号类型") }}</text>
        <text class="row-value">{{ accountTypeText }}</text>
      </view>
    </view>

    <view class="card">
      <view class="card-head">
        <text class="card-title">{{ $t("角色") }}</text>
      </view>
      <view v-if="roles.length" class="chips">
        <view v-for="role in roles" :key="role.id" class="chip">
          <text class="chip-name">{{ role.name }}</text>
          <text class="chip-sub">{{ role.data_scope_display }}</text>
        </view>
      </view>
      <text v-else class="empty-text">{{ $t("当前账号未分配启用角色，权限可能受限") }}</text>
    </view>

    <view class="card">
      <view class="card-head">
        <text class="card-title">{{ $t("权限键") }}</text>
        <text v-if="permissionCount > 12" class="card-action" @click="expanded = !expanded">
          {{ expanded ? $t("收起") : $t("展开全部") }}
        </text>
      </view>
      <view v-if="permissionKeys.length" class="keys">
        <text v-for="key in visibleKeys" :key="key" class="key">{{ key }}</text>
      </view>
      <text v-else class="empty-text">{{ $t("暂无权限键") }}</text>
    </view>

    <button class="btn-secondary" :disabled="loading" @click="refresh">
      {{ loading ? $t("刷新中...") : $t("刷新权限") }}
    </button>
    <button class="btn-secondary" @click="backToMall">{{ $t("返回商城") }}</button>
    <button class="btn-danger" @click="logout">{{ $t("退出 ERP") }}</button>

    <text class="tip">
      {{ $t("ERP 会话与商城买家会话独立保存；退出 ERP 不影响商城登录态。") }}
    </text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpBootstrap } from '@/api/erp';
import { clearErpSession, getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const PREVIEW_COUNT = 12;

const data = ref<ErpBootstrap | null>(null);
const loading = ref(false);
const expanded = ref(false);

const displayName = computed(
  () => data.value?.user?.first_name || data.value?.user?.username || t('ERP 用户'),
);
const avatarText = computed(() => displayName.value.slice(0, 1).toUpperCase());
const tenantName = computed(() => data.value?.tenant?.name || t('默认租户'));
const tenantStatus = computed(() => data.value?.tenant?.status_display || '');
const dataScopeText = computed(() => data.value?.data_scope_display || '-');
const permissionCount = computed(() => data.value?.permission_keys.length || 0);
const permissionKeys = computed(() => data.value?.permission_keys || []);
const visibleKeys = computed(() =>
  expanded.value ? permissionKeys.value : permissionKeys.value.slice(0, PREVIEW_COUNT),
);
const menuCount = computed(() => countMenus(data.value?.menu_tree || []));
const roles = computed(() => data.value?.roles || []);
const accountTypeText = computed(() => {
  const user = data.value?.user;
  if (!user) return '-';
  if (user.is_superuser) return t('超级管理员');
  if (user.is_staff) return t('后台员工');
  return t('普通员工');
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  load();
});

async function load(): Promise<boolean> {
  loading.value = true;
  try {
    data.value = await erpApi.bootstrap();
    return true;
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
    }
    return false;
  } finally {
    loading.value = false;
  }
}

async function refresh() {
  if (loading.value) return;
  const ok = await load();
  if (ok) {
    uni.showToast({ title: t('权限已刷新'), icon: 'success' });
  }
}

function countMenus(nodes: any[]): number {
  return nodes.reduce(
    (total, node) => total + 1 + countMenus(node.children || []),
    0,
  );
}

function backToMall() {
  uni.switchTab({ url: '/pages/user/index' });
}

function logout() {
  uni.showModal({
    title: t('退出 ERP'),
    content: t('确定清除本机的 ERP 登录态吗？商城会话不受影响。'),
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
  padding: 24rpx;
  background: #f2f4f8;
}
.card {
  padding: 28rpx;
  margin-bottom: 20rpx;
  background: #fff;
  border-radius: 20rpx;
}
.identity {
  display: flex;
  align-items: center;
}
.avatar {
  width: 112rpx;
  height: 112rpx;
  border-radius: 28rpx;
  background: linear-gradient(135deg, #2f54eb, #5b7cfa);
  color: #fff;
  font-size: 46rpx;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.identity-body {
  margin-left: 24rpx;
  display: flex;
  flex-direction: column;
}
.name {
  font-size: 34rpx;
  font-weight: 600;
  color: #1f2a44;
}
.sub {
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #8a94a6;
}
.row {
  display: flex;
  justify-content: space-between;
  padding: 18rpx 0;
  font-size: 26rpx;
  border-bottom: 1rpx solid #f5f7fb;
}
.row:last-child {
  border-bottom: none;
}
.row-label {
  color: #8a94a6;
}
.row-value {
  color: #1f2a44;
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16rpx;
}
.card-title {
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.card-action {
  font-size: 24rpx;
  color: #2f54eb;
}
.chips {
  display: flex;
  flex-wrap: wrap;
}
.chip {
  margin-right: 16rpx;
  margin-bottom: 16rpx;
  padding: 14rpx 20rpx;
  border-radius: 14rpx;
  background: #f5f7fb;
  display: flex;
  flex-direction: column;
}
.chip-name {
  font-size: 26rpx;
  color: #1f2a44;
}
.chip-sub {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #9aa4b5;
}
.empty-text {
  font-size: 24rpx;
  color: #9aa4b5;
  line-height: 1.6;
}
.keys {
  display: flex;
  flex-wrap: wrap;
}
.key {
  margin-right: 12rpx;
  margin-bottom: 12rpx;
  padding: 8rpx 14rpx;
  border-radius: 8rpx;
  background: #f5f7fb;
  color: #5f6b7d;
  font-size: 20rpx;
}
.btn-secondary {
  margin-bottom: 20rpx;
  background: #fff;
  color: #1f2a44;
  font-size: 28rpx;
}
.btn-danger {
  background: #fff;
  color: #ff4d4f;
  font-size: 28rpx;
}
.tip {
  display: block;
  margin-top: 24rpx;
  font-size: 22rpx;
  color: #a6aebb;
  line-height: 1.6;
  text-align: center;
}
</style>