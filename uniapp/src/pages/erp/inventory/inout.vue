<template>
  <view class="page">
    <view class="header">
      <view class="tabs">
        <view
          class="tab"
          :class="{ active: ioType === 'in' }"
          @click="switchType('in')"
        >{{ $t("入库") }}</view>
        <view
          class="tab"
          :class="{ active: ioType === 'out' }"
          @click="switchType('out')"
        >{{ $t("出库") }}</view>
      </view>

      <view class="pick-row">
        <picker
          mode="selector"
          :range="warehouseNames"
          :value="warehousePickIndex"
          @change="onWarehousePick"
        >
          <view class="picker-box" :class="{ empty: !selectedWarehouse }">
            <text class="picker-label">{{ $t("仓库") }}</text>
            <text class="picker-value">{{ selectedWarehouse?.name || $t("请选择仓库") }}</text>
            <text class="picker-arrow">▾</text>
          </view>
        </picker>
        <picker
          mode="selector"
          :range="locatorNames"
          :value="locatorPickIndex"
          @change="onLocatorPick"
        >
          <view class="picker-box">
            <text class="picker-label">{{ $t("库位") }}</text>
            <text class="picker-value">{{ selectedLocatorName }}</text>
            <text class="picker-arrow">▾</text>
          </view>
        </picker>
      </view>

      <view class="scan-row">
        <input
          v-model="code"
          class="scan-input"
          :placeholder="$t('扫描或输入物料 / 批次 / 库位编码')"
          confirm-type="search"
          @confirm="resolveCode()"
        />
        <!-- #ifndef H5 -->
        <view class="scan-btn" @click="doScan">{{ $t("扫一扫") }}</view>
        <!-- #endif -->
        <view class="add-btn" @click="resolveCode()">{{ $t("识别") }}</view>
      </view>
      <text class="hint">{{ $t("识别物料后自动加入明细，也可直接输入批次 / 库位 / 仓库编码") }}</text>

      <view v-if="!canCreate && permissionReady" class="banner danger">
        {{ $t("当前账号无出入库建单权限") }}
      </view>
    </view>

    <view v-if="lines.length" class="lines">
      <view v-for="line in lines" :key="line.key" class="line-card">
        <view class="line-head">
          <view class="line-title-wrap">
            <text class="line-title">{{ line.title }}</text>
            <text class="line-sub">{{ line.skuCode }}<text v-if="line.uom"> · {{ line.uom }}</text></text>
          </view>
          <text class="remove" @click="removeLine(line)">{{ $t("删除") }}</text>
        </view>

        <view class="qty-row">
          <text class="field-label">{{ $t("数量") }}</text>
          <view class="stepper">
            <text class="step" @click="stepQty(line, -1)">−</text>
            <input v-model.number="line.quantity" type="number" class="qty-input" />
            <text class="step" @click="stepQty(line, 1)">＋</text>
          </view>
        </view>

        <view v-if="line.trackLot" class="field-row">
          <text class="field-label">{{ $t("批次") }}</text>
          <picker
            v-if="line.lotOptions.length"
            class="field-grow"
            mode="selector"
            :range="lotRange(line)"
            :value="lotPickIndex(line)"
            @change="onLotPick(line, $event)"
          >
            <view class="field-picker">{{ selectedLotLabel(line) }}</view>
          </picker>
          <text v-else-if="ioType === 'out'" class="field-warn">
            {{ line.lotLoading ? $t("批次加载中...") : $t("无可用批次，请先入库") }}
          </text>
          <text v-else class="field-warn">{{ $t("新批次可在下方填写") }}</text>
          <text class="field-link" @click="loadLots(line)">{{ $t("刷新") }}</text>
        </view>

        <view v-if="line.trackLot && ioType === 'in'" class="field-row">
          <text class="field-label">{{ $t("新批次") }}</text>
          <input
            v-model="line.lotCode"
            class="field-input"
            :placeholder="$t('可选，填写批次号自动建档')"
          />
        </view>

        <view v-if="line.trackSerial" class="field-row">
          <text class="field-label">{{ $t("序列号") }}</text>
          <input
            v-model="line.serialNo"
            class="field-input"
            :placeholder="serialPlaceholder(line)"
          />
        </view>
      </view>
    </view>

    <view v-else class="placeholder">
      <text class="ph-icon">扫</text>
      <text class="ph-title">{{ $t("扫描或输入编码添加明细") }}</text>
    </view>

    <view class="options">
      <view class="switch-row">
        <view class="switch-meta">
          <text class="switch-title">{{ $t("立即完成") }}</text>
          <text class="switch-desc">
            {{ complete ? $t("提交后立即过账更新库存") : $t("仅保存草稿，稍后在 PC 完成") }}
          </text>
        </view>
        <switch :checked="complete" color="#2f54eb" @change="onSwitch" />
      </view>
      <view v-if="!canComplete && permissionReady" class="banner">
        {{ $t("无完成权限，提交后将保存为草稿") }}
      </view>
      <view class="field-row">
        <text class="field-label">{{ $t("备注") }}</text>
        <input
          v-model="description"
          class="field-input"
          :placeholder="$t('选填，例如来源单据 / 说明')"
        />
      </view>
    </view>

    <view class="submit-bar">
      <view class="submit-info">
        <text class="submit-count">{{ lines.length }} {{ $t("行") }}</text>
        <text class="submit-total">{{ $t("合计") }} {{ totalQty }}</text>
      </view>
      <button class="submit" :disabled="submitting || !canCreate" @click="submit">
        {{ submitting ? $t("提交中...") : `${$t("提交")}${ioType === "in" ? $t("入库") : $t("出库")}` }}
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import {
  erpApi, type ErpBootstrap, type ErpLocator, type ErpLot, type ErpScanResult,
  type ErpWarehouse,
} from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

