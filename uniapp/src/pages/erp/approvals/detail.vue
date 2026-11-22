<template>
  <view class="page">
    <view v-if="detail" class="content">
      <view class="hero">
        <view class="hero-tags">
          <text class="type-tag">{{ docTypeLabel(detail.doc_type) }}</text>
          <text class="status-pill" :class="statusClass(detail.status)">
            {{ detail.status_display }}
          </text>
        </view>
        <text class="title">{{ detail.object_repr || detail.flow_name }}</text>
        <text class="sub">{{ detail.flow_name }} · {{ $t("第") }} {{ detail.id }} {{ $t("号") }}</text>
      </view>

      <view class="section">
        <text class="section-title">{{ $t("流转信息") }}</text>
        <view class="kv"><text class="k">{{ $t("发起人") }}</text><text class="v">{{ detail.created_by_name || "-" }}</text></view>
        <view class="kv"><text class="k">{{ $t("当前节点") }}</text><text class="v">{{ detail.current_node_name || "-" }}</text></view>
        <view class="kv"><text class="k">{{ $t("发起时间") }}</text><text class="v">{{ formatTime(detail.created_at) }}</text></view>
        <view v-if="detail.approved_at" class="kv"><text class="k">{{ $t("通过时间") }}</text><text class="v">{{ formatTime(detail.approved_at) }}</text></view>
        <view v-if="detail.rejected_at" class="kv"><text class="k">{{ $t("驳回时间") }}</text><text class="v">{{ formatTime(detail.rejected_at) }}</text></view>
      </view>

      <view v-if="contextRows.length" class="section">
        <text class="section-title">{{ $t("业务上下文") }}</text>
        <view v-for="row in contextRows" :key="row.key" class="kv">
          <text class="k">{{ contextLabel(row.key) }}</text>
          <text class="v">{{ row.value }}</text>
        </view>
      </view>

      <view v-if="detail.node_states.length" class="section">
        <text class="section-title">{{ $t("审批节点") }}</text>
        <view v-for="node in sortedNodes" :key="node.id" class="node-row">
          <view class="node-dot" :class="nodeClass(node.status)" />
          <view class="node-body">
            <view class="node-head">
              <text class="node-name">{{ node.node_order }}. {{ node.node_name }}</text>
              <text class="node-status">{{ node.status_display }}</text>
            </view>
            <text class="node-time">
              {{ formatTime(node.completed_at || node.started_at) }}
            </text>
          </view>
        </view>
      </view>

      <view v-if="detail.assignments.length" class="section">
        <text class="section-title">{{ $t("审批人") }}</text>
        <view v-for="row in detail.assignments" :key="row.id" class="kv">
          <text class="k">{{ row.node_name }}</text>
          <text class="v">{{ row.assigned_to_name || "-" }} · {{ assignmentStatus(row.status) }}</text>
        </view>
      </view>

      <view v-if="detail.votes.length" class="section">
        <text class="section-title">{{ $t("审批意见") }}</text>
        <view v-for="vote in detail.votes" :key="vote.id" class="entry">
          <view class="entry-head">
            <text class="entry-name">{{ vote.username }} · {{ vote.decision_display }}</text>
            <text class="entry-time">{{ formatTime(vote.created_at) }}</text>
          </view>
          <text class="entry-body">{{ vote.comment || $t("无备注") }}</text>
        </view>
      </view>

      <view v-if="detail.logs.length" class="section">
        <text class="section-title">{{ $t("操作日志") }}</text>
        <view v-for="log in detail.logs" :key="log.id" class="entry">
          <view class="entry-head">
            <text class="entry-name">{{ log.action_display }} · {{ log.username || "-" }}</text>
            <text class="entry-time">{{ formatTime(log.created_at) }}</text>
          </view>
          <text v-if="log.comment" class="entry-body">{{ log.comment }}</text>
        </view>
      </view>
    </view>

    <view v-else-if="loading" class="loading">{{ $t("加载审批详情...") }}</view>
    <view v-else class="placeholder">
      <text class="ph-title">{{ $t("审批单不存在或无权查看") }}</text>
    </view>

    <view v-if="showActions" class="action-bar">
      <button class="btn reject" :disabled="submitting" @click="openEditor('reject')">
        {{ $t("驳回") }}
      </button>
      <button class="btn approve" :disabled="submitting" @click="openEditor('approve')">
        {{ $t("同意") }}
      </button>
    </view>

    <view v-if="editor" class="mask" @click="editor = ''">
      <view class="sheet" @click.stop>
        <text class="sheet-title">
          {{ editor === "approve" ? $t("同意审批") : $t("驳回审批") }}
        </text>
        <textarea
          v-model="comment"
          class="sheet-input"
          :placeholder="$t('填写审批意见（可选）')"
          maxlength="300"
        />
        <view class="sheet-actions">
          <button class="sheet-btn ghost" @click="editor = ''">{{ $t("取消") }}</button>
          <button class="sheet-btn primary" :disabled="submitting" @click="submitAction">
            {{ $t("确认提交") }}
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onPullDownRefresh } from '@dcloudio/uni-app';
import {
  ERP_DOC_TYPE_LABELS, erpApi, type ErpApprovalDetail,
} from '@/api/erp';
import { getErpToken, getErpUser } from '@/api/erp/client';
import { t } from '@/i18n';

