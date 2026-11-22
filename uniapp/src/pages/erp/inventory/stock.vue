<template>
  <view class="page">
    <view class="filters">
      <view class="search-row">
        <input
          v-model="keyword"
          class="search-input"
          :placeholder="$t('搜索物料编码 / 条码 / 名称 / 批次')"
          confirm-type="search"
          @confirm="applyFilters"
        />
        <view class="search-btn" @click="applyFilters">{{ $t("搜索") }}</view>
      </view>

      <view class="pick-row">
        <picker
          mode="selector"
          :range="warehouseNames"
          :value="warehousePickIndex"
          @change="onWarehousePick"
        >
          <view class="picker-box">
            <text class="picker-label">{{ $t("仓库") }}</text>
            <text class="picker-value">{{ selectedWarehouseName }}</text>
            <text class="picker-arrow">▾</text>
          </view>
        </picker>
        <view class="pick-actions">
          <text
            class="filter-chip"
            :class="{ active: lowStock }"
            @click="toggleLowStock"
          >{{ $t("低库存") }}</text>
          <text
            class="filter-chip"
            :class="{ active: onlyAvailable }"
            @click="toggleAvailable"
          >{{ $t("有可用") }}</text>
        </view>
      </view>

      <view v-if="hasPreset" class="preset-row">
        <text class="preset-text">{{ presetLabel }}</text>
        <text class="preset-clear" @click="clearPresets">{{ $t("清除筛选") }}</text>
      </view>

      <view v-if="summary" class="summary">
        <view class="sum-item">
          <text class="sum-num">{{ summary.total_quantity }}</text>
          <text class="sum-label">{{ $t("在库") }}</text>
        </view>
        <view class="sum-item">
          <text class="sum-num">{{ summary.available_quantity }}</text>
          <text class="sum-label">{{ $t("可用") }}</text>
        </view>
        <view class="sum-item">
          <text class="sum-num">{{ summary.locked_quantity }}</text>
          <text class="sum-label">{{ $t("锁定") }}</text>
        </view>
        <view class="sum-item">
          <text class="sum-num" :class="{ warn: summary.low_stock_count > 0 }">
            {{ summary.low_stock_count }}
          </text>
          <text class="sum-label">{{ $t("低库存") }}</text>
        </view>
        <view v-if="summary.stock_value_visible" class="sum-value">
          <text class="sum-label">{{ $t("库存金额") }}</text>
          <text class="sum-value-num">¥ {{ summary.stock_value }}</text>
        </view>
      </view>

      <view class="entry-row">
        <text class="entry-btn in" @click="goInout('in')">{{ $t("扫码入库") }}</text>
        <text class="entry-btn out" @click="goInout('out')">{{ $t("扫码出库") }}</text>
      </view>
    </view>

    <view v-if="rows.length" class="list">
      <view v-for="row in rows" :key="row.id" class="card">
        <view class="card-head">
          <text class="title">{{ row.product_title }}</text>
          <text v-if="row.low_stock" class="low-tag">{{ $t("低库存") }}</text>
        </view>
        <view class="meta-row">
          <text class="meta">{{ row.sku?.code || "-" }}</text>
          <text class="meta">{{ row.warehouse?.name }}</text>
          <text class="meta">{{ row.locator?.name || row.locator?.code || "" }}</text>
        </view>
        <view v-if="row.lot" class="lot-row">
          <text class="lot-text">{{ $t("批次") }} {{ row.lot.code }}</text>
          <text v-if="row.lot.expiry_date" class="lot-expire">
            {{ $t("效期") }} {{ row.lot.expiry_date }}
          </text>
        </view>
        <view class="qty-row">
          <view class="qty-item">
            <text class="qty-num">{{ formatQty(row.quantity) }}</text>
            <text class="qty-label">{{ $t("在库") }}</text>
          </view>
          <view class="qty-item">
            <text class="qty-num strong">{{ formatQty(row.available_quantity) }}</text>
            <text class="qty-label">{{ $t("可用") }}</text>
          </view>
          <view class="qty-item">
            <text class="qty-num">{{ formatQty(row.locked_quantity) }}</text>
            <text class="qty-label">{{ $t("锁定") }}</text>
          </view>
          <text v-if="row.sku?.uom" class="uom">{{ row.sku.uom }}</text>
          <view class="card-actions">
            <text class="mini-btn in" @click="quickInout(row, 'in')">{{ $t("入库") }}</text>
            <text class="mini-btn out" @click="quickInout(row, 'out')">{{ $t("出库") }}</text>
          </view>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">库</text>
      <text class="ph-title">{{ $t("暂无库存记录") }}</text>
    </view>

    <view v-if="loading" class="loading">{{ $t("加载中...") }}</view>
    <view v-else-if="hasMore" class="loading" @click="loadMore">{{ $t("加载更多") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import {
  erpApi, type ErpInventorySummary, type ErpStockRow, type ErpWarehouse,
} from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const PAGE_SIZE = 30;

const keyword = ref('');
const lowStock = ref(false);
const onlyAvailable = ref(false);

const warehouses = ref<ErpWarehouse[]>([]);
const warehousePickIndex = ref(0);
const summary = ref<ErpInventorySummary | null>(null);

const rows = ref<ErpStockRow[]>([]);
const total = ref(0);
const page = ref(1);
const loading = ref(false);

const preset = ref({
  skuId: null as number | null,
  lotId: null as number | null,
  locatorId: null as number | null,
  label: '',
});

const warehouseNames = computed(() => [
  t('全部仓库'),
  ...warehouses.value.map((item) => `${item.name}${item.is_default ? ` (${t('默认')})` : ''}`),
]);

const selectedWarehouse = computed<ErpWarehouse | null>(() => {
  const index = warehousePickIndex.value - 1;
  return index >= 0 ? warehouses.value[index] || null : null;
});

const selectedWarehouseName = computed(() => {
  if (warehousePickIndex.value === 0) return t('全部仓库');
  return selectedWarehouse.value?.name || t('全部仓库');
});

const hasPreset = computed(
  () => Boolean(preset.value.skuId || preset.value.lotId || preset.value.locatorId),
);

const presetLabel = computed(() => {
  if (preset.value.label) return preset.value.label;
  return t('已按扫码对象筛选');
});

const hasMore = computed(() => rows.value.length < total.value);

let pendingWarehouseId: number | null = null;

onLoad((query) => {
  preset.value.skuId = parseId(query?.sku_id);
  preset.value.lotId = parseId(query?.lot_id);
  preset.value.locatorId = parseId(query?.locator_id);
  if (query?.q) keyword.value = String(query.q);
  const warehouseId = parseId(query?.warehouse_id);
  pendingWarehouseId = warehouseId;
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  init();
});

onPullDownRefresh(async () => {
  await init();
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) loadMore();
});

async function init() {
  await loadWarehouses();
  await Promise.all([loadSummary(), reload()]);
}

async function loadWarehouses() {
  try {
    const res = await erpApi.warehouses();
    warehouses.value = res.results || [];
    if (pendingWarehouseId) {
      const index = warehouses.value.findIndex((item) => item.id === pendingWarehouseId);
      if (index >= 0) warehousePickIndex.value = index + 1;
      else if (!warehouses.value.length) warehousePickIndex.value = 0;
      pendingWarehouseId = null;
    } else if (warehouses.value.length && warehousePickIndex.value > warehouses.value.length) {
      warehousePickIndex.value = 0;
    }
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('仓库加载失败'), icon: 'none' });
    }
  }
}

