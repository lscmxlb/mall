<template>
  <view class="page">
    <!-- 状态筛选 -->
    <view class="tabs">
      <view
        v-for="tab in TABS"
        :key="tab.key"
        class="tab"
        :class="{ active: activeTab === tab.key }"
        @click="switchTab(tab.key)"
      >
        <text>{{ $t(tab.label) }}</text>
      </view>
    </view>

    <view v-if="coupons.length > 0" class="list">
      <view
        v-for="item in coupons"
        :key="item.id"
        class="coupon-card"
        :class="{ inactive: item.status !== 'unused' }"
      >
        <view class="coupon-left">
          <text class="coupon-value">{{ valueText(item) }}</text>
          <text class="coupon-threshold">{{ couponThresholdText(item.min_order_amount) }}</text>
        </view>
        <view class="coupon-right">
          <text class="coupon-name">{{ item.coupon_name }}</text>
          <text v-if="item.coupon_description" class="coupon-desc">{{ item.coupon_description }}</text>
          <text class="coupon-expire">
            {{ item.status === 'used'
              ? $t('使用时间') + ' ' + formatDateTime(item.used_at)
              : $t('有效期至') + ' ' + formatDate(item.coupon_end_at) }}
          </text>
          <text v-if="item.status === 'used' && item.order_number" class="coupon-order">
            {{ $t("订单") }} {{ item.order_number }}
          </text>
          <view
            v-if="item.status === 'unused' && !item.is_locked && (item.coupon_share_enabled || (item.coupon_gift_buckets || 0) > 0)"
            class="coupon-actions"
          >
            <view v-if="item.coupon_share_enabled" class="coupon-btn" @click="handleShare(item)">
              {{ item.share_code ? $t('复制分享链接') : $t('分享') }}
              <text v-if="(item.coupon_share_reward_points || 0) > 0"> +{{ item.coupon_share_reward_points }}{{ $t('积分') }}</text>
            </view>
            <view
              v-if="(item.coupon_gift_buckets || 0) > 0"
              class="coupon-btn gift"
              @click="handleGift(item)"
            >
              {{ $t('兑换') }} {{ item.coupon_gift_buckets }} {{ $t('桶') }}
            </view>
          </view>
        </view>
        <view class="coupon-status" :class="'st-' + item.status">
          {{ item.is_locked && item.status === 'unused' ? $t('未解锁') : statusText(item.status) }}
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">🎫</text>
      <text class="ph-title">{{ emptyTitle }}</text>
      <view v-if="activeTab === 'unused'" class="ph-btn" @click="goCenter">{{ $t("去领券") }}</view>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import {
  couponApi,
  couponThresholdText,
  couponValueText,
  formatDate,
  type UserCoupon,
  type CouponUserStatus,
} from '@/api/coupon';
import { t } from '@/i18n';

const TABS = [
  { key: 'unused', label: '未使用' },
  { key: 'used', label: '已使用' },
  { key: 'expired', label: '已过期' },
] as const;

const activeTab = ref<CouponUserStatus>('unused');
const coupons = ref<UserCoupon[]>([]);
const loading = ref(false);

const emptyTitle = computed(() => {
  if (activeTab.value === 'used') return t('暂无已使用的优惠券');
  if (activeTab.value === 'expired') return t('暂无已过期的优惠券');
  return t('暂无可用优惠券');
});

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
    const res = await couponApi.my(activeTab.value);
    coupons.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: CouponUserStatus) {
  if (activeTab.value === key) return;
  activeTab.value = key;
  coupons.value = [];
  load();
}

function statusText(status: CouponUserStatus): string {
  if (status === 'used') return t('已使用');
  if (status === 'expired') return t('已过期');
  return t('未使用');
}

function valueText(item: UserCoupon): string {
  if (item.coupon_type === 'gift_buckets') return `${item.coupon_gift_buckets || 0}${t('桶')}`;
  return couponValueText(item.coupon_type, item.coupon_value);
}

async function handleShare(item: UserCoupon) {
  try {
    let code = item.share_code;
    if (!code) {
      const res = await couponApi.createShare(item.id);
      code = res.code;
    }
    const origin =
      typeof window !== 'undefined' && window.location ? window.location.origin : '';
    const link = origin ? `${origin}/h5/coupons/share/${code}` : code;
    uni.setClipboardData({
      data: link,
      success: () => uni.showToast({ title: t('分享链接已复制'), icon: 'none' }),
    });
    load();
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

async function handleGift(item: UserCoupon) {
  try {
    await couponApi.redeemGift(item.id);
    uni.showToast({ title: t('赠桶已到账'), icon: 'success' });
    load();
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

function formatDateTime(value?: string | null): string {
  if (!value) return '';
  return value.replace('T', ' ').slice(0, 16);
}

function goCenter() {
  uni.navigateTo({ url: '/pages/coupon/center' });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.tabs {
  display: flex;
  background: #fff;
  border-radius: 16rpx;
  padding: 12rpx 8rpx;
  margin-bottom: 20rpx;
}
.tab {
  flex: 1;
  text-align: center;
  font-size: 26rpx;
  color: #666;
  padding: 14rpx 0;
  border-radius: 10rpx;
}
.tab.active {
  color: #ff5000;
  font-weight: 600;
  background: #fff5ef;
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
.coupon-card.inactive .coupon-value,
.coupon-card.inactive .coupon-name {
  color: #999;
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
  padding-right: 90rpx;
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
.coupon-expire,
.coupon-order {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #bbb;
}
.coupon-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12rpx;
  margin-top: 12rpx;
}
.coupon-btn {
  padding: 8rpx 20rpx;
  border-radius: 24rpx;
  border: 1rpx solid #ff5000;
  color: #ff5000;
  font-size: 22rpx;
}
.coupon-btn.gift {
  border-color: #389e0d;
  color: #389e0d;
}
.coupon-status {
  position: absolute;
  right: 20rpx;
  top: 24rpx;
  padding: 6rpx 16rpx;
  border-radius: 20rpx;
  font-size: 22rpx;
  background: #fff5ef;
  color: #ff5000;
}
.coupon-status.st-used {
  background: #f5f5f5;
  color: #999;
}
.coupon-status.st-expired {
  background: #f5f5f5;
  color: #bbb;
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
  font-size: 28rpx;
  color: #999;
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