interface DraftLine {
  key: string;
  skuId: number;
  skuCode: string;
  title: string;
  uom: string;
  trackLot: boolean;
  trackSerial: boolean;
  quantity: number;
  lotId: number | null;
  lotCode: string;
  lotLabelFallback: string;
  lotOptions: ErpLot[];
  lotLoading: boolean;
  serialNo: string;
}

const ioType = ref<'in' | 'out'>('in');
const code = ref('');
const description = ref('');
const complete = ref(true);
const submitting = ref(false);

const warehouses = ref<ErpWarehouse[]>([]);
const warehousePickIndex = ref(0);
const locators = ref<ErpLocator[]>([]);
const locatorPickIndex = ref(0);

const lines = ref<DraftLine[]>([]);

const permissionReady = ref(false);
const canCreate = ref(true);
const canComplete = ref(true);

let initialized = false;
let pendingWarehouseId: number | null = null;
let pendingLocatorId: number | null = null;
let pendingCode = '';
let pendingLotId: number | null = null;

const warehouseNames = computed(() =>
  warehouses.value.length
    ? warehouses.value.map((item) => `${item.name}${item.is_default ? ` (${t('默认')})` : ''}`)
    : [t('暂无可用仓库')],
);

const selectedWarehouse = computed<ErpWarehouse | null>(
  () => warehouses.value[warehousePickIndex.value] || null,
);

const locatorNames = computed(() => [
  t('默认库位'),
  ...locators.value.map((item) => `${item.code} ${item.name}`.trim()),
]);

const selectedLocatorId = computed<number | null>(() => {
  const index = locatorPickIndex.value - 1;
  return index >= 0 ? locators.value[index]?.id || null : null;
});

const selectedLocatorName = computed(() => {
  const index = locatorPickIndex.value - 1;
  return index >= 0 ? locators.value[index]?.name || locators.value[index]?.code || t('默认库位') : t('默认库位');
});

const totalQty = computed(() =>
  lines.value.reduce((sum, line) => sum + (Number(line.quantity) || 0), 0),
);

onLoad((query) => {
  const type = String(query?.io_type || 'in');
  ioType.value = type === 'out' ? 'out' : 'in';
  pendingWarehouseId = parseId(query?.warehouse_id);
  pendingLocatorId = parseId(query?.locator_id);
  pendingLotId = parseId(query?.lot_id);
  pendingCode = String(query?.code || '');
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  if (!initialized) {
    initialized = true;
    init();
  }
});

