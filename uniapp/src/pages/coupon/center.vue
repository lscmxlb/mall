<template>
  <view class="page">
    <view class="hero">
      <text class="hero-title">{{ $t("领券中心") }}</text>
      <text class="hero-sub">{{ $t("先领券，下单更划算") }}</text>
      <view class="hero-link" @click="goMine">{{ $t("我的优惠券") }} ›</view>
    </view>

    <view v-if="coupons.length > 0" class="list">
      <view v-for="coupon in coupons" :key="coupon.id" class="coupon-card">
        <view class="coupon-left">
          <text class="coupon-value">{{ couponValueText(coupon.type, coupon.value) }}</text>
          <text class="coupon-threshold">{{ couponThresholdText(coupon.min_order_amount) }}</text>
        </view>
        <view class="coupon-right">
          <text class="coupon-name">{{ coupon.name }}</text>
          <text v-if="coupon.description" class="coupon-desc">{{ coupon.description }}</text>
          <text class="coupon-expire">{{ $t("有效期至") }} {{ formatDate(coupon.end_at) }}</text>
        </view>
        <view
          class="coupon-claim"
          :class="{ claimed: claimedIds.has(coupon.id) }"
          @click="claim(coupon)"
        >
          {{ claimedIds.has(coupon.id) ? $t('已领取') : $t('领取') }}
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">🎫</text>
      <text class="ph-title">{{ $t("暂无可领取的优惠券") }}</text>
      <text class="ph-desc">{{ $t("关注商城活动，优惠券会不定期上架") }}</text>
      <view class="ph-btn" @click="goMine">{{ $t("查看我的优惠券") }}</view>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import {
  couponApi,
  couponThresholdText,
  couponValueText,
  formatDate,
  type Coupon,
} from '@/api/coupon';
import { t } from '@/i18n';

const coupons = ref<Coupon[]>([]);
const claimedIds = ref<Set<number>>(new Set());
const loading = ref(false);
let claimingId = 0;

onShow(() => {
  if (!requireLogin()) return;
  load();
});

onPullDownRefresh(async () => {
  await load();
  uni.stopPullDownRefresh();
});

async function load() {
  loading.value = true;
  try {
    const res = await couponApi.available();
    coupons.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

async function claim(coupon: Coupon) {
  if (claimedIds.value.has(coupon.id) || claimingId) return;
  claimingId = coupon.id;
  try {
    await couponApi.claim(coupon.id);
    claimedIds.value = new Set([...claimedIds.value, coupon.id]);
    uni.showToast({ title: t('领取成功'), icon: 'success' });
    // 领完即从可领列表移除；仍保留占位展示避免列表跳动
    setTimeout(() => {
      coupons.value = coupons.value.filter((item) => item.id !== coupon.id);
    }, 600);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    claimingId = 0;
  }
}

function goMine() {
  if (!requireLogin()) return;
  uni.navigateTo({ url: '/pages/coupon/mine' });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.hero {
  background: linear-gradient(135deg, #ff7a45, #ff5000);
  border-radius: 20rpx;
  padding: 36rpx 32rpx;
  color: #fff;
  position: relative;
  margin-bottom: 24rpx;
}
.hero-title {
  display: block;
  font-size: 38rpx;
  font-weight: 700;
}
.hero-sub {
  display: block;
  margin-top: 10rpx;
  font-size: 24rpx;
  opacity: 0.9;
}
.hero-link {
  position: absolute;
  right: 28rpx;
  bottom: 24rpx;
  font-size: 24rpx;
  background: rgba(255, 255, 255, 0.22);
  border-radius: 24rpx;
  padding: 8rpx 18rpx;
}
.list {
  display: flex;
  flex-direction: column;
}
.coupon-card {
  display: flex;
  align-items: stretch;
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx 20rpx;
  margin-bottom: 20rpx;
  position: relative;
}
.coupon-left {
  width: 190rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-right: 1rpx dashed #f0d9ce;
  padding-right: 16rpx;
}
.coupon-value {
  font-size: 44rpx;
  font-weight: 700;
  color: #ff5000;
}
.coupon-threshold {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
}
.coupon-right {
  flex: 1;
  padding-left: 20rpx;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
}
.coupon-name {
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}
.coupon-desc {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.coupon-expire {
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #bbb;
}
.coupon-claim {
  align-self: center;
  margin-left: 12rpx;
  padding: 12rpx 26rpx;
  border-radius: 28rpx;
  font-size: 24rpx;
  color: #fff;
  background: #ff5000;
  flex-shrink: 0;
}
.coupon-claim.claimed {
  background: #f0f0f0;
  color: #999;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 120rpx 40rpx;
  background: #fff;
  border-radius: 16rpx;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 20rpx;
  font-size: 30rpx;
  color: #333;
}
.ph-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
  text-align: center;
}
.ph-btn {
  margin-top: 32rpx;
  padding: 14rpx 40rpx;
  border-radius: 32rpx;
  border: 1rpx solid #ff5000;
  color: #ff5000;
  font-size: 26rpx;
}
.loading-tip {
  text-align: center;
  padding: 40rpx;
  font-size: 26rpx;
  color: #999;
}
</style>