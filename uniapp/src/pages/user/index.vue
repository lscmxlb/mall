<template>
  <view class="page">
    <view class="header">
      <view class="avatar">{{ avatarText }}</view>
      <view class="info">
        <template v-if="loggedIn">
          <text class="name">{{ displayName }}</text>
          <text class="sub">ID: {{ authState.user?.id }}</text>
        </template>
        <template v-else>
          <text class="name">{{ $t("未登录") }}</text>
          <text class="sub">{{ $t("登录后同步购物车与订单") }}</text>
        </template>
      </view>
      <button v-if="!loggedIn" class="btn-mini" size="mini" @click="goLogin">{{ $t("登录") }}</button>
    </view>

    <view v-if="loggedIn" class="stats">
      <view class="stat" @click="goWorkbench">
        <text class="stat-value">¥{{ brokerAvailable }}</text>
        <text class="stat-label">{{ $t("佣金余额") }}</text>
      </view>
      <view class="stat" @click="goPoints">
        <text class="stat-value">{{ integralBalance }}</text>
        <text class="stat-label">{{ $t("积分") }}</text>
      </view>
      <view class="stat" @click="goMyCoupons">
        <text class="stat-value">{{ couponCount }}</text>
        <text class="stat-label">{{ $t("优惠券") }}</text>
      </view>
    </view>

    <view class="menu">
      <view v-for="item in profileMenus" :key="item.key" class="menu-item" @click="onMenu(item)">
        <view class="menu-label">
          <text>{{ item.label }}</text>
          <text v-if="item.badge" class="menu-badge">{{ item.badge > 99 ? '99+' : item.badge }}</text>
        </view>
        <text class="arrow">›</text>
      </view>
      <view v-if="i18nState.languages.length > 1" class="menu-item" @click="chooseLanguage">
        <text>{{ $t("语言") }}</text>
        <text class="menu-value">{{ currentLanguageName }} ›</text>
      </view>
      <view class="menu-item" @click="todo($t('关于商城'))">
        <text>{{ $t("关于商城") }}</text>
        <text class="arrow">›</text>
      </view>
    </view>

    <button v-if="loggedIn" class="btn-logout" @click="logout">{{ $t("退出登录") }}</button>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { authState, clearAuth, requireLogin } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';
import { i18nState, setLocale, t } from '@/i18n';
import { appnavApi, type AppNavItem } from '@/api/appnav';
import { applyTabbarConfig } from '@/store/appnav';
import { messageApi } from '@/api/message';
import { couponApi } from '@/api/coupon';
import { distributionApi } from '@/api/distribution';
import { userApi } from '@/api/user';
import { openSiteLink } from '@/utils/siteLink';

interface ProfileMenu {
  key: string;
  label: string;
  action:
    | 'orders'
    | 'addresses'
    | 'coupons'
    | 'myCoupons'
    | 'aftersale'
    | 'reviews'
    | 'favorites'
    | 'messages'
    | 'stores'
    | 'erp'
    | 'water'
    | 'workbench'
    | 'points'
    | 'nav';
  nav?: AppNavItem;
  badge?: number;
}

