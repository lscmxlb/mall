<template>
  <view class="page">
    <view class="summary">
      <text class="summary-value">{{ data?.points_balance || 0 }}</text>
      <text class="summary-label">可用积分</text>
    </view>

    <view v-if="loading" class="loading-tip">加载中...</view>

    <template v-else>
      <view class="section">
        <view class="section-head">
          <text>兑换套餐</text>
          <text class="section-extra">{{ data?.rules.length || 0 }} 项</text>
        </view>
        <view v-if="!data?.rules.length" class="empty-tip">暂无可兑换套餐</view>
        <view v-for="rule in data?.rules || []" :key="rule.id" class="row-card">
          <view class="row-line">
            <view>
              <text class="row-title">{{ rule.name }}</text>
              <text class="row-sub">
                {{ rule.product_name || '水票' }} · {{ rule.buckets }} 桶
                <text v-if="rule.daily_limit > 0"> · 每日限 {{ rule.daily_limit }} 次</text>
              </text>
            </view>
            <view class="right">
              <text class="orange">{{ rule.points_cost }} 积分</text>
              <button
                class="mini-btn"
                :disabled="(data?.points_balance || 0) < rule.points_cost || exchanging === rule.id"
                @click="exchange(rule.id)"
              >
                {{ (data?.points_balance || 0) < rule.points_cost ? '积分不足' : '立即兑换' }}
              </button>
            </view>
          </view>
        </view>
      </view>

      <view class="section">
        <view class="section-head">
          <text>兑换记录</text>
          <text class="section-extra">{{ data?.records.length || 0 }} 条</text>
        </view>
        <view v-if="!data?.records.length" class="empty-tip">暂无兑换记录</view>
        <view v-for="record in data?.records || []" :key="record.id" class="row-line row-pad">
          <view>
            <text>{{ record.rule_name }} · {{ record.buckets }} 桶</text>
            <text class="row-sub block">{{ formatTime(record.created_at) }}</text>
          </view>
          <view class="right">
            <text :class="record.status === 1 ? 'green' : record.status === 2 ? 'red' : 'orange'">
              {{ record.status_display || statusText(record.status) }}
            </text>
            <text class="row-sub block">-{{ record.points_cost }} 积分</text>
          </view>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { waterApi, type AdExchangePayload } from '@/api/water';

const data = ref<AdExchangePayload | null>(null);
const loading = ref(false);
const exchanging = ref<number | null>(null);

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
    data.value = await waterApi.adExchange();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

async function exchange(ruleId: number) {
  exchanging.value = ruleId;
  try {
    await waterApi.exchangeAdPoints(ruleId);
    uni.showToast({ title: '兑换成功，水票已到账', icon: 'success' });
    await load();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  } finally {
    exchanging.value = null;
  }
}

function statusText(status: number) {
  if (status === 1) return '兑换成功';
  if (status === 2) return '兑换失败';
  return '待处理';
}

function formatTime(value?: string | null) {
  return value ? value.replace('T', ' ').slice(0, 16) : '-';
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 60rpx;
}
.summary {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: linear-gradient(135deg, #4096ff 0%, #1677ff 100%);
  color: #fff;
  border-radius: 20rpx;
  padding: 36rpx 0;
}
.summary-value {
  font-size: 52rpx;
  font-weight: 700;
}
.summary-label {
  margin-top: 8rpx;
  font-size: 24rpx;
  opacity: 0.85;
}
.loading-tip,
.empty-tip {
  padding: 24rpx 0;
  text-align: center;
  color: #999;
  font-size: 26rpx;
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
  padding: 18rpx 0;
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
  display: block;
  font-weight: 600;
}
.row-sub {
  display: block;
  margin-top: 4rpx;
  font-size: 23rpx;
  color: #999;
}
.right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.block {
  display: block;
}
.orange {
  color: #fa8c16;
  font-weight: 600;
}
.green {
  color: #389e0d;
}
.red {
  color: #cf1322;
}
.mini-btn {
  margin: 8rpx 0 0;
  padding: 0 20rpx;
  height: 52rpx;
  line-height: 52rpx;
  font-size: 22rpx;
  color: #fff;
  background: #1677ff;
  border-radius: 26rpx;
}
.mini-btn[disabled] {
  background: #d9d9d9;
  color: #fff;
}
</style>