async function init() {
  await Promise.all([loadPermissions(), loadWarehouses()]);
  if (pendingCode) {
    const value = pendingCode;
    pendingCode = '';
    await resolveCode(value, true);
  }
}

async function loadPermissions() {
  try {
    const data: ErpBootstrap = await erpApi.bootstrap();
    const keys = data.permission_keys || [];
    const superuser = Boolean(data.user?.is_superuser);
    canCreate.value = superuser || keys.includes('warehouse:inout:create');
    canComplete.value = superuser || keys.includes('warehouse:inout:complete');
  } catch {
    // 引导失败不阻断，最终以后端校验为准
  } finally {
    permissionReady.value = true;
  }
}

async function loadWarehouses() {
  try {
    const res = await erpApi.warehouses();
    warehouses.value = res.results || [];
    if (pendingWarehouseId) {
      const index = warehouses.value.findIndex((item) => item.id === pendingWarehouseId);
      if (index >= 0) warehousePickIndex.value = index;
    } else {
      const defaultIndex = warehouses.value.findIndex((item) => item.is_default);
      warehousePickIndex.value = defaultIndex >= 0 ? defaultIndex : 0;
    }
    pendingWarehouseId = null;
    await loadLocators(pendingLocatorId);
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('仓库加载失败'), icon: 'none' });
    }
  }
}

async function loadLocators(preselectId: number | null = null) {
  locators.value = [];
  locatorPickIndex.value = 0;
  if (!selectedWarehouse.value) return;
  try {
    const res = await erpApi.locators(selectedWarehouse.value.id);
    locators.value = res.results || [];
    if (preselectId) {
      const index = locators.value.findIndex((item) => item.id === preselectId);
      if (index >= 0) locatorPickIndex.value = index + 1;
      else {
        const defaultIndex = locators.value.findIndex((item) => item.is_default);
        if (defaultIndex >= 0) locatorPickIndex.value = defaultIndex + 1;
      }
    } else {
      const defaultIndex = locators.value.findIndex((item) => item.is_default);
      locatorPickIndex.value = defaultIndex >= 0 ? defaultIndex + 1 : 0;
    }
    pendingLocatorId = null;
  } catch {
    locators.value = [];
  }
}

function onWarehousePick(event: any) {
  const index = Number(event?.detail?.value ?? 0);
  if (index === warehousePickIndex.value) return;
  warehousePickIndex.value = index;
  loadLocators();
}

function onLocatorPick(event: any) {
  locatorPickIndex.value = Number(event?.detail?.value ?? 0);
}

function switchType(type: 'in' | 'out') {
  if (ioType.value === type) return;
  ioType.value = type;
}

function doScan() {
  if (typeof (uni as any).scanCode !== 'function') {
    uni.showToast({ title: t('当前环境不支持扫码，请手动输入编码'), icon: 'none' });
    return;
  }
  uni.scanCode({
    onlyFromCamera: false,
    success: (res) => {
      const value = res.result || '';
      if (value) {
        code.value = value;
        resolveCode();
      }
    },
    fail: () => {
      uni.showToast({ title: t('未完成扫码，可手动输入编码'), icon: 'none' });
    },
  });
}

async function resolveCode(value?: string, fromQuery = false) {
  const target = (value ?? code.value).trim();
  if (!target) {
    uni.showToast({ title: t('请输入编码'), icon: 'none' });
    return;
  }
  try {
    const res = await erpApi.scanResolve(target);
    await applyScanResult(res, fromQuery);
    if (!fromQuery) code.value = '';
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('识别失败'), icon: 'none' });
  }
}

