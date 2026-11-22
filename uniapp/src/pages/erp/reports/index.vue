<template>
  <view class="page">
    <view class="period-bar">
      <view class="period-chips">
        <text
          v-for="chip in PERIODS"
          :key="chip"
          class="period-chip"
          :class="{ active: days === chip }"
          @click="switchDays(chip)"
        >{{ chip }}{{ $t("天") }}</text>
      </view>
      <text v-if="data" class="generated">{{ data.period?.start }} ~ {{ data.period?.end }}</text>
    </view>

    <view v-if="data" class="sections">
      <view v-if="data.sales" class="section">
        <view class="section-head">
          <text class="section-title">{{ $t("销售") }}</text>
          <text class="section-note">{{ $t("近") }} {{ data.period?.days }} {{ $t("天") }}</text>
        </view>
        <view class="kpi-row">
          <view class="kpi main">
            <text class="kpi-num">¥ {{ data.sales.amount }}</text>
            <text class="kpi-label">{{ $t("期间销售额") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">{{ data.sales.count }}</text>
            <text class="kpi-label">{{ $t("有效订单") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">¥ {{ data.sales.today_amount }}</text>
            <text class="kpi-label">{{ $t("今日销售") }}</text>
          </view>
        </view>
        <view class="trend">
          <view v-for="point in data.sales.trend" :key="point.date" class="trend-item">
            <view class="trend-bar-wrap">
              <view class="trend-bar" :style="{ height: barHeight(point.amount) }" />
            </view>
            <text class="trend-date">{{ point.date.slice(5) }}</text>
          </view>
        </view>
        <view class="trend-legend">
          <text class="legend-text">{{ $t("近 7 天销售趋势") }}</text>
          <text class="legend-max">¥ {{ trendMax }}</text>
        </view>
      </view>

      <view v-if="data.purchase" class="section">
        <view class="section-head">
          <text class="section-title">{{ $t("采购") }}</text>
        </view>
        <view class="kpi-row">
          <view class="kpi main">
            <text class="kpi-num">¥ {{ data.purchase.amount }}</text>
            <text class="kpi-label">{{ $t("期间采购额") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">{{ data.purchase.count }}</text>
            <text class="kpi-label">{{ $t("有效采购单") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">{{ data.purchase.pending_receipt }}</text>
            <text class="kpi-label">{{ $t("待收货") }}</text>
          </view>
        </view>
        <text class="section-foot">{{ $t("今日采购") }} ¥ {{ data.purchase.today_amount }}</text>
      </view>

      <view v-if="data.finance" class="section">
        <view class="section-head">
          <text class="section-title">{{ $t("应收应付") }}</text>
        </view>
        <view class="finance-row">
          <view class="finance-card">
            <text class="finance-label">{{ $t("应收未收") }}</text>
            <text class="finance-num">¥ {{ data.finance.receivable_outstanding }}</text>
            <view class="finance-meta">
              <text>{{ data.finance.receivable_count }} {{ $t("笔") }}</text>
              <text v-if="data.finance.receivable_overdue" class="overdue">
                {{ $t("逾期") }} {{ data.finance.receivable_overdue }}
              </text>
            </view>
          </view>
          <view class="finance-card payable">
            <text class="finance-label">{{ $t("应付未付") }}</text>
            <text class="finance-num">¥ {{ data.finance.payable_outstanding }}</text>
            <view class="finance-meta">
              <text>{{ data.finance.payable_count }} {{ $t("笔") }}</text>
              <text v-if="data.finance.payable_overdue" class="overdue">
                {{ $t("逾期") }} {{ data.finance.payable_overdue }}
              </text>
            </view>
          </view>
        </view>
      </view>

      <view v-if="data.inventory" class="section">
        <view class="section-head">
          <text class="section-title">{{ $t("库存") }}</text>
          <text class="section-link" @click="goStock">{{ $t("查看库存") }} ›</text>
        </view>
        <view class="kpi-row">
          <view class="kpi">
            <text class="kpi-num">{{ data.inventory.total_quantity }}</text>
            <text class="kpi-label">{{ $t("在库") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">{{ data.inventory.available_quantity }}</text>
            <text class="kpi-label">{{ $t("可用") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num">{{ data.inventory.locked_quantity }}</text>
            <text class="kpi-label">{{ $t("锁定") }}</text>
          </view>
          <view class="kpi">
            <text class="kpi-num" :class="{ warn: data.inventory.low_stock_count > 0 }">
              {{ data.inventory.low_stock_count }}
            </text>
            <text class="kpi-label">{{ $t("低库存") }}</text>
          </view>
        </view>
        <text v-if="data.inventory.stock_value_visible" class="section-foot">
          {{ $t("库存金额") }} ¥ {{ data.inventory.stock_value }}
        </text>

        <view v-if="data.inventory.low_stock_items?.length" class="low-list">
          <text class="low-title">{{ $t("低库存预警") }}</text>
          <view
            v-for="item in data.inventory.low_stock_items"
            :key="item.id"
            class="low-item"
            @click="goLowStock(item.sku_code)"
          >
            <view class="low-main">
              <text class="low-name">{{ item.product_title }}</text>
              <text class="low-meta">{{ item.sku_code }} · {{ item.warehouse_name }}</text>
            </view>
            <text class="low-qty">{{ item.quantity }} / {{ item.min_quantity }}</text>
          </view>
        </view>
      </view>

      <view v-if="data.approvals || data.tickets" class="section">
        <view class="section-head">
          <text class="section-title">{{ $t("待办") }}</text>
        </view>
        <view v-if="data.approvals" class="todo-row" @click="goApprovals">
          <text class="todo-label">{{ $t("待我审批") }}</text>
          <view class="todo-right">
            <text class="todo-num">{{ data.approvals.pending }}</text>
            <text class="todo-arrow">›</text>
          </view>
        </view>
        <view v-if="data.tickets" class="todo-row" @click="goTickets">
          <text class="todo-label">{{ $t("服务工单") }}</text>
          <view class="todo-right">
            <text class="todo-meta">{{ $t("处理中") }} {{ data.tickets.open }}</text>
            <text v-if="data.tickets.overdue" class="todo-meta danger">
              {{ $t("超时") }} {{ data.tickets.overdue }}
            </text>
            <text class="todo-meta">{{ $t("我的") }} {{ data.tickets.mine }}</text>
            <text class="todo-arrow">›</text>
          </view>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">报</text>
      <text class="ph-title">{{ errorMessage || $t("暂无可查看的报表数据") }}</text>
      <text class="ph-retry" @click="load()">{{ $t("重新加载") }}</text>
    </view>

    <view v-if="loading" class="loading">{{ $t("统计中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpReportSummary } from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const PERIODS = [7, 30, 90] as const;

const days = ref<number>(30);
const data = ref<ErpReportSummary | null>(null);
const loading = ref(false);
const errorMessage = ref('');

const trendMax = computed(() => {
  const trend = data.value?.sales?.trend || [];
  const max = trend.reduce((acc, point) => Math.max(acc, Number(point.amount) || 0), 0);
  return formatMoney(max);
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  load();
});

onPullDownRefresh(async () => {
  await load(true);
  uni.stopPullDownRefresh();
});

async function load(silent = false) {
  if (loading.value) return;
  loading.value = !silent;
  errorMessage.value = '';
  try {
    data.value = await erpApi.reportSummary(days.value);
  } catch (err) {
    data.value = null;
    if (getErpToken()) {
      errorMessage.value = (err as Error).message || t('报表加载失败');
    }
  } finally {
    loading.value = false;
  }
}

function switchDays(value: number) {
  if (days.value === value || loading.value) return;
  days.value = value;
  data.value = null;
  load();
}

function barHeight(amount: string) {
  const trend = data.value?.sales?.trend || [];
  const max = trend.reduce((acc, point) => Math.max(acc, Number(point.amount) || 0), 0);
  const value = Number(amount) || 0;
  if (!max) return '4rpx';
  return `${Math.max(6, Math.round((value / max) * 120))}rpx`;
}

function formatMoney(value: number) {
  if (!Number.isFinite(value)) return '0.00';
  return value.toFixed(2);
}

function goStock() {
  uni.navigateTo({ url: '/pages/erp/inventory/stock' });
}

function goLowStock(skuCode: string) {
  uni.navigateTo({
    url: `/pages/erp/inventory/stock?q=${encodeURIComponent(skuCode)}`,
  });
}

function goApprovals() {
  uni.navigateTo({ url: '/pages/erp/approvals/index' });
}

function goTickets() {
  uni.navigateTo({ url: '/pages/erp/tickets/index' });
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 40rpx;
  background: #f2f4f8;
}
.period-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20rpx 24rpx;
  background: #fff;
  border-bottom: 1rpx solid #f0f2f5;
}
.period-chips {
  display: flex;
}
.period-chip {
  margin-right: 14rpx;
  padding: 8rpx 24rpx;
  border-radius: 999rpx;
  background: #f2f4f8;
  color: #5f6b7d;
  font-size: 24rpx;
}
.period-chip.active {
  background: #eef3ff;
  color: #2f54eb;
  font-weight: 600;
}
.generated {
  font-size: 20rpx;
  color: #a6aebb;
}
.sections {
  padding: 20rpx 24rpx 0;
}
.section {
  padding: 24rpx;
  margin-bottom: 20rpx;
  border-radius: 18rpx;
  background: #fff;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.section-title {
  font-size: 30rpx;
  font-weight: 600;
  color: #1f2a44;
}
.section-note {
  font-size: 22rpx;
  color: #a6aebb;
}
.section-link {
  font-size: 24rpx;
  color: #2f54eb;
}
.section-foot {
  display: block;
  margin-top: 14rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.kpi-row {
  display: flex;
  margin-top: 20rpx;
}
.kpi {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.kpi.main .kpi-num {
  color: #2f54eb;
}
.kpi-num {
  font-size: 34rpx;
  font-weight: 700;
  color: #1f2a44;
}
.kpi-num.warn {
  color: #ff4d4f;
}
.kpi-label {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #9aa4b5;
}
.trend {
  display: flex;
  align-items: flex-end;
  margin-top: 24rpx;
  height: 150rpx;
}
.trend-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.trend-bar-wrap {
  flex: 1;
  width: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.trend-bar {
  width: 26rpx;
  border-radius: 8rpx 8rpx 0 0;
  background: linear-gradient(180deg, #7c96ff, #2f54eb);
}
.trend-date {
  margin-top: 8rpx;
  font-size: 18rpx;
  color: #a6aebb;
}
.trend-legend {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10rpx;
}
.legend-text {
  font-size: 20rpx;
  color: #9aa4b5;
}
.legend-max {
  font-size: 20rpx;
  color: #7c96ff;
}
.finance-row {
  display: flex;
  margin-top: 20rpx;
}
.finance-card {
  flex: 1;
  padding: 20rpx;
  border-radius: 14rpx;
  background: #f7f9ff;
}
.finance-card.payable {
  margin-left: 16rpx;
  background: #fffaf5;
}
.finance-label {
  font-size: 22rpx;
  color: #8a94a6;
}
.finance-num {
  display: block;
  margin-top: 10rpx;
  font-size: 32rpx;
  font-weight: 700;
  color: #1f2a44;
}
.finance-meta {
  display: flex;
  align-items: center;
  margin-top: 8rpx;
  font-size: 20rpx;
  color: #9aa4b5;
}
.overdue {
  margin-left: 14rpx;
  color: #ff4d4f;
}
.low-list {
  margin-top: 20rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid #f5f7fb;
}
.low-title {
  font-size: 22rpx;
  color: #d46b08;
}
.low-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14rpx 0;
  border-bottom: 1rpx solid #f7f9fc;
}
.low-item:last-child {
  border-bottom: none;
}
.low-main {
  flex: 1;
  min-width: 0;
}
.low-name {
  font-size: 24rpx;
  color: #1f2a44;
}
.low-meta {
  display: block;
  margin-top: 4rpx;
  font-size: 20rpx;
  color: #a6aebb;
}
.low-qty {
  margin-left: 16rpx;
  font-size: 24rpx;
  color: #ff4d4f;
}
.todo-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20rpx 0;
  border-bottom: 1rpx solid #f5f7fb;
}
.todo-row:last-child {
  border-bottom: none;
}
.todo-label {
  font-size: 26rpx;
  color: #1f2a44;
}
.todo-right {
  display: flex;
  align-items: center;
}
.todo-num {
  font-size: 30rpx;
  font-weight: 700;
  color: #2f54eb;
}
.todo-meta {
  margin-left: 16rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.todo-meta.danger {
  color: #ff4d4f;
}
.todo-arrow {
  margin-left: 12rpx;
  font-size: 28rpx;
  color: #c3cad6;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 160rpx 40rpx;
}
.ph-icon {
  width: 120rpx;
  height: 120rpx;
  border-radius: 50%;
  background: #e7ecf5;
  color: #9aa4b5;
  font-size: 44rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.ph-title {
  margin-top: 24rpx;
  font-size: 26rpx;
  color: #9aa4b5;
  text-align: center;
  line-height: 1.6;
}
.ph-retry {
  margin-top: 20rpx;
  font-size: 24rpx;
  color: #2f54eb;
}
.loading {
  padding: 40rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #9aa4b5;
}
</style>
