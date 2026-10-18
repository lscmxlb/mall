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

    <!-- 订单列表 -->
    <view v-if="items.length > 0" class="list">
      <view v-for="order in items" :key="order.id" class="order-card" @click="goDetail(order.id)">
        <view class="card-head">
          <text class="order-no">{{ order.order_number }}</text>
          <text class="status" :class="'st-' + order.status">{{ statusLabel(order.status) }}</text>
        </view>
        <view class="card-body">
          <text class="goods-count">{{ $t("共") }} {{ order.items_count }} {{ $t("件商品") }}</text>
          <text class="amount">¥{{ Number(order.final_amount).toFixed(2) }}</text>
        </view>
        <view class="card-foot">
          <text class="time">{{ formatTime(order.created_at) }}</text>
          <view class="card-actions">
            <view
              v-if="order.status === 'pending'"
              class="card-btn"
              @click.stop="handlePay(order)"
            >
              {{ $t("去支付") }}
            </view>
            <view
              v-if="order.status === 'shipped'"
              class="card-btn"
              @click.stop="handleConfirm(order)"
            >
              {{ $t("确认收货") }}
            </view>
          </view>
        </view>
      </view>
      <view v-if="!hasMore" class="list-end">{{ $t("没有更多订单了") }}</view>
      <view v-else-if="loadingMore" class="list-end">{{ $t("加载中…") }}</view>
    </view>

    <!-- 空态 -->
    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">📦</text>
      <text class="ph-title">{{ $t("暂无订单") }}</text>
      <text class="ph-desc">{{ $t("快去挑选喜欢的商品吧") }}</text>
      <button class="ph-btn" size="mini" @click="goShopping">{{ $t("去逛逛") }}</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { orderApi, payOrderConfirm, pickPayChannel, statusLabel, type Order } from '@/api/order';
import { t } from '@/i18n';

const TABS = [
  { key: '', label: '全部' },
  { key: 'pending', label: '待付款' },
  { key: 'confirmed', label: '待发货' },
  { key: 'shipped', label: '待收货' },
  { key: 'delivered', label: '已完成' },
] as const;

const PAGE_SIZE = 10;

const activeTab = ref('');
const items = ref<Order[]>([]);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);
const loadingMore = ref(false);

onShow(() => {
  if (!requireLogin()) return;
  reload();
});

onPullDownRefresh(async () => {
  await reload();
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loadingMore.value) {
    loadMore();
  }
});

async function reload() {
  page.value = 1;
  loading.value = true;
  try {
    const res = await orderApi.getList({
      page: 1,
      page_size: PAGE_SIZE,
      ...(activeTab.value ? { status: activeTab.value } : {}),
    });
    items.value = res.results || [];
    hasMore.value = items.value.length < res.count;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

async function loadMore() {
  loadingMore.value = true;
  try {
    const next = page.value + 1;
    const res = await orderApi.getList({
      page: next,
      page_size: PAGE_SIZE,
      ...(activeTab.value ? { status: activeTab.value } : {}),
    });
    items.value = [...items.value, ...(res.results || [])];
    page.value = next;
    hasMore.value = items.value.length < res.count;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loadingMore.value = false;
  }
}

function switchTab(key: string) {
  if (activeTab.value === key) return;
  activeTab.value = key;
  items.value = [];
  hasMore.value = true;
  reload();
}

function formatTime(value: string): string {
  return (value || '').replace('T', ' ').slice(0, 16);
}

async function handlePay(order: Order) {
  const channel = await pickPayChannel();
  if (!channel) return;
  try {
    const message = await payOrderConfirm(order.id, channel);
    uni.showToast({ title: message, icon: 'success' });
    reload();
  } catch (e) {
    const msg = (e as Error).message || t('支付失败');
    uni.showToast({ title: msg, icon: 'none' });
  }
}

function handleConfirm(order: Order) {
  uni.showModal({
    title: t('确认收货'),
    content: t('确认已收到商品吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await orderApi.complete(order.id);
        uni.showToast({ title: t('已确认收货'), icon: 'success' });
        reload();
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      }
    },
  });
}

function goDetail(id: number) {
  uni.navigateTo({ url: `/pages/order/detail?id=${id}` });
}

function goShopping() {
  uni.switchTab({ url: '/pages/index/index' });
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
.order-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 20rpx;
}
.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.order-no {
  font-size: 26rpx;
  color: #333;
}
.status {
  font-size: 26rpx;
  color: #ff5000;
}
.status.st-delivered,
.status.st-cancelled {
  color: #999;
}
.status.st-confirmed {
  color: #1677ff;
}
.status.st-shipped {
  color: #07c160;
}
.card-body {
  margin-top: 20rpx;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.goods-count {
  font-size: 26rpx;
  color: #666;
}
.amount {
  font-size: 30rpx;
  font-weight: 600;
  color: #333;
}
.card-foot {
  margin-top: 20rpx;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.time {
  font-size: 22rpx;
  color: #bbb;
}
.card-actions {
  display: flex;
}
.card-btn {
  margin-left: 16rpx;
  padding: 10rpx 28rpx;
  border: 2rpx solid #ff5000;
  color: #ff5000;
  font-size: 24rpx;
  border-radius: 30rpx;
}
.list-end {
  text-align: center;
  font-size: 24rpx;
  color: #bbb;
  padding: 20rpx 0 40rpx;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 200rpx;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 24rpx;
  font-size: 32rpx;
  font-weight: 600;
}
.ph-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.ph-btn {
  margin-top: 24rpx;
  background: #ff5000;
  color: #fff;
  font-size: 26rpx;
}
</style>