async function applyScanResult(res: ErpScanResult, fromQuery = false) {
  const data = res.data || {};
  if (res.type === 'sku') {
    await addSkuLine({
      skuId: Number(data.sku_id),
      skuCode: String(data.sku_code || ''),
      title: String(data.product_title || res.title || ''),
      uom: String(data.uom || ''),
      trackLot: Boolean(data.track_lot),
      trackSerial: Boolean(data.track_serial),
      lotId: fromQuery ? pendingLotId : null,
    });
    return;
  }
  if (res.type === 'lot') {
    await addSkuLine({
      skuId: Number(data.sku_id),
      skuCode: String(data.sku_code || ''),
      title: String(data.product_title || res.title || ''),
      uom: String(data.uom || ''),
      trackLot: Boolean(data.track_lot),
      trackSerial: Boolean(data.track_serial),
      lotId: Number(data.lot_id) || null,
      lotCodeText: String(data.lot_code || ''),
    });
    return;
  }
  if (res.type === 'locator') {
    const warehouseId = Number(data.warehouse_id);
    if (warehouseId) {
      const index = warehouses.value.findIndex((item) => item.id === warehouseId);
      if (index >= 0) warehousePickIndex.value = index;
    }
    await loadLocators(Number(data.locator_id) || null);
    uni.showToast({ title: t('已切换库位'), icon: 'none' });
    return;
  }
  if (res.type === 'warehouse') {
    const warehouseId = Number(data.warehouse_id);
    const index = warehouses.value.findIndex((item) => item.id === warehouseId);
    if (index >= 0) {
      warehousePickIndex.value = index;
      await loadLocators();
      uni.showToast({ title: t('已切换仓库'), icon: 'none' });
    }
    return;
  }
  uni.showToast({ title: t('该编码不是物料 / 批次 / 库位 / 仓库'), icon: 'none' });
}

async function addSkuLine(input: {
  skuId: number;
  skuCode: string;
  title: string;
  uom: string;
  trackLot: boolean;
  trackSerial: boolean;
  lotId: number | null;
  lotCodeText?: string;
}) {
  if (!input.skuId) {
    uni.showToast({ title: t('物料信息不完整'), icon: 'none' });
    return;
  }
  const existing = lines.value.find(
    (line) => line.skuId === input.skuId && line.lotId === input.lotId,
  );
  if (existing) {
    existing.quantity = Number(existing.quantity) + 1;
    uni.showToast({ title: t('已累加数量'), icon: 'none' });
    return;
  }
  const line: DraftLine = {
    key: `${input.skuId}-${Date.now()}`,
    skuId: input.skuId,
    skuCode: input.skuCode,
    title: input.title || input.skuCode,
    uom: input.uom,
    trackLot: input.trackLot,
    trackSerial: input.trackSerial,
    quantity: 1,
    lotId: input.lotId,
    lotCode: '',
    lotLabelFallback: input.lotCodeText || '',
    lotOptions: input.lotId && input.lotCodeText
      ? [{ id: input.lotId, code: input.lotCodeText, sku_id: input.skuId }]
      : [],
    lotLoading: false,
    serialNo: '',
  };
  lines.value.push(line);
  if (line.trackLot) await loadLots(line);
  pendingLotId = null;
}

async function loadLots(line: DraftLine) {
  if (!line.skuId || line.lotLoading) return;
  line.lotLoading = true;
  try {
    const res = await erpApi.lots({ sku_id: line.skuId });
    const options = res.results || [];
    if (line.lotId && !options.some((item) => item.id === line.lotId)) {
      options.unshift({
        id: line.lotId,
        code: line.lotLabelFallback || `#${line.lotId}`,
        sku_id: line.skuId,
      });
    }
    line.lotOptions = options;
    if (line.lotId && !options.some((item) => item.id === line.lotId)) {
      line.lotId = null;
    }
  } catch {
    // 批次加载失败时保留手工输入
  } finally {
    line.lotLoading = false;
  }
}

function lotRange(line: DraftLine) {
  return line.lotOptions.map((lot) => {
    const expire = lot.expiry_date ? ` (${lot.expiry_date})` : '';
    return `${lot.code}${expire}`;
  });
}

function lotPickIndex(line: DraftLine) {
  const index = line.lotOptions.findIndex((item) => item.id === line.lotId);
  return index >= 0 ? index : 0;
}

function selectedLotLabel(line: DraftLine) {
  const found = line.lotOptions.find((item) => item.id === line.lotId);
  return found?.code || line.lotLabelFallback || t('选择批次');
}

function onLotPick(line: DraftLine, event: any) {
  const index = Number(event?.detail?.value ?? 0);
  const lot = line.lotOptions[index];
  if (!lot) return;
  line.lotId = lot.id;
  line.lotLabelFallback = lot.code;
  line.lotCode = '';
}

