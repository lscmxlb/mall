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
          <text class="name">未登录</text>
          <text class="sub">登录后同步购物车与订单</text>
        </template>
      </view>
      <button v-if="!loggedIn" class="btn-mini" size="mini" @click="goLogin">登录</button>
    </view>

    <view class="menu">
      <view class="menu-item" @click="goOrders">
        <text>我的订单</text>
        <text class="arrow">›</text>
      </view>
      <view class="menu-item" @click="goAddresses">
        <text>收货地址</text>
        <text class="arrow">›</text>
      </view>
      <view class="menu-item" @click="todo('关于商城')">
        <text>关于商城</text>
        <text class="arrow">›</text>
      </view>
    </view>

    <button v-if="loggedIn" class="btn-logout" @click="logout">退出登录</button>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { authState, clearAuth, requireLogin } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';

const loggedIn = computed(() => !!authState.token);
const displayName = computed(
  () => authState.user?.first_name || authState.user?.username || '商城用户',
);
const avatarText = computed(() => (loggedIn.value ? displayName.value.slice(0, 1).toUpperCase() : '未'));

onShow(() => {
  refreshCartBadge();
});

function goLogin() {
  uni.navigateTo({ url: '/pages/auth/login' });
}

function goOrders() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/order/list' });
}

function goAddresses() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/address/list' });
}

function todo(name: string) {
  uni.showToast({ title: `${name}即将上线`, icon: 'none' });
}

function logout() {
  uni.showModal({
    title: '退出登录',
    content: '确定要退出当前账号吗？',
    success: (res) => {
      if (!res.confirm) return;
      clearAuth();
      uni.showToast({ title: '已退出登录', icon: 'none' });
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
.arrow {
  color: #ccc;
  font-size: 32rpx;
}
.btn-logout {
  margin-top: 48rpx;
  background: #fff;
  color: #ff5000;
  font-size: 28rpx;
}
</style>
