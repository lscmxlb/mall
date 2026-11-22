<template>
  <view class="page">
    <!-- 评价摘要 -->
    <view v-if="summary" class="summary-card">
      <view class="summary-top">
        <view class="summary-score">
          <text class="score-value">{{ summary.avg_rating.toFixed(1) }}</text>
          <text class="score-label">{{ $t("综合评分") }}</text>
        </view>
        <view class="summary-meta">
          <view class="stars">
            <text v-for="star in 5" :key="star" class="star" :class="{ active: star <= Math.round(summary.avg_rating) }">★</text>
          </view>
          <text class="summary-count">{{ summary.total_reviews }} {{ $t("条评价") }} · {{ summary.with_image_count }} {{ $t("条带图") }}</text>
        </view>
      </view>
      <view class="dist">
        <view v-for="star in [5, 4, 3, 2, 1]" :key="star" class="dist-row">
          <text class="dist-label">{{ star }} {{ $t("星") }}</text>
          <view class="dist-bar">
            <view class="dist-fill" :style="{ width: distPercent(star) + '%' }" />
          </view>
          <text class="dist-count">{{ summary.rating_distribution[String(star)] || 0 }}</text>
        </view>
      </view>
    </view>

    <!-- 星级筛选 -->
    <scroll-view class="filters" scroll-x>
      <view
        v-for="option in FILTERS"
        :key="option.value"
        class="filter"
        :class="{ active: ratingFilter === option.value }"
        @click="switchFilter(option.value)"
      >
        <text>{{ option.label === '全部' ? $t('全部') : option.label + ' ' + $t('星') }}</text>
      </view>
    </scroll-view>

    <view v-if="reviews.length" class="list">
      <view v-for="item in reviews" :key="item.id" class="review-card">
        <view class="review-head">
          <view class="avatar">{{ (item.user_name || '匿').slice(0, 1).toUpperCase() }}</view>
          <view class="review-user">
            <text class="user-name">{{ item.user_name || $t("匿名用户") }}</text>
            <view class="stars small">
              <text v-for="star in 5" :key="star" class="star" :class="{ active: star <= item.rating }">★</text>
            </view>
          </view>
          <text class="review-time">{{ formatTime(item.created_at) }}</text>
        </view>
        <text v-if="item.content" class="review-content">{{ item.content }}</text>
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
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-title">{{ $t("暂无评价") }}</text>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
    <view v-else-if="reviews.length && !hasMore" class="loading-tip">{{ $t("没有更多了") }}</view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad, onPullDownRefresh, onReachBottom } from '@dcloudio/uni-app';
import {
  reviewApi,
  type ProductReviewSummary,
  type Review,
} from '@/api/review';
import { mediaUrl } from '@/api/product';
import { t } from '@/i18n';

const FILTERS = [
  { label: '全部', value: 0 },
  { label: '5', value: 5 },
  { label: '4', value: 4 },
  { label: '3', value: 3 },
  { label: '2', value: 2 },
  { label: '1', value: 1 },
];

const PAGE_SIZE = 10;
const summary = ref<ProductReviewSummary | null>(null);
const reviews = ref<Review[]>([]);
const ratingFilter = ref(0);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);
let productId = 0;

onLoad((options?: Record<string, string>) => {
  productId = Number(options?.product_id || options?.id || 0);
  if (options?.title) {
    uni.setNavigationBarTitle({ title: decodeURIComponent(options.title) });
  }
  loadSummary();
  reload();
});

onPullDownRefresh(async () => {
  await Promise.all([loadSummary(), reload()]);
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) loadMore();
});

function distPercent(star: number): number {
  const total = summary.value?.total_reviews || 0;
  if (!total) return 0;
  const count = summary.value?.rating_distribution[String(star)] || 0;
  return Math.round((count / total) * 100);
}

async function loadSummary() {
  if (!productId) return;
  try {
    summary.value = await reviewApi.productSummary(productId);
  } catch {
    summary.value = null;
  }
}