const centerNavs = ref<AppNavItem[]>([]);
const unreadMessages = ref(0);
const brokerAvailable = ref('0.00');
const integralBalance = ref(0);
const couponCount = ref(0);
const erpMenu: ProfileMenu = { key: 'erp', label: '商家工作台', action: 'erp' };
const storeMenu: ProfileMenu = { key: 'stores', label: '附近门店', action: 'stores' };
const couponMenus: ProfileMenu[] = [
  { key: 'coupons', label: '领券中心', action: 'coupons' },
  { key: 'myCoupons', label: '我的优惠券', action: 'myCoupons' },
];
const serviceMenus: ProfileMenu[] = [
  { key: 'water', label: '我的水账户', action: 'water' },
  { key: 'workbench', label: '水业务工作台', action: 'workbench' },
  { key: 'points', label: '积分换水', action: 'points' },
  { key: 'aftersale', label: '我的售后', action: 'aftersale' },
  { key: 'reviews', label: '我的评价', action: 'reviews' },
];
const personalMenus = computed<ProfileMenu[]>(() => [
  { key: 'favorites', label: t('我的收藏'), action: 'favorites' },
  { key: 'messages', label: t('消息中心'), action: 'messages', badge: unreadMessages.value },
]);
const profileMenus = computed<ProfileMenu[]>(() => {
  if (centerNavs.value.length) {
    return [
      { ...erpMenu, label: t(erpMenu.label) },
      ...centerNavs.value.map((nav) => ({
        key: `nav-${nav.id}`,
        label: t(nav.nav_name || nav.name || ''),
        action: 'nav' as const,
        nav,
      })),
      ...couponMenus.map((item) => ({ ...item, label: t(item.label) })),
      ...personalMenus.value,
      { ...storeMenu, label: t(storeMenu.label) },
      ...serviceMenus.map((item) => ({ ...item, label: t(item.label) })),
    ];
  }
  return [
    { ...erpMenu, label: t(erpMenu.label) },
    { key: 'orders', label: t('我的订单'), action: 'orders' },
    { key: 'addresses', label: t('收货地址'), action: 'addresses' },
    ...couponMenus.map((item) => ({ ...item, label: t(item.label) })),
    ...personalMenus.value,
    { ...storeMenu, label: t(storeMenu.label) },
    ...serviceMenus.map((item) => ({ ...item, label: t(item.label) })),
  ];
});

const loggedIn = computed(() => !!authState.token);
const displayName = computed(
  () => authState.user?.first_name || authState.user?.username || t('商城用户'),
);
const avatarText = computed(() => (loggedIn.value ? displayName.value.slice(0, 1).toUpperCase() : t('未')));
const currentLanguageName = computed(
  () => i18nState.languages.find((item) => item.code === i18nState.locale)?.name || i18nState.locale,
);

onShow(() => {
  refreshCartBadge();
  loadCenterNavs();
  loadUnreadMessages();
  loadStats();
});

async function loadStats() {
  if (!authState.token) {
    brokerAvailable.value = '0.00';
    integralBalance.value = 0;
    couponCount.value = 0;
    return;
  }
  const [broker, integral, coupons] = await Promise.allSettled([
    distributionApi.brokerageSummary(),
    userApi.integralBalance(),
    couponApi.my('unused'),
  ]);
  if (broker.status === 'fulfilled') brokerAvailable.value = broker.value.available || '0.00';
  if (integral.status === 'fulfilled') integralBalance.value = integral.value.balance || 0;
  if (coupons.status === 'fulfilled') couponCount.value = coupons.value.count || 0;
}

async function loadUnreadMessages() {
  if (!authState.token) {
    unreadMessages.value = 0;
    return;
  }
  try {
    const res = await messageApi.list({ page: 1, page_size: 1 });
    unreadMessages.value = res.unread || 0;
  } catch {
    unreadMessages.value = 0;
  }
}

async function loadCenterNavs() {
  try {
    centerNavs.value = await appnavApi.center();
  } catch {
    centerNavs.value = [];
  }
}

function onMenu(item: ProfileMenu) {
  if (item.action === 'erp') {
    goErp();
    return;
  }
  if (item.action === 'orders') {
    goOrders();
    return;
  }
  if (item.action === 'addresses') {
    goAddresses();
    return;
  }
  if (item.action === 'coupons') {
    goCouponCenter();
    return;
  }
  if (item.action === 'myCoupons') {
    goMyCoupons();
    return;
  }
  if (item.action === 'water') {
    goWater();
    return;
  }
  if (item.action === 'workbench') {
    goWorkbench();
    return;
  }
  if (item.action === 'points') {
    goPoints();
    return;
  }
  if (item.action === 'aftersale') {
    goAftersales();
    return;
  }
  if (item.action === 'reviews') {
    goReviews();
    return;
  }
  if (item.action === 'stores') {
    goStores();
    return;
  }
  if (item.action === 'favorites') {
    goFavorites();
    return;
  }
  if (item.action === 'messages') {
    goMessages();
    return;
  }
  const nav = item.nav;
  if (!nav) return;
  if (nav.need_login && !requireLogin()) return;
  openNav(nav);
}

