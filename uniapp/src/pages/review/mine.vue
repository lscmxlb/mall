<template>
  <view class="page">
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

    <view v-if="reviews.length" class="list">
      <view v-for="item in reviews" :key="item.id" class="card">
        <view class="card-head">
          <text class="product-name" @click="goProduct(item)">{{ item.product_name || $t("商品") }}</text>
          <text class="status-tag" :class="'st-' + item.status">{{ item.status_display }}</text>
        </view>
        <view class="stars">
          <text v-for="star in 5" :key="star" class="star" :class="{ active: star <= item.rating }">★</text>
        </view>
        <text v-if="item.content" class="content">{{ item.content }}</text>
        <text v-else class="content empty-content">{{ $t("未填写文字评价") }}</text>
        <view v-if="item.image_urls.length" class="images">
          <image
            v-for="(url, index) in item.image_urls"
            :key="index"
            class="image-item"
            :src="mediaUrl(url)"
            mode="aspectFill"
            @click="preview(item, index)"
          />
        </view>
        <view v-if="item.merchant_reply" class="reply">
          <text class="reply-label">{{ $t("商家回复") }}：</text>
          <text class="reply-text">{{ item.merchant_reply }}</text>
        </view>
        <view class="card-foot">
          <text class="order-no">{{ $t("订单") }} {{ item.order_number }}</text>
          <text class="time">{{ formatTime(item.created_at) }}</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">💬</text>
      <text class="ph-title">{{ emptyTitle }}</text>
      <view class="ph-btn" @click="goOrders">{{ $t("去订单评价") }}</view>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { reviewApi, type Review } from '@/api/review';
import { mediaUrl } from '@/api/product';
import { requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const TABS = [
  { key: '', label: '全部' },
  { key: 'pending_review', label: '待审核' },
  { key: 'published', label: '已发布' },
] as const;

const activeTab = ref('');
const reviews = ref<Review[]>([]);
const loading = ref(false);

const emptyTitle = computed(() => {
  if (activeTab.value === 'pending_review') return t('暂无待审核的评价');
  if (activeTab.value === 'published') return t('暂无已发布的评价');
  return t('暂无评价记录');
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
    const res = await reviewApi.mine({
      status: activeTab.value || undefined,
      page_size: 50,
    });
    reviews.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: string) {
  if (activeTab.value === key) return;
  activeTab.value = key;
  reviews.value = [];
  load();
}

function formatTime(value: string): string {
  return (value || '').replace('T', ' ').slice(0, 16);
}

function preview(item: Review, index: number) {
  const urls = item.image_urls.map((url) => mediaUrl(url)).filter(Boolean);
  if (!urls.length) return;
  uni.previewImage({ urls, current: urls[index] });
}

function goProduct(item: Review) {
  if (!item.product) return;
  uni.navigateTo({ url: `/pages/product/detail?id=${item.product}` });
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
}
.product-name {
  font-size: 28rpx;
  color: #333;
  font-weight: 600;
  flex: 1;
  margin-right: 20rpx;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.status-tag {
  font-size: 22rpx;
  padding: 6rpx 16rpx;
  border-radius: 20rpx;
  background: #fff5ef;
  color: #ff5000;
  flex-shrink: 0;
}
.status-tag.st-published {
  background: #f0f9f2;
  color: #07c160;
}
.status-tag.st-hidden {
  background: #f5f5f5;
  color: #999;
}
.stars {
  margin-top: 12rpx;
  display: flex;
}
.star {
  font-size: 30rpx;
  color: #ddd;
  margin-right: 6rpx;
}
.star.active {
  color: #ffb400;
}
.content {
  display: block;
  margin-top: 14rpx;
  font-size: 26rpx;
  color: #333;
  line-height: 40rpx;
}
.empty-content {
  color: #bbb;
}
.images {
  display: flex;
  flex-wrap: wrap;
  margin-top: 14rpx;
}
.image-item {
  width: 150rpx;
  height: 150rpx;
  border-radius: 12rpx;
  margin: 0 12rpx 12rpx 0;
  background: #f5f5f5;
}
.reply {
  margin-top: 14rpx;
  padding: 16rpx;
  background: #fafafa;
  border-radius: 10rpx;
  font-size: 24rpx;
  line-height: 36rpx;
}
.reply-label {
  color: #ff5000;
}
.reply-text {
  color: #666;
}
.card-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16rpx;
}
.order-no,
.time {
  font-size: 22rpx;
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