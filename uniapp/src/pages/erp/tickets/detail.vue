<template>
  <view class="page" :class="{ 'has-bar': actionBarVisible }">
    <view v-if="detail" class="content">
      <view class="hero">
        <view class="hero-top">
          <text class="code">{{ detail.code }}</text>
          <text class="status-pill" :class="statusClass(detail.status)">
            {{ detail.status_display }}
          </text>
        </view>
        <text class="title">{{ detail.summary }}</text>
        <view class="badges">
          <text class="badge">{{ detail.request_type_name }}</text>
          <text class="badge" :class="priorityClass(detail.priority)">
            {{ detail.priority_display }}
          </text>
          <text class="badge">{{ detail.source_display }}</text>
          <text v-if="detail.escalation_level" class="badge warn">
            {{ $t("已升级") }} L{{ detail.escalation_level }}
          </text>
        </view>
      </view>

      <view class="card">
        <view class="info-row">
          <text class="info-label">{{ $t("提交人") }}</text>
          <text class="info-value">{{ detail.requester_name || "-" }}</text>
        </view>
        <view class="info-row">
          <text class="info-label">{{ $t("处理人") }}</text>
          <text class="info-value">{{ detail.assigned_to_name || $t("未指派") }}</text>
        </view>
        <view class="info-row">
          <text class="info-label">{{ $t("创建时间") }}</text>
          <text class="info-value">{{ formatTime(detail.created_at) }}</text>
        </view>
        <view class="info-row">
          <text class="info-label">{{ $t("响应时限") }}</text>
          <text class="info-value" :class="{ danger: detail.overdue_response }">
            {{ formatTime(detail.due_response_at) }}
            <text v-if="detail.overdue_response"> · {{ $t("已超时") }}</text>
          </text>
        </view>
        <view class="info-row">
          <text class="info-label">{{ $t("解决时限") }}</text>
          <text class="info-value" :class="{ danger: detail.overdue_resolve }">
            {{ formatTime(detail.due_resolve_at) }}
            <text v-if="detail.overdue_resolve"> · {{ $t("已超时") }}</text>
          </text>
        </view>
      </view>

      <view v-if="detail.description" class="card">
        <text class="card-title">{{ $t("问题描述") }}</text>
        <text class="description">{{ detail.description }}</text>
      </view>

      <view v-if="updates.length" class="card">
        <view class="card-head">
          <text class="card-title">{{ $t("处理记录") }}</text>
          <text class="card-count">{{ updates.length }}</text>
        </view>
        <view v-for="item in updates" :key="item.id" class="update">
          <view class="update-head">
            <view class="update-author">
              <text class="author">{{ item.created_by_name || "-" }}</text>
              <text v-if="item.is_internal" class="mini-tag">{{ $t("内部") }}</text>
              <text v-if="item.is_escalation" class="mini-tag warn">{{ $t("升级") }}</text>
            </view>
            <text class="update-time">{{ formatTime(item.created_at) }}</text>
          </view>
          <text class="update-body">{{ item.body }}</text>
        </view>
      </view>

      <view v-if="escalations.length" class="card">
        <text class="card-title">{{ $t("升级记录") }}</text>
        <view v-for="item in escalations" :key="item.id" class="escalation">
          <view class="escalation-head">
            <text class="esc-level">L{{ item.level }}</text>
            <text class="update-time">{{ formatTime(item.created_at) }}</text>
          </view>
          <text class="update-body">{{ item.reason }}</text>
          <text v-if="item.escalated_to_name" class="esc-to">
            {{ $t("升级至") }} {{ item.escalated_to_name }}
          </text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">单</text>
      <text class="ph-title">{{ errorMessage || $t("工单不存在或无权查看") }}</text>
    </view>

    <view v-if="loading" class="loading">{{ $t("加载中...") }}</view>

    <view v-if="actionBarVisible" class="action-bar">
      <template v-if="canManage">
        <text class="action ghost" @click="openSheet('update')">{{ $t("更新") }}</text>
        <text
          v-if="detail && (detail.status === 'new' || detail.status === 'in_progress')"
          class="action primary"
          @click="openSheet('resolve')"
        >{{ $t("解决") }}</text>
        <text
          v-if="detail && detail.status !== 'closed' && detail.status !== 'cancelled'"
          class="action ghost danger-text"
          @click="confirmClose"
        >{{ $t("关闭") }}</text>
      </template>
      <text v-if="canEscalate" class="action warn" @click="openSheet('escalate')">
        {{ $t("升级") }}
      </text>
    </view>

    <view v-if="sheetVisible" class="mask" @click="closeSheet" />
    <view v-if="sheetVisible" class="sheet">
      <view class="sheet-head">
        <text class="sheet-title">{{ sheetTitle }}</text>
        <text class="sheet-close" @click="closeSheet">×</text>
      </view>
      <textarea
        v-model="sheetText"
        class="sheet-input"
        :placeholder="sheetPlaceholder"
        maxlength="1000"
      />
      <view v-if="sheetMode === 'update'" class="switch-row">
        <text class="switch-label">{{ $t("内部记录（仅团队可见）") }}</text>
        <switch :checked="internal" color="#2f54eb" @change="onInternalSwitch" />
      </view>
      <button class="sheet-submit" :disabled="submitting" @click="submitSheet">
        {{ submitting ? $t("提交中...") : $t("确认提交") }}
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpTicketDetail, type ErpTicketUpdate } from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const ticketId = ref(0);
const detail = ref<ErpTicketDetail | null>(null);
const loading = ref(false);
const errorMessage = ref('');