const CONTEXT_LABELS: Record<string, string> = {
  amount: '金额',
  total_amount: '金额',
  quantity: '数量',
  discount_rate: '折扣率',
  partner_name: '往来单位',
  supplier_name: '供应商',
  customer_name: '客户',
  doc_no: '单据号',
  reason: '事由',
  note: '备注',
};

const id = ref(0);
const detail = ref<ErpApprovalDetail | null>(null);
const loading = ref(false);
const submitting = ref(false);
const permissionKeys = ref<string[]>([]);
const isSuperuser = ref(false);
const editor = ref<'' | 'approve' | 'reject'>('');
const comment = ref('');

const meId = getErpUser()?.id;

const sortedNodes = computed(
  () => (detail.value?.node_states || []).slice().sort((a, b) => a.node_order - b.node_order),
);

const contextRows = computed(() => {
  const context = detail.value?.context || {};
  return Object.keys(context)
    .filter((key) => {
      const value = context[key];
      return ['string', 'number', 'boolean'].includes(typeof value) && value !== '';
    })
    .map((key) => ({ key, value: String(context[key]) }));
});

const myPending = computed(
  () => (detail.value?.assignments || []).some(
    (row) => row.assigned_to === meId && row.status === 'pending',
  ),
);
const canApprove = computed(
  () => isSuperuser.value || permissionKeys.value.includes('workflow:approval:approve'),
);
const canReject = computed(
  () => isSuperuser.value || permissionKeys.value.includes('workflow:approval:reject'),
);
const showActions = computed(
  () => !!detail.value
    && detail.value.status === 'pending'
    && myPending.value
    && (canApprove.value || canReject.value),
);

