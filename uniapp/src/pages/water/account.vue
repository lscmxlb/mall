<template>
  <view class="page">
    <view class="summary">
      <view class="summary-item">
        <text class="summary-value">{{ availableTickets }}</text>
        <text class="summary-label">可用水票</text>
      </view>
      <view class="summary-item summary-mid">
        <text class="summary-value">{{ summary?.deposit_balance?.remaining || 0 }}</text>
        <text class="summary-label">押桶数</text>
      </view>
      <view class="summary-item">
        <text class="summary-value">{{ owedBuckets }}</text>
        <text class="summary-label">待补桶</text>
      </view>
    </view>

    <view v-if="loading" class="loading-tip">加载中...</view>

    <template v-else>
      <view class="section">
        <view class="section-head">
          <text>水票账户</text>
          <text class="section-extra">{{ summary?.accounts.length || 0 }} 个</text>
        </view>
        <view v-if="!summary?.accounts.length" class="empty-tip">暂无有效水票，购买桶装水套餐后自动到账</view>
        <view v-for="item in summary?.accounts || []" :key="item.id" class="row-card">
          <view class="row-line">
            <text class="row-title">{{ item.product_name || '通用水票' }}</text>
            <text class="tag" :class="item.status === 1 ? 'tag-green' : 'tag-gray'">
              {{ item.status_display || (item.status === 1 ? '有效' : '已过期') }}
            </text>
          </view>
          <text class="row-sub">水票号 {{ item.ticket_no }}</text>
          <view class="row-metrics">
            <text>可用 {{ item.available_buckets }} 桶</text>
            <text>已用 {{ item.used_buckets }} 桶</text>
            <text>剩余 {{ item.remaining_buckets }} 桶</text>
          </view>
          <text class="row-sub">有效期至 {{ formatDate(item.valid_end) }}</text>
        </view>
      </view>

      <view v-if="summary?.credits.length" class="section">
        <view class="section-head">
          <text>信用额度</text>
          <text class="section-extra">可用 {{ creditBuckets }} 桶</text>
        </view>
        <view v-for="item in summary?.credits || []" :key="item.id" class="row-line row-pad">
          <text>{{ item.product_name || '通用额度' }}</text>
          <text class="blue">{{ item.available }} / {{ item.credit_total }} 桶</text>
        </view>
      </view>

      <view v-if="summary?.pending_debts.length" class="section">
        <view class="section-head">
          <text>待补桶</text>
          <text class="section-extra">{{ summary?.pending_debts.length }} 笔</text>
        </view>
        <view v-for="item in summary?.pending_debts || []" :key="item.id" class="row-line row-pad">
          <view>
            <text>{{ item.store_name || item.product_name || '欠桶记录' }}</text>
            <text class="row-sub block">{{ formatDate(item.created_at) }}</text>
          </view>
          <view class="right">
            <text class="red">{{ item.debt_buckets }} 桶</text>
            <text class="row-sub block">¥{{ item.debt_amount }}</text>
          </view>
        </view>
      </view>

      <view v-if="summary?.paid_deposits.length" class="section">
        <view class="section-head">
          <text>押金记录</text>
          <text class="section-extra">{{ summary?.paid_deposits.length }} 笔</text>
        </view>
        <view v-for="item in summary?.paid_deposits || []" :key="item.id" class="row-line row-pad">
          <text>{{ formatDate(item.created_at) }} · {{ item.deposit_count }} 桶</text>
          <text class="blue">¥{{ item.paid_amount }}</text>
        </view>
      </view>

      <view class="section">
        <view class="section-head"><text>最近水票流水</text></view>
        <view v-if="!summary?.recent_logs.length" class="empty-tip">暂无流水</view>
        <view v-for="item in summary?.recent_logs || []" :key="item.id" class="row-line row-pad">
          <view>
            <text>{{ item.type_display }}</text>
            <text class="row-sub block">{{ formatDateTime(item.created_at) }}</text>
          </view>
          <view class="right">
            <text :class="item.change_buckets >= 0 ? 'green' : 'red'">
              {{ item.change_buckets > 0 ? '+' : '' }}{{ item.change_buckets }}
            </text>
            <text class="row-sub block">{{ item.before_buckets }} → {{ item.after_buckets }}</text>
          </view>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { waterApi, type WaterSummary } from '@/api/water';

const summary = ref<WaterSummary | null>(null);
const loading = ref(false);

const availableTickets = computed(
  () => (summary.value?.accounts || []).reduce((sum, item) => sum + Number(item.available_buckets || 0), 0),
);
const owedBuckets = computed(
  () => (summary.value?.pending_debts || []).reduce((sum, item) => sum + Number(item.debt_buckets || 0), 0),
);
const creditBuckets = computed(
  () => (summary.value?.credits || []).reduce((sum, item) => sum + Number(item.available || 0), 0),
);

onShow(() => {
  if (!requireLogin()) return;
  load();
});

onPullDownRefresh(async () => {
  if (requireLogin()) await load();
  uni.stopPullDownRefresh();
});

async function load() {
  loading.value = true;
  try {
    summary.value = await waterApi.mySummary();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function formatDate(value?: string | null): string {
  return value ? value.slice(0, 10) : '-';
}

function formatDateTime(value?: string | null): string {
  return value ? value.replace('T', ' ').slice(0, 16) : '';
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 60rpx;
}
.summary {
  display: flex;
  background: linear-gradient(135deg, #4096ff 0%, #1677ff 100%);
  color: #fff;
  border-radius: 20rpx;
  padding: 36rpx 0;
}
.summary-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.summary-mid {
  border-left: 1rpx solid rgba(255, 255, 255, 0.25);
  border-right: 1rpx solid rgba(255, 255, 255, 0.25);
}
.summary-value {
  font-size: 44rpx;
  font-weight: 700;
}
.summary-label {
  margin-top: 8rpx;
  font-size: 24rpx;
  opacity: 0.85;
}
.section {
  margin-top: 20rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 30rpx;
  font-weight: 600;
  margin-bottom: 12rpx;
}
.section-extra {
  font-size: 24rpx;
  color: #999;
  font-weight: 400;
}
.row-card {
  padding: 20rpx 0;
  border-top: 1rpx solid #f2f2f2;
}
.row-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 27rpx;
}
.row-pad {
  padding: 18rpx 0;
  border-top: 1rpx solid #f2f2f2;
}
.row-title {
  font-weight: 600;
}
.row-sub {
  display: block;
  margin-top: 6rpx;
  font-size: 23rpx;
  color: #999;
}
.row-metrics {
  display: flex;
  gap: 28rpx;
  margin-top: 10rpx;
  font-size: 25rpx;
}
.right {
  text-align: right;
}
.block {
  display: block;
}
.blue {
  color: #1677ff;
}
.red {
  color: #cf1322;
}
.green {
  color: #389e0d;
}
.tag {
  font-size: 22rpx;
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
}
.tag-green {
  background: #f6ffed;
  color: #389e0d;
}
.tag-gray {
  background: #f5f5f5;
  color: #999;
}
.empty-tip,
.loading-tip {
  text-align: center;
  color: #999;
  font-size: 24rpx;
  padding: 20rpx 0;
}
.loading-tip {
  padding: 40rpx 0;
}
</style>