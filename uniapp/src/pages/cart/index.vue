<template>
  <view class="page">
    <view class="placeholder">
      <text class="icon">🛒</text>
      <template v-if="loggedIn">
        <text class="title">购物车</text>
        <text class="desc">即将上线，敬请期待</text>
      </template>
      <template v-else>
        <text class="title">登录后查看购物车</text>
        <text class="desc">账号购物车数据跨端同步</text>
        <button class="btn-primary" size="mini" @click="goLogin">去登录</button>
      </template>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { authState } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';

const loggedIn = computed(() => !!authState.token);

onShow(() => {
  refreshCartBadge();
});

function goLogin() {
  uni.navigateTo({ url: '/pages/auth/login' });
}
</script>

<style scoped>
.page {
  display: flex;
  justify-content: center;
  padding-top: 200rpx;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.icon {
  font-size: 80rpx;
}
.title {
  margin-top: 24rpx;
  font-size: 32rpx;
  font-weight: 600;
}
.desc {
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
</style>