function openNav(nav: AppNavItem) {
  if (!nav.target_path) return;
  if (nav.target_type === 'url') {
    uni.navigateTo({ url: `/pages/webview/index?url=${encodeURIComponent(nav.target_path)}` });
    return;
  }
  if (nav.target_type === 'miniapp') {
    (uni as any).navigateToMiniProgram({
      appId: nav.target_path,
      fail: () => uni.showToast({ title: t('无法打开目标小程序'), icon: 'none' }),
    });
    return;
  }
  openSiteLink(nav.target_path);
}

function chooseLanguage() {
  const languages = i18nState.languages;
  uni.showActionSheet({
    itemList: languages.map((item) => item.name),
    success: (res) => {
      const target = languages[res.tapIndex];
      if (target) setLocale(target.code).then(applyTabbarConfig);
    },
  });
}

function goLogin() {
  uni.navigateTo({ url: '/pages/auth/login' });
}

function goErp() {
  uni.navigateTo({ url: '/pages/erp/index' });
}

function goOrders() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/order/list' });
}

function goAddresses() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/address/list' });
}

function goCouponCenter() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/coupon/center' });
}

function goMyCoupons() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/coupon/mine' });
}

function goWater() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/water/account' });
}

function goWorkbench() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/water/workbench' });
}

function goPoints() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/water/points' });
}

function goAftersales() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/aftersale/list' });
}

function goReviews() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/review/mine' });
}

function goStores() {
  uni.navigateTo({ url: '/pages/store/list' });
}

function goFavorites() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/favorite/list' });
}

function goMessages() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/message/list' });
}

function todo(name: string) {
  uni.showToast({ title: `${name} ${t('即将上线')}`, icon: 'none' });
}

function logout() {
  uni.showModal({
    title: t('退出登录'),
    content: t('确定要退出当前账号吗？'),
    success: (res) => {
      if (!res.confirm) return;
      clearAuth();
      uni.showToast({ title: t('已退出登录'), icon: 'none' });
    },
  });
}
</script>

<style scoped>
.page {
  padding: 24rpx;
}
.header {
  display: flex;
  align-items: center;
  padding: 40rpx 32rpx;
  background: #fff;
  border-radius: 16rpx;
}
.avatar {
  width: 108rpx;
  height: 108rpx;
  border-radius: 50%;
  background: #ff5000;
  color: #fff;
  font-size: 44rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.info {
  flex: 1;
  margin-left: 24rpx;
  display: flex;
  flex-direction: column;
}
.name {
  font-size: 34rpx;
  font-weight: 600;
}
.sub {
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #999;
}
.btn-mini {
  background: #ff5000;
  color: #fff;
  font-size: 24rpx;
}
.stats {
  margin-top: 24rpx;
  display: flex;
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx 0;
}
.stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.stat + .stat {
  border-left: 1rpx solid #f2f2f2;
}
.stat-value {
  font-size: 34rpx;
  font-weight: 600;
  color: #ff5000;
}
.stat-label {
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #999;
}
.menu {
  margin-top: 24rpx;
  background: #fff;
  border-radius: 16rpx;
  overflow: hidden;
}
.menu-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 28rpx 32rpx;
  font-size: 28rpx;
  border-bottom: 1rpx solid #f2f2f2;
}
.menu-item:last-child {
  border-bottom: none;
}
.menu-label {
  display: flex;
  align-items: center;
}
.menu-badge {
  margin-left: 12rpx;
  min-width: 32rpx;
  height: 32rpx;
  padding: 0 8rpx;
  border-radius: 16rpx;
  background: #ff5000;
  color: #fff;
  font-size: 20rpx;
  line-height: 32rpx;
  text-align: center;
}
.arrow {
  color: #ccc;
  font-size: 32rpx;
}
.menu-value {
  color: #999;
  font-size: 26rpx;
}
.btn-logout {
  margin-top: 48rpx;
  background: #fff;
  color: #ff5000;
  font-size: 28rpx;
}
</style>
