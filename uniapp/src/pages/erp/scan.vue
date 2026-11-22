<template>
  <view class="page">
    <view class="panel">
      <text class="panel-title">{{ $t("扫码识别") }}</text>
      <text class="panel-sub">{{ $t("支持物料条码、批次、库位、仓库、订单与工单编码") }}</text>
      <view class="input-row">
        <input
          v-model="code"
          class="input"
          :placeholder="$t('输入或粘贴编码')"
          confirm-type="search"
          @confirm="resolve"
        />
        <!-- #ifndef H5 -->
        <view class="btn-scan" @click="doScan">{{ $t("扫一扫") }}</view>
        <!-- #endif -->
      </view>
      <button class="btn-primary" :disabled="loading" @click="resolve">
        {{ loading ? $t("识别中...") : $t("识别编码") }}
      </button>
    </view>

    <view v-if="result" class="result">
      <view class="result-head">
        <text class="type-tag" :class="'t-' + result.type">{{ result.type_label }}</text>
        <text class="result-code">{{ result.code }}</text>
      </view>
      <text class="result-title">{{ result.title }}</text>
      <text class="result-sub">{{ result.subtitle }}</text>

      <view v-if="dataRows.length" class="rows">
        <view v-for="row in dataRows" :key="row.key" class="row">
          <text class="row-label">{{ row.label }}</text>
          <text class="row-value">{{ row.value }}</text>
        </view>
      </view>

      <view v-if="result.type !== 'unknown' && result.route" class="result-actions">
        <button class="btn-primary" @click="openRoute">{{ routeActionLabel }}</button>
      </view>
      <view v-else-if="result.type !== 'unknown'" class="result-note">
        {{ $t("识别成功，请按编码进入对应业务页处理") }}
      </view>
      <view v-else class="result-note">{{ $t("未匹配到业务对象，请确认编码是否正确") }}</view>
    </view>

    <view v-if="history.length" class="history">
      <view class="history-head">
        <text class="history-title">{{ $t("最近识别") }}</text>
        <text class="history-clear" @click="clearHistory">{{ $t("清空") }}</text>
      </view>
      <view
        v-for="item in history"
        :key="item.code + item.time"
        class="history-item"
        @click="replay(item.code)"
      >
        <view class="history-meta">
          <text class="history-code">{{ item.code }}</text>
          <text class="history-time">{{ item.time }}</text>
        </view>
        <view class="history-body">
          <text class="history-tag">{{ item.type_label }}</text>
          <text class="history-name">{{ item.title }}</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpScanResult } from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

interface ScanHistoryItem {
  code: string;
  type: string;
  type_label: string;
  title: string;
  time: string;
}

const HISTORY_KEY = 'erp_scan_history';
const HISTORY_LIMIT = 8;

const FIELD_LABELS: Record<string, string> = {
  sku_code: 'SKU 编码',
  barcode: '条形码',
  product_title: '商品',
  lot_code: '批次号',
  expiry_date: '有效期',
  status_display: '状态',
  locator_code: '库位编码',
  locator_name: '库位名称',
  warehouse_code: '仓库编码',
  warehouse_name: '仓库名称',
  order_number: '订单号',
  final_amount: '金额',
  summary: '标题',
  priority_display: '优先级',
  code: '编码',
};

const code = ref('');
const result = ref<ErpScanResult | null>(null);
const loading = ref(false);
const history = ref<ScanHistoryItem[]>([]);

const dataRows = computed(() => {
  const data = result.value?.data || {};
  return Object.keys(data)
    .filter((key) => {
      if (key.endsWith('_id')) return false;
      const value = data[key];
      return value !== null && value !== undefined && value !== '';
    })
    .map((key) => ({
      key,
      label: t(FIELD_LABELS[key] || key),
      value: String(data[key]),
    }));
});

const ROUTE_ACTION_LABELS: Record<string, string> = {
  sku: '查看库存',
  lot: '查看批次库存',
  locator: '查看库位库存',
  warehouse: '查看仓库库存',
  order: '查看订单',
  ticket: '查看工单',
};

const routeActionLabel = computed(() =>
  t(ROUTE_ACTION_LABELS[result.value?.type || ''] || '查看详情'),
);

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  loadHistory();
});

function loadHistory() {
  const raw = uni.getStorageSync(HISTORY_KEY);
  if (!raw) {
    history.value = [];
    return;
  }
  try {
    const parsed = typeof raw === 'string' ? JSON.parse(raw) : raw;
    history.value = Array.isArray(parsed) ? parsed : [];
  } catch {
    history.value = [];
  }
}

function saveHistory(item: ScanHistoryItem) {
  const next = [item, ...history.value.filter((row) => row.code !== item.code)]
    .slice(0, HISTORY_LIMIT);
  history.value = next;
  uni.setStorageSync(HISTORY_KEY, JSON.stringify(next));
}