function serialPlaceholder(line: DraftLine) {
  if (ioType.value === 'in') {
    return `${t('选填，多个用英文逗号分隔')}（${line.quantity}）`;
  }
  return `${t('必填，数量')} ${line.quantity} ${t('个，逗号分隔')}`;
}

function stepQty(line: DraftLine, delta: number) {
  const next = (Number(line.quantity) || 0) + delta;
  line.quantity = Math.max(1, next);
}

function removeLine(line: DraftLine) {
  lines.value = lines.value.filter((item) => item.key !== line.key);
}

function onSwitch(event: any) {
  complete.value = Boolean(event?.detail?.value);
}

function parseId(value: any): number | null {
  const num = Number(value);
  return Number.isFinite(num) && num > 0 ? num : null;
}

function validate(): string {
  if (!selectedWarehouse.value) return t('请选择仓库');
  if (!lines.value.length) return t('请先添加明细');
  for (const line of lines.value) {
    const qty = Number(line.quantity);
    if (!Number.isInteger(qty) || qty <= 0) {
      return `${line.skuCode} ${t('数量必须为正整数')}`;
    }
    if (line.trackLot && !line.lotId && !(ioType.value === 'in' && line.lotCode.trim())) {
      return `${line.skuCode} ${t('需要选择或填写批次')}`;
    }
    if (line.trackSerial) {
      const codes = line.serialNo.split(',').map((item) => item.trim()).filter(Boolean);
      if (ioType.value === 'out' && codes.length !== qty) {
        return `${line.skuCode} ${t('序列号数量需等于出库数量')}`;
      }
      if (ioType.value === 'in' && codes.length && codes.length !== qty) {
        return `${line.skuCode} ${t('序列号数量需等于入库数量')}`;
      }
    }
  }
  return '';
}