const canManage = ref(false);
const canEscalate = ref(false);

const sheetVisible = ref(false);
const sheetMode = ref<'update' | 'resolve' | 'escalate'>('update');
const sheetText = ref('');
const internal = ref(false);
const submitting = ref(false);

let initialized = false;

const updates = computed<ErpTicketUpdate[]>(() => {
  const rows = detail.value?.updates || [];
  return [...rows].sort((a, b) => a.id - b.id);
});

const escalations = computed(() => {
  const rows = detail.value?.escalations || [];
  return [...rows].sort((a, b) => b.id - a.id);
});

const actionBarVisible = computed(() => {
  if (!detail.value) return false;
  if (detail.value.status === 'closed' || detail.value.status === 'cancelled') return false;
  return canManage.value || canEscalate.value;
});

const sheetTitle = computed(() => {
  if (sheetMode.value === 'update') return t('添加处理记录');
  if (sheetMode.value === 'resolve') return t('解决工单');
  return t('升级工单');
});

const sheetPlaceholder = computed(() => {
  if (sheetMode.value === 'update') return t('填写处理过程 / 沟通结果');
  if (sheetMode.value === 'resolve') return t('填写解决方案（选填）');
  return t('填写升级原因（默认 SLA 超时）');
});

onLoad((query) => {
  ticketId.value = Number(query?.id) || 0;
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
  if (!ticketId.value) {
    errorMessage.value = t('缺少工单编号');
    return;
  }
  await Promise.all([loadPermissions(), loadDetail()]);
}

async function loadPermissions() {
  try {
    const data = await erpApi.bootstrap();
    const keys = data.permission_keys || [];
    const superuser = Boolean(data.user?.is_superuser);
    canManage.value = superuser || keys.includes('request:ticket:manage');
    canEscalate.value = superuser || keys.includes('request:ticket:escalate');
  } catch {
    // 以后端校验为准
  }
}

async function loadDetail() {
  loading.value = true;
  errorMessage.value = '';
  try {
    detail.value = await erpApi.ticketDetail(ticketId.value);
  } catch (err) {
    detail.value = null;
    errorMessage.value = (err as Error).message || t('加载失败');
  } finally {
    loading.value = false;
  }
}

function openSheet(mode: 'update' | 'resolve' | 'escalate') {
  sheetMode.value = mode;
  sheetText.value = '';
  internal.value = false;
  sheetVisible.value = true;
}

function closeSheet() {
  if (submitting.value) return;
  sheetVisible.value = false;
}

function onInternalSwitch(event: any) {
  internal.value = Boolean(event?.detail?.value);
}

async function submitSheet() {
  if (submitting.value) return;
  const text = sheetText.value.trim();
  if (sheetMode.value === 'update' && !text) {
    uni.showToast({ title: t('请填写处理记录'), icon: 'none' });
    return;
  }
  submitting.value = true;
  try {
    if (sheetMode.value === 'update') {
      const row = await erpApi.addTicketUpdate(ticketId.value, text, internal.value);
      if (detail.value) {
        detail.value.updates = [...(detail.value.updates || []), row];
      }
      uni.showToast({ title: t('已添加记录'), icon: 'none' });
    } else if (sheetMode.value === 'resolve') {
      detail.value = await erpApi.resolveTicket(ticketId.value, text);
      uni.showToast({ title: t('工单已解决'), icon: 'none' });
    } else {
      detail.value = await erpApi.escalateTicket(ticketId.value, { reason: text || undefined });
      uni.showToast({ title: t('工单已升级'), icon: 'none' });
    }
    sheetVisible.value = false;
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('操作失败'), icon: 'none' });
  } finally {
    submitting.value = false;
  }
}

function confirmClose() {
  uni.showModal({
    title: t('关闭工单'),
    content: t('关闭后不可继续处理，确定关闭吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      try {
        detail.value = await erpApi.closeTicket(ticketId.value);
        uni.showToast({ title: t('工单已关闭'), icon: 'none' });
      } catch (err) {
        uni.showToast({ title: (err as Error).message || t('操作失败'), icon: 'none' });
      }
    },
  });
}

function statusClass(status: string) {
  if (status === 'resolved') return 'ok';
  if (status === 'closed' || status === 'cancelled') return 'muted';
  if (status === 'in_progress') return 'doing';
  return 'pending';
}

function priorityClass(priority: string) {
  if (priority === 'urgent') return 'urgent';
  if (priority === 'high') return 'high';
  if (priority === 'low') return 'low';
  return 'normal';
}