onLoad((query) => {
  id.value = Number(query?.id || 0);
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
  if (!id.value) return;
  loading.value = !silent;
  try {
    const [record, bootstrap] = await Promise.all([
      erpApi.approvalDetail(id.value),
      erpApi.bootstrap().catch(() => null),
    ]);
    detail.value = record;
    if (bootstrap) {
      permissionKeys.value = bootstrap.permission_keys || [];
      isSuperuser.value = !!bootstrap.user.is_superuser;
    }
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

function openEditor(action: 'approve' | 'reject') {
  if (action === 'approve' && !canApprove.value) {
    uni.showToast({ title: t('无审批通过权限'), icon: 'none' });
    return;
  }
  if (action === 'reject' && !canReject.value) {
    uni.showToast({ title: t('无审批驳回权限'), icon: 'none' });
    return;
  }
  comment.value = '';
  editor.value = action;
}

async function submitAction() {
  if (!detail.value || !editor.value) return;
  submitting.value = true;
  try {
    const action = editor.value;
    const result = action === 'approve'
      ? await erpApi.approveApproval(detail.value.id, comment.value.trim())
      : await erpApi.rejectApproval(detail.value.id, comment.value.trim());
    detail.value = result;
    editor.value = '';
    uni.showToast({ title: action === 'approve' ? t('已同意') : t('已驳回'), icon: 'none' });
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('提交失败'), icon: 'none' });
  } finally {
    submitting.value = false;
  }
}

function docTypeLabel(docType: string) {
  return ERP_DOC_TYPE_LABELS[docType] || docType || t('审批单');
}

function contextLabel(key: string) {
  return CONTEXT_LABELS[key] ? t(CONTEXT_LABELS[key]) : key;
}

function statusClass(status: string) {
  if (status === 'approved') return 'ok';
  if (status === 'rejected' || status === 'expired') return 'danger';
  if (status === 'cancelled') return 'muted';
  return 'pending';
}

function nodeClass(status: string) {
  if (status === 'approved') return 'ok';
  if (status === 'rejected' || status === 'expired') return 'danger';
  if (status === 'pending') return 'active';
  return '';
}

function assignmentStatus(status: string) {
  const map: Record<string, string> = {
    pending: t('待处理'),
    approved: t('已通过'),
    rejected: t('已驳回'),
    skipped: t('已跳过'),
  };
  return map[status] || status;
}

function formatTime(raw?: string | null) {
  if (!raw) return '-';
  return raw.replace('T', ' ').slice(0, 16);
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 180rpx;
  background: #f2f4f8;
}
.content {
  padding-bottom: 32rpx;
}
.hero {
  padding: 36rpx 32rpx;
  background: #fff;
}
.hero-tags {
  display: flex;
  align-items: center;
}
.type-tag {
  padding: 4rpx 16rpx;
  border-radius: 8rpx;
  background: #eef3ff;
  color: #2f54eb;
  font-size: 22rpx;
}
.status-pill {
  margin-left: 12rpx;
  padding: 4rpx 16rpx;
  border-radius: 8rpx;
  font-size: 22rpx;
  background: #fff7e6;
  color: #d46b08;
}
.status-pill.ok {
  background: #f6ffed;
  color: #389e0d;
}
.status-pill.danger {
  background: #fff1f0;
  color: #cf1322;
}
.status-pill.muted {
  background: #f5f5f5;
  color: #8c8c8c;
}
.title {
  display: block;
  margin-top: 20rpx;
  font-size: 34rpx;
  font-weight: 600;
  color: #1f2a44;
  line-height: 1.4;
}
.sub {
  display: block;
  margin-top: 10rpx;
  font-size: 23rpx;
  color: #8a94a6;
}
.section {
  margin-top: 20rpx;
  padding: 26rpx 32rpx;
  background: #fff;
}
.section-title {
  display: block;
  margin-bottom: 16rpx;
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
}
.kv {
  display: flex;
  justify-content: space-between;
  padding: 10rpx 0;
  font-size: 25rpx;
}
.k {
  color: #8a94a6;
}
.v {
  flex: 1;
  margin-left: 24rpx;
  text-align: right;
  color: #1f2a44;
}
.node-row {
  display: flex;
  align-items: flex-start;
  padding: 12rpx 0;
}
.node-dot {
  width: 18rpx;
  height: 18rpx;
  margin-top: 8rpx;
  border-radius: 50%;
  background: #c8d0dc;
}
.node-dot.ok {
  background: #52c41a;
}
.node-dot.danger {
  background: #ff4d4f;
}
.node-dot.active {
  background: #2f54eb;
  box-shadow: 0 0 0 6rpx rgba(47, 84, 235, 0.15);
}
.node-body {
  flex: 1;
  margin-left: 18rpx;
}
.node-head {
  display: flex;
  justify-content: space-between;
}
.node-name {
  font-size: 25rpx;
  color: #1f2a44;
}
.node-status {
  font-size: 22rpx;
  color: #8a94a6;
}
.node-time {
  font-size: 21rpx;
  color: #b0b8c6;
}
.entry {
  padding: 14rpx 0;
  border-top: 1rpx solid #f3f5f8;
}
.entry:first-of-type {
  border-top: none;
}
.entry-head {
  display: flex;
  justify-content: space-between;
}
.entry-name {
  font-size: 24rpx;
  color: #1f2a44;
  font-weight: 500;
}
.entry-time {
  font-size: 21rpx;
  color: #b0b8c6;
}
.entry-body {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #5f6b7d;
  line-height: 1.6;
}
.action-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  padding: 20rpx 32rpx calc(20rpx + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -6rpx 24rpx rgba(31, 42, 68, 0.08);
}
.btn {
  flex: 1;
  height: 84rpx;
  line-height: 84rpx;
  border-radius: 14rpx;
  font-size: 30rpx;
  font-weight: 600;
}
.btn + .btn {
  margin-left: 20rpx;
}
.btn.reject {
  background: #fff1f0;
  color: #cf1322;
}
.btn.approve {
  background: #2f54eb;
  color: #fff;
}
.mask {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 20;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: flex-end;
}
.sheet {
  width: 100%;
  padding: 32rpx 32rpx calc(32rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-radius: 24rpx 24rpx 0 0;
}
.sheet-title {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: #1f2a44;
}
.sheet-input {
  width: 100%;
  height: 180rpx;
  margin-top: 20rpx;
  padding: 18rpx;
  box-sizing: border-box;
  background: #f7f9fc;
  border-radius: 14rpx;
  font-size: 26rpx;
}
.sheet-actions {
  display: flex;
  margin-top: 24rpx;
}
.sheet-btn {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  border-radius: 14rpx;
  font-size: 28rpx;
}
.sheet-btn.ghost {
  background: #f2f4f8;
  color: #5f6b7d;
}
.sheet-btn.primary {
  margin-left: 20rpx;
  background: #2f54eb;
  color: #fff;
}
.loading,
.placeholder {
  padding: 180rpx 0;
  text-align: center;
  font-size: 26rpx;
  color: #9aa4b5;
}
</style>
