<template>
  <view class="page">
    <view class="hero">
      <text class="hero-title">mall商城</text>
      <text class="hero-sub">好物精选 · 即将全面上线</text>
    </view>

    <view class="card welcome">
      <template v-if="loggedIn">
        <text class="welcome-title">欢迎回来，{{ username }}</text>
        <text class="welcome-sub">商品与订单功能即将开放</text>
      </template>
      <template v-else>
        <text class="welcome-title">登录后体验完整功能</text>
        <text class="welcome-sub">购物车与订单数据将随账号同步</text>
        <button class="btn-primary" size="mini" @click="goLogin">立即登录</button>
      </template>
    </view>

    <view class="grid">
      <view class="grid-item" @click="switchTab('/pages/category/index')">
        <text class="grid-icon">☰</text>
        <text class="grid-label">商品分类</text>
      </view>
      <view class="grid-item" @click="switchTab('/pages/cart/index')">
        <text class="grid-icon">🛒</text>
        <text class="grid-label">购物车</text>
      </view>
      <view class="grid-item" @click="switchTab('/pages/user/index')">
        <text class="grid-icon">👤</text>
        <text class="grid-label">我的</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { authState } from '@/store/auth';

const loggedIn = computed(() => !!authState.token);
const username = computed(() => authState.user?.username || '');

function goLogin() {
  uni.navigateTo({ url: '/pages/auth/login' });
}

function switchTab(url: string) {
  uni.switchTab({ url });
}
</script>

<style scoped>
.page {
  padding: 32rpx;
}
.hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 72rpx 0 48rpx;
}
.hero-title {
  font-size: 56rpx;
  font-weight: 700;
  color: #ff5000;
}
.hero-sub {
  margin-top: 16rpx;
  font-size: 26rpx;
  color: #999;
}
.card {
  background: #fff;
  border-radius: 20rpx;
  padding: 32rpx;
}
.welcome {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  margin-bottom: 32rpx;
}
.welcome-title {
  font-size: 32rpx;
  font-weight: 600;
}
.welcome-sub {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.btn-primary {
  margin-top: 24rpx;
  background: #ff5000;
  color: #fff;
  font-size: 26rpx;
}
.grid {
  display: flex;
  justify-content: space-between;
}
.grid-item {
  flex: 1;
  background: #fff;
  border-radius: 20rpx;
  margin: 0 8rpx;
  padding: 32rpx 0;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.grid-icon {
  font-size: 44rpx;
}
.grid-label {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #666;
}
</style>