function formatTime(raw?: string | null) {
  if (!raw) return '-';
  return raw.replace('T', ' ').slice(0, 16);
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  background: #f2f4f8;
  padding-bottom: 32rpx;
}
.page.has-bar {
  padding-bottom: 160rpx;
}
.content {
  padding: 20rpx 24rpx 0;
}
.hero {
  padding: 24rpx;
  border-radius: 18rpx;
  background: linear-gradient(135deg, #2f54eb 0%, #5b7cfa 100%);
  color: #fff;
}
.hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.code {
  font-size: 22rpx;
  opacity: 0.85;
}
.status-pill {
  padding: 4rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(255, 255, 255, 0.2);
  font-size: 20rpx;
}
.status-pill.ok {
  background: rgba(56, 158, 13, 0.35);
}
.status-pill.muted {
  background: rgba(255, 255, 255, 0.14);
}
.title {
  display: block;
  margin-top: 16rpx;
  font-size: 32rpx;
  font-weight: 600;
  line-height: 1.4;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  margin-top: 16rpx;
}
.badge {
  margin-right: 12rpx;
  margin-bottom: 8rpx;
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  background: rgba(255, 255, 255, 0.18);
  font-size: 20rpx;
}
.badge.high {
  background: rgba(250, 140, 22, 0.35);
}
.badge.urgent {
  background: rgba(255, 77, 79, 0.45);
}
.badge.warn {
  background: rgba(250, 173, 20, 0.4);
}
.card {
  margin-top: 20rpx;
  padding: 24rpx;
  border-radius: 18rpx;
  background: #fff;
}
.info-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10rpx 0;
}
.info-label {
  font-size: 24rpx;
  color: #8a94a6;
}
.info-value {
  font-size: 24rpx;
  color: #1f2a44;
}
.info-value.danger {
  color: #ff4d4f;
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.card-title {
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.card-count {
  padding: 0 12rpx;
  border-radius: 999rpx;
  background: #eef3ff;
  color: #2f54eb;
  font-size: 20rpx;
  line-height: 30rpx;
}
.description {
  display: block;
  margin-top: 14rpx;
  font-size: 26rpx;
  color: #5f6b7d;
  line-height: 1.7;
}
.update {
  padding: 18rpx 0;
  border-bottom: 1rpx solid #f5f7fb;
}
.update:last-child {
  border-bottom: none;
}
.update-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.update-author {
  display: flex;
  align-items: center;
}
.author {
  font-size: 24rpx;
  font-weight: 600;
  color: #1f2a44;
}
.mini-tag {
  margin-left: 10rpx;
  padding: 2rpx 10rpx;
  border-radius: 6rpx;
  background: #f5f5f5;
  color: #8c8c8c;
  font-size: 18rpx;
}
.mini-tag.warn {
  background: #fff7e6;
  color: #d46b08;
}
.update-time {
  font-size: 20rpx;
  color: #a6aebb;
}
.update-body {
  display: block;
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #5f6b7d;
  line-height: 1.6;
}
.escalation {
  padding: 16rpx 0;
  border-bottom: 1rpx solid #f5f7fb;
}
.escalation:last-child {
  border-bottom: none;
}
.escalation-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.esc-level {
  padding: 2rpx 12rpx;
  border-radius: 6rpx;
  background: #fff7e6;
  color: #d46b08;
  font-size: 20rpx;
}
.esc-to {
  display: block;
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #8a94a6;
}
.action-bar {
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
.action {
  flex: 1;
  height: 80rpx;
  margin-left: 16rpx;
  border-radius: 14rpx;
  font-size: 26rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.action:first-child {
  margin-left: 0;
}
.action.ghost {
  background: #f2f4f8;
  color: #1f2a44;
}
.action.primary {
  background: #2f54eb;
  color: #fff;
}
.action.warn {
  background: #fff7e6;
  color: #d46b08;
}
.danger-text {
  color: #cf1322;
}
.mask {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 20;
}
.sheet {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 21;
  padding: 24rpx 24rpx calc(24rpx + env(safe-area-inset-bottom));
  border-radius: 24rpx 24rpx 0 0;
  background: #fff;
}
.sheet-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.sheet-title {
  font-size: 30rpx;
  font-weight: 600;
  color: #1f2a44;
}
.sheet-close {
  padding: 0 10rpx;
  font-size: 40rpx;
  color: #a6aebb;
  line-height: 1;
}
.sheet-input {
  width: 100%;
  height: 220rpx;
  margin-top: 20rpx;
  padding: 20rpx;
  box-sizing: border-box;
  background: #f5f7fb;
  border-radius: 14rpx;
  font-size: 26rpx;
}
.switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16rpx;
}
.switch-label {
  font-size: 24rpx;
  color: #5f6b7d;
}
.sheet-submit {
  margin-top: 20rpx;
  background: #2f54eb;
  color: #fff;
  font-size: 28rpx;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 160rpx 0;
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
  padding: 40rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #9aa4b5;
}
</style>