async function loadSummary() {
  try {
    summary.value = await erpApi.inventorySummary();
  } catch {
    summary.value = null;
  }
}

function fetchPage(target: number) {
  return erpApi.stock({
    warehouse_id: selectedWarehouse.value?.id,
    locator_id: preset.value.locatorId || undefined,
    lot_id: preset.value.lotId || undefined,
    sku_id: preset.value.skuId || undefined,
    q: keyword.value.trim() || undefined,
    low_stock: lowStock.value,
    only_available: onlyAvailable.value,
    page: target,
    page_size: PAGE_SIZE,
  });
}

async function reload() {
  loading.value = true;
  try {
    const res = await fetchPage(1);
    rows.value = res.results || [];
    total.value = res.count || 0;
    page.value = 1;
    enrichPresetLabel();
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

async function loadMore() {
  if (loading.value) return;
  loading.value = true;
  try {
    const next = page.value + 1;
    const res = await fetchPage(next);
    rows.value = rows.value.concat(res.results || []);
    total.value = res.count || total.value;
    page.value = next;
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function enrichPresetLabel() {
  if (preset.value.label) return;
  const first = rows.value[0];
  if (!first) return;
  const parts: string[] = [];
  if (preset.value.skuId && first.sku) {
    parts.push(`${t('物料')} ${first.sku.code} ${first.sku.product_title}`);
  }
  if (preset.value.lotId && first.lot && first.lot.id === preset.value.lotId) {
    parts.push(`${t('批次')} ${first.lot.code}`);
  }
  if (preset.value.locatorId && first.locator) {
    parts.push(`${t('库位')} ${first.locator.name || first.locator.code}`);
  }
  if (parts.length) preset.value.label = parts.join(' · ');
}

function applyFilters() {
  rows.value = [];
  total.value = 0;
  reload();
}

function onWarehousePick(event: any) {
  const index = Number(event?.detail?.value ?? 0);
  warehousePickIndex.value = index;
  applyFilters();
  loadSummary();
}

function toggleLowStock() {
  lowStock.value = !lowStock.value;
  applyFilters();
}

function toggleAvailable() {
  onlyAvailable.value = !onlyAvailable.value;
  applyFilters();
}

function clearPresets() {
  preset.value = { skuId: null, lotId: null, locatorId: null, label: '' };
  applyFilters();
}

function parseId(value: any): number | null {
  const num = Number(value);
  return Number.isFinite(num) && num > 0 ? num : null;
}

function goInout(ioType: 'in' | 'out') {
  const params = [`io_type=${ioType}`];
  if (selectedWarehouse.value) params.push(`warehouse_id=${selectedWarehouse.value.id}`);
  uni.navigateTo({ url: `/pages/erp/inventory/inout?${params.join('&')}` });
}

function quickInout(row: ErpStockRow, ioType: 'in' | 'out') {
  const params = [`io_type=${ioType}`, `warehouse_id=${row.warehouse.id}`];
  if (row.sku?.code) params.push(`code=${encodeURIComponent(row.sku.code)}`);
  if (row.lot) params.push(`lot_id=${row.lot.id}`);
  if (row.locator) params.push(`locator_id=${row.locator.id}`);
  uni.navigateTo({ url: `/pages/erp/inventory/inout?${params.join('&')}` });
}

function formatQty(value: number | string) {
  const num = Number(value);
  if (!Number.isFinite(num)) return '0';
  return Number.isInteger(num) ? String(num) : num.toFixed(2);
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 32rpx;
  background: #f2f4f8;
}
.filters {
  padding: 24rpx;
  background: #fff;
  border-bottom: 1rpx solid #f0f2f5;
}
.search-row {
  display: flex;
  align-items: center;
}
.search-input {
  flex: 1;
  height: 76rpx;
  padding: 0 22rpx;
  background: #f5f7fb;
  border-radius: 14rpx;
  font-size: 26rpx;
}
.search-btn {
  margin-left: 16rpx;
  height: 76rpx;
  padding: 0 28rpx;
  border-radius: 14rpx;
  background: #2f54eb;
  color: #fff;
  font-size: 26rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.pick-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 20rpx;
}
.picker-box {
  display: flex;
  align-items: center;
  height: 64rpx;
  padding: 0 20rpx;
  border-radius: 12rpx;
  background: #f5f7fb;
}
.picker-label {
  font-size: 22rpx;
  color: #8a94a6;
}
.picker-value {
  margin-left: 12rpx;
  font-size: 26rpx;
  color: #1f2a44;
}
.picker-arrow {
  margin-left: 10rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.pick-actions {
  display: flex;
  align-items: center;
}
.filter-chip {
  margin-left: 14rpx;
  padding: 8rpx 20rpx;
  border-radius: 999rpx;
  background: #f2f4f8;
  color: #5f6b7d;
  font-size: 22rpx;
}
.filter-chip.active {
  background: #eef3ff;
  color: #2f54eb;
  font-weight: 600;
}
.preset-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16rpx;
  padding: 14rpx 20rpx;
  border-radius: 12rpx;
  background: #fff7e6;
}
.preset-text {
  flex: 1;
  font-size: 22rpx;
  color: #d46b08;
}
.preset-clear {
  margin-left: 16rpx;
  font-size: 22rpx;
  color: #2f54eb;
}
.summary {
  display: flex;
  flex-wrap: wrap;
  margin-top: 20rpx;
  padding: 20rpx 8rpx 10rpx;
  border-radius: 16rpx;
  background: #f7f9ff;
}
.sum-item {
  width: 25%;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-bottom: 12rpx;
}
.sum-num {
  font-size: 34rpx;
  font-weight: 700;
  color: #1f2a44;
}
.sum-num.warn {
  color: #ff4d4f;
}
.sum-label {
  margin-top: 4rpx;
  font-size: 20rpx;
  color: #8a94a6;
}
.sum-value {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 6rpx;
  padding: 12rpx 16rpx 0;
  border-top: 1rpx dashed #e2e8f7;
}
.sum-value-num {
  font-size: 26rpx;
  font-weight: 600;
  color: #2f54eb;
}
.entry-row {
  display: flex;
  margin-top: 20rpx;
}
.entry-btn {
  flex: 1;
  height: 68rpx;
  border-radius: 12rpx;
  font-size: 24rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.entry-btn.in {
  background: #f6ffed;
  color: #389e0d;
}
.entry-btn.out {
  margin-left: 16rpx;
  background: #fff7e6;
  color: #d46b08;
}
.list {
  padding: 20rpx 24rpx 0;
}
.card {
  padding: 24rpx;
  margin-bottom: 20rpx;
  border-radius: 18rpx;
  background: #fff;
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.title {
  flex: 1;
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.low-tag {
  margin-left: 12rpx;
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  background: #fff1f0;
  color: #cf1322;
  font-size: 20rpx;
}
.meta-row {
  display: flex;
  flex-wrap: wrap;
  margin-top: 10rpx;
}
.meta {
  margin-right: 20rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.lot-row {
  display: flex;
  align-items: center;
  margin-top: 12rpx;
}
.lot-text {
  font-size: 22rpx;
  color: #2f54eb;
}
.lot-expire {
  margin-left: 16rpx;
  font-size: 22rpx;
  color: #a6aebb;
}
.qty-row {
  display: flex;
  align-items: flex-end;
  margin-top: 18rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid #f5f7fb;
}
.qty-item {
  display: flex;
  flex-direction: column;
  margin-right: 36rpx;
}
.qty-num {
  font-size: 30rpx;
  font-weight: 600;
  color: #1f2a44;
}
.qty-num.strong {
  color: #2f54eb;
}
.qty-label {
  margin-top: 4rpx;
  font-size: 20rpx;
  color: #9aa4b5;
}
.uom {
  margin-bottom: 6rpx;
  font-size: 20rpx;
  color: #b0b8c6;
}
.card-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
}
.mini-btn {
  padding: 8rpx 18rpx;
  border-radius: 10rpx;
  font-size: 22rpx;
}
.mini-btn.in {
  background: #f6ffed;
  color: #389e0d;
}
.mini-btn.out {
  margin-left: 12rpx;
  background: #fff7e6;
  color: #d46b08;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 140rpx 0;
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
}
.loading {
  padding: 32rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #9aa4b5;
}
</style>
