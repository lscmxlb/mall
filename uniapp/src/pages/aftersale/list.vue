<template>
  <view class="page">
    <scroll-view class="tabs" scroll-x>
      <view
        v-for="tab in TABS"
        :key="tab.key"
        class="tab"
        :class="{ active: activeTab === tab.key }"
        @click="switchTab(tab.key)"
      >
        <text>{{ $t(tab.label) }}</text>
      </view>
    </scroll-view>

    <view v-if="items.length" class="list">
      <view v-for="item in items" :key="item.id" class="card" @click="goDetail(item.id)">
        <view class="card-head">
          <text class="order-no">{{ item.order_number }}</text>
          <text class="status-tag" :class="'st-' + item.status">{{ item.status_display }}</text>
        </view>
        <view class="card-row">
          <text class="row-label">{{ $t("售后类型") }}</text>
          <text class="row-value">{{ item.type_display }}</text>
        </view>
        <view class="card-row">
          <text class="row-label">{{ $t("退款金额") }}</text>
          <text class="row-value amount">¥{{ Number(item.amount).toFixed(2) }}</text>
        </view>
        <text class="reason">{{ item.reason }}</text>
        <view class="card-foot">
          <text class="time">{{ item.created_at }}</text>
          <text class="link">{{ $t("查看进度") }} ›</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">📦</text>
      <text class="ph-title">{{ emptyTitle }}</text>
      <view class="ph-btn" @click="goOrders">{{ $t("去订单看看") }}</view>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { aftersaleApi, type AftersaleListItem } from '@/api/aftersale';
import { requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const TABS = [
  { key: '', label: '全部' },
  { key: 'pending', label: '待审核' },
  { key: 'waiting_return', label: '待退货' },
  { key: 'completed', label: '已完成' },
  { key: 'cancelled', label: '已取消' },
  { key: 'rejected', label: '已拒绝' },
] as const;

const activeTab = ref('');
const items = ref<AftersaleListItem[]>([]);
const loading = ref(false);

const emptyTitle = computed(() => {
  if (activeTab.value === 'pending') return t('暂无待审核的售后');
  if (activeTab.value === 'waiting_return') return t('暂无待退货的售后');
  if (activeTab.value === 'completed') return t('暂无已完成的售后');
  return t('暂无售后记录');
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
    const res = await aftersaleApi.list({
      status: activeTab.value || undefined,
      page_size: 50,
    });
    items.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: string) {
  if (activeTab.value === key) return;
  activeTab.value = key;
  items.value = [];
  load();
}

function goDetail(id: number) {
  uni.navigateTo({ url: `/pages/aftersale/detail?id=${id}` });
}

function goOrders() {
  uni.navigateTo({ url: '/pages/order/list' });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.tabs {
  white-space: nowrap;
  background: #fff;
  border-radius: 16rpx;
  padding: 12rpx 8rpx;
  margin-bottom: 20rpx;
}
.tab {
  display: inline-block;
  padding: 12rpx 28rpx;
  font-size: 26rpx;
  color: #666;
  border-radius: 24rpx;
}
.tab.active {
  color: #ff5000;
  background: #fff5ef;
  font-weight: 600;
}
.card {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 20rpx;
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 16rpx;
  border-bottom: 1rpx solid #f5f5f5;
}
.order-no {
  font-size: 26rpx;
  color: #333;
}
.status-tag {
  font-size: 22rpx;
  padding: 6rpx 16rpx;
  border-radius: 20rpx;
  background: #fff5ef;
  color: #ff5000;
}
.status-tag.st-completed {
  background: #f0f9f2;
  color: #07c160;
}
.status-tag.st-cancelled,
.status-tag.st-rejected {
  background: #f5f5f5;
  color: #999;
}
.card-row {
  display: flex;
  justify-content: space-between;
  padding-top: 14rpx;
  font-size: 26rpx;
}
.row-label {
  color: #999;
}
.row-value {
  color: #333;
}
.row-value.amount {
  color: #ff5000;
  font-weight: 600;
}
.reason {
  display: block;
  margin-top: 14rpx;
  font-size: 24rpx;
  color: #666;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.card-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 18rpx;
}
.time {
  font-size: 22rpx;
  color: #bbb;
}
.link {
  font-size: 24rpx;
  color: #ff5000;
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