async function submit() {
  if (submitting.value || !canCreate.value) return;
  const error = validate();
  if (error) {
    uni.showToast({ title: error, icon: 'none' });
    return;
  }
  const pending = complete.value && canComplete.value;
  const payload = {
    io_type: ioType.value,
    warehouse_id: selectedWarehouse.value!.id,
    complete: pending,
    description: description.value.trim(),
    lines: lines.value.map((line) => ({
      sku_id: line.skuId,
      quantity: Number(line.quantity),
      locator_id: selectedLocatorId.value || undefined,
      lot_id: ioType.value === 'in' && line.lotCode.trim()
        ? undefined
        : line.lotId || undefined,
      lot_code: ioType.value === 'in' ? line.lotCode.trim() || undefined : undefined,
      serial_no: line.serialNo.trim() || undefined,
    })),
  };
  submitting.value = true;
  try {
    const doc = await erpApi.quickInout(payload);
    const statusText = doc.pending_approval
      ? t('已提交审批')
      : doc.doc_status_display || t('已保存');
    uni.showModal({
      title: `${doc.io_type_display || (ioType.value === 'in' ? t('入库') : t('出库'))} ${doc.doc_no}`,
      content: `${t('状态')}：${statusText}\n${t('数量')}：${doc.total_quantity}\n${t('仓库')}：${doc.warehouse?.name || ''}`,
      showCancel: false,
      confirmText: t('知道了'),
      success: () => {
        lines.value = [];
        description.value = '';
        complete.value = true;
      },
    });
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('提交失败'), icon: 'none' });
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 160rpx;
  background: #f2f4f8;
}
.header {
  padding: 0 24rpx 24rpx;
  background: #fff;
  border-bottom: 1rpx solid #f0f2f5;
}
.tabs {
  display: flex;
  align-items: center;
}
.tab {
  padding: 26rpx 32rpx 20rpx;
  font-size: 28rpx;
  color: #5f6b7d;
  border-bottom: 4rpx solid transparent;
}
.tab.active {
  color: #2f54eb;
  font-weight: 600;
  border-bottom-color: #2f54eb;
}
.pick-row {
  display: flex;
  margin-top: 8rpx;
}
.picker-box {
  display: flex;
  align-items: center;
  height: 68rpx;
  margin-right: 16rpx;
  padding: 0 20rpx;
  border-radius: 12rpx;
  background: #f5f7fb;
}
.picker-box.empty {
  border: 1rpx solid #ffd6d5;
  background: #fff8f8;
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
.scan-row {
  display: flex;
  align-items: center;
  margin-top: 20rpx;
}
.scan-input {
  flex: 1;
  height: 80rpx;
  padding: 0 22rpx;
  background: #f5f7fb;
  border-radius: 14rpx;
  font-size: 26rpx;
}
.scan-btn {
  margin-left: 12rpx;
  height: 80rpx;
  padding: 0 24rpx;
  border-radius: 14rpx;
  background: #1f2a44;
  color: #fff;
  font-size: 24rpx;
  display: flex;
  align-items: center;
}
.add-btn {
  margin-left: 12rpx;
  height: 80rpx;
  padding: 0 26rpx;
  border-radius: 14rpx;
  background: #2f54eb;
  color: #fff;
  font-size: 24rpx;
  display: flex;
  align-items: center;
}
.hint {
  display: block;
  margin-top: 12rpx;
  font-size: 22rpx;
  color: #9aa4b5;
  line-height: 1.5;
}
.banner {
  margin-top: 16rpx;
  padding: 14rpx 20rpx;
  border-radius: 12rpx;
  background: #fff7e6;
  color: #d46b08;
  font-size: 22rpx;
}
.banner.danger {
  background: #fff1f0;
  color: #cf1322;
}
.lines {
  padding: 20rpx 24rpx 0;
}
.line-card {
  padding: 24rpx;
  margin-bottom: 20rpx;
  border-radius: 18rpx;
  background: #fff;
}
.line-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}
.line-title-wrap {
  flex: 1;
  min-width: 0;
}
.line-title {
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.line-sub {
  display: block;
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.remove {
  margin-left: 16rpx;
  font-size: 22rpx;
  color: #ff4d4f;
}
.qty-row {
  display: flex;
  align-items: center;
  margin-top: 18rpx;
}
.field-row {
  display: flex;
  align-items: center;
  margin-top: 16rpx;
}
.field-row .field-label {
  width: 110rpx;
  font-size: 24rpx;
  color: #8a94a6;
  flex-shrink: 0;
}
.stepper {
  display: flex;
  align-items: center;
  margin-left: 10rpx;
}
.step {
  width: 60rpx;
  height: 60rpx;
  border-radius: 12rpx;
  background: #f2f4f8;
  color: #1f2a44;
  font-size: 32rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.qty-input {
  width: 120rpx;
  height: 60rpx;
  margin: 0 12rpx;
  text-align: center;
  background: #f5f7fb;
  border-radius: 12rpx;
  font-size: 28rpx;
}
.field-grow {
  flex: 1;
}
.field-picker {
  padding: 12rpx 20rpx;
  border-radius: 12rpx;
  background: #f5f7fb;
  font-size: 24rpx;
  color: #1f2a44;
}
.field-input {
  flex: 1;
  height: 64rpx;
  padding: 0 20rpx;
  background: #f5f7fb;
  border-radius: 12rpx;
  font-size: 24rpx;
}
.field-warn {
  flex: 1;
  font-size: 22rpx;
  color: #d46b08;
}
.field-link {
  margin-left: 16rpx;
  font-size: 22rpx;
  color: #2f54eb;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 100rpx 0;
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
.options {
  margin: 20rpx 24rpx 0;
  padding: 24rpx;
  border-radius: 18rpx;
  background: #fff;
}
.switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.switch-meta {
  flex: 1;
  min-width: 0;
}
.switch-title {
  font-size: 28rpx;
  color: #1f2a44;
}
.switch-desc {
  display: block;
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #9aa4b5;
}
.submit-bar {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  display: flex;
  align-items: center;
  padding: 16rpx 24rpx calc(16rpx + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -6rpx 20rpx rgba(31, 42, 68, 0.06);
}
.submit-info {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.submit-count {
  font-size: 24rpx;
  color: #1f2a44;
}
.submit-total {
  margin-top: 4rpx;
  font-size: 22rpx;
  color: #8a94a6;
}
.submit {
  width: 320rpx;
  margin: 0;
  background: #2f54eb;
  color: #fff;
  font-size: 28rpx;
}
</style>
