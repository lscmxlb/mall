<template>
  <view class="page">
    <view class="card">
      <text class="emoji">🎫</text>
      <text class="title">{{ done ? '领取成功' : '好友送你一张优惠券' }}</text>
      <text class="sub">{{ done ? '可在「我的优惠券」查看' : '分享码：' + code }}</text>
      <button v-if="done" class="primary-btn" @click="goMine">查看我的优惠券</button>
      <button v-else class="primary-btn" :disabled="loading" @click="claim">立即领取</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { couponApi } from '@/api/coupon';

const code = ref('');
const loading = ref(false);
const done = ref(false);

onLoad((query: any) => {
  code.value = query?.code || '';
});

function goMine() {
  uni.redirectTo({ url: '/pages/coupon/mine' });
}

async function claim() {
  if (!requireLogin()) return;
  if (!code.value) {
    uni.showToast({ title: '分享码无效', icon: 'none' });
    return;
  }
  loading.value = true;
  try {
    await couponApi.claimShare(code.value);
    done.value = true;
    uni.showToast({ title: '领取成功', icon: 'success' });
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
.page {
  padding: 40rpx 24rpx;
}
.card {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: #fff;
  border-radius: 20rpx;
  padding: 60rpx 30rpx;
}
.emoji {
  font-size: 80rpx;
}
.title {
  margin-top: 20rpx;
  font-size: 34rpx;
  font-weight: 600;
}
.sub {
  margin-top: 12rpx;
  font-size: 25rpx;
  color: #999;
}
.primary-btn {
  width: 80%;
  margin-top: 40rpx;
  background: #1677ff;
  color: #fff;
  border-radius: 40rpx;
  font-size: 28rpx;
}
.primary-btn[disabled] {
  background: #d9d9d9;
}
</style>