async function reload() {
  page.value = 1;
  hasMore.value = true;
  reviews.value = [];
  await loadPage();
}

async function loadMore() {
  page.value += 1;
  await loadPage();
}

async function loadPage() {
  if (!productId || loading.value) return;
  loading.value = true;
  try {
    const res = await reviewApi.productReviews(productId, {
      page: page.value,
      page_size: PAGE_SIZE,
      rating: ratingFilter.value || undefined,
    });
    const results = res.results || [];
    reviews.value = page.value === 1 ? results : [...reviews.value, ...results];
    hasMore.value = reviews.value.length < (res.count || 0);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchFilter(value: number) {
  if (ratingFilter.value === value) return;
  ratingFilter.value = value;
  reload();
}

function formatTime(value: string): string {
  return (value || '').replace('T', ' ').slice(0, 16);
}

function preview(item: Review, index: number) {
  const urls = item.image_urls.map((url) => mediaUrl(url)).filter(Boolean);
  if (!urls.length) return;
  uni.previewImage({ urls, current: urls[index] });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.summary-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  margin-bottom: 20rpx;
}
.summary-top {
  display: flex;
  align-items: center;
  padding-bottom: 20rpx;
  border-bottom: 1rpx solid #f5f5f5;
}
.summary-score {
  width: 180rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.score-value {
  font-size: 56rpx;
  font-weight: 700;
  color: #ff5000;
  line-height: 1.1;
}
.score-label {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
}
.summary-meta {
  flex: 1;
  margin-left: 12rpx;
  display: flex;
  flex-direction: column;
}
.stars {
  display: flex;
}
.star {
  font-size: 32rpx;
  color: #ddd;
  margin-right: 6rpx;
}
.star.active {
  color: #ffb400;
}
.stars.small .star {
  font-size: 24rpx;
  margin-right: 4rpx;
}
.summary-count {
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #999;
}
.dist {
  margin-top: 18rpx;
}
.dist-row {
  display: flex;
  align-items: center;
  padding: 6rpx 0;
}
.dist-label {
  width: 70rpx;
  font-size: 22rpx;
  color: #999;
}
.dist-bar {
  flex: 1;
  height: 12rpx;
  border-radius: 6rpx;
  background: #f3f3f3;
  margin: 0 16rpx;
  overflow: hidden;
}
.dist-fill {
  height: 100%;
  border-radius: 6rpx;
  background: #ffb400;
}
.dist-count {
  width: 60rpx;
  text-align: right;
  font-size: 22rpx;
  color: #999;
}
.filters {
  white-space: nowrap;
  margin-bottom: 20rpx;
}
.filter {
  display: inline-block;
  padding: 12rpx 28rpx;
  margin-right: 12rpx;
  border-radius: 24rpx;
  background: #fff;
  font-size: 24rpx;
  color: #666;
}
.filter.active {
  background: #fff5ef;
  color: #ff5000;
  font-weight: 600;
}
.review-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 20rpx;
}
.review-head {
  display: flex;
  align-items: center;
}
.avatar {
  width: 64rpx;
  height: 64rpx;
  border-radius: 50%;
  background: #ffe7da;
  color: #ff5000;
  font-size: 28rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.review-user {
  flex: 1;
  margin-left: 16rpx;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.user-name {
  font-size: 26rpx;
  color: #333;
}
.review-time {
  font-size: 22rpx;
  color: #bbb;
  flex-shrink: 0;
  margin-left: 16rpx;
}
.review-content {
  display: block;
  margin-top: 16rpx;
  font-size: 26rpx;
  color: #333;
  line-height: 40rpx;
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
.placeholder {
  display: flex;
  justify-content: center;
  padding: 120rpx 0;
}
.ph-title {
  font-size: 28rpx;
  color: #999;
}
.loading-tip {
  text-align: center;
  padding: 32rpx;
  font-size: 24rpx;
  color: #bbb;
}
</style>