function clearHistory() {
  history.value = [];
  uni.removeStorageSync(HISTORY_KEY);
}

function doScan() {
  if (typeof (uni as any).scanCode !== 'function') {
    uni.showToast({ title: t('当前环境不支持扫码，请手动输入编码'), icon: 'none' });
    return;
  }
  uni.scanCode({
    onlyFromCamera: false,
    success: (res) => {
      code.value = res.result || '';
      if (code.value) resolve();
    },
    fail: () => {
      uni.showToast({ title: t('未完成扫码，可手动输入编码'), icon: 'none' });
    },
  });
}

async function resolve() {
  if (loading.value) return;
  const value = code.value.trim();
  if (!value) {
    uni.showToast({ title: t('请输入编码'), icon: 'none' });
    return;
  }
  loading.value = true;
  try {
    const res = await erpApi.scanResolve(value);
    result.value = res;
    saveHistory({
      code: res.code,
      type: res.type,
      type_label: res.type_label,
      title: res.title,
      time: formatTime(new Date()),
    });
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('识别失败'), icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

function replay(value: string) {
  code.value = value;
  resolve();
}

function openRoute() {
  if (result.value?.route) {
    uni.navigateTo({ url: result.value.route });
  }
}

function formatTime(date: Date) {
  const pad = (num: number) => String(num).padStart(2, '0');
  return `${date.getMonth() + 1}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding: 24rpx;
  background: #f2f4f8;
}
.panel {
  padding: 28rpx;
  background: #fff;
  border-radius: 20rpx;
}
.panel-title {
  font-size: 32rpx;
  font-weight: 600;
  color: #1f2a44;
}
.panel-sub {
  display: block;
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #9aa4b5;
  line-height: 1.5;
}
.input-row {
  display: flex;
  align-items: center;
  margin-top: 24rpx;
}
.input {
  flex: 1;
  height: 88rpx;
  padding: 0 24rpx;
  background: #f5f7fb;
  border-radius: 14rpx;
  font-size: 28rpx;
}
.btn-scan {
  margin-left: 16rpx;
  height: 88rpx;
  padding: 0 28rpx;
  border-radius: 14rpx;
  background: #1f2a44;
  color: #fff;
  font-size: 26rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.btn-primary {
  margin-top: 24rpx;
  background: #2f54eb;
  color: #fff;
  font-size: 28rpx;
}
.result {
  margin-top: 24rpx;
  padding: 28rpx;
  background: #fff;
  border-radius: 20rpx;
}
.result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.type-tag {
  padding: 6rpx 16rpx;
  border-radius: 8rpx;
  background: #eef3ff;
  color: #2f54eb;
  font-size: 22rpx;
}
.type-tag.t-unknown {
  background: #fff1f0;
  color: #ff4d4f;
}
.type-tag.t-order {
  background: #fff7e6;
  color: #d46b08;
}
.result-code {
  font-size: 22rpx;
  color: #a6aebb;
}
.result-title {
  display: block;
  margin-top: 20rpx;
  font-size: 32rpx;
  font-weight: 600;
  color: #1f2a44;
}
.result-sub {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #6b7588;
}
.rows {
  margin-top: 24rpx;
  border-top: 1rpx solid #f0f2f5;
}
.row {
  display: flex;
  justify-content: space-between;
  padding: 18rpx 0;
  border-bottom: 1rpx solid #f5f7fb;
  font-size: 26rpx;
}
.row-label {
  color: #8a94a6;
}
.row-value {
  color: #1f2a44;
  max-width: 60%;
  text-align: right;
  word-break: break-all;
}
.result-actions {
  margin-top: 24rpx;
}
.result-note {
  margin-top: 24rpx;
  padding: 18rpx 20rpx;
  border-radius: 12rpx;
  background: #f5f7fb;
  font-size: 22rpx;
  color: #6b7588;
  line-height: 1.6;
}
.history {
  margin-top: 24rpx;
  padding: 28rpx;
  background: #fff;
  border-radius: 20rpx;
}
.history-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.history-title {
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.history-clear {
  font-size: 24rpx;
  color: #ff4d4f;
}
.history-item {
  padding: 20rpx 0;
  border-bottom: 1rpx solid #f5f7fb;
}
.history-item:last-child {
  border-bottom: none;
}
.history-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.history-code {
  font-size: 24rpx;
  color: #1f2a44;
}
.history-time {
  font-size: 22rpx;
  color: #a6aebb;
}
.history-body {
  display: flex;
  align-items: center;
  margin-top: 10rpx;
}
.history-tag {
  padding: 2rpx 10rpx;
  border-radius: 6rpx;
  background: #eef3ff;
  color: #2f54eb;
  font-size: 20rpx;
}
.history-name {
  margin-left: 12rpx;
  font-size: 24rpx;
  color: #6b7588;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
</style>