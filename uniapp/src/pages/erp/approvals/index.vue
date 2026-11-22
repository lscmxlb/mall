<template>
  <view class="page">
    <view class="toolbar">
      <view class="tabs">
        <view
          v-for="tab in TABS"
          :key="tab.key"
          class="tab"
          :class="{ active: activeTab === tab.key }"
          @click="switchTab(tab.key)"
        >
          <text>{{ $t(tab.label) }}</text>
          <text v-if="tab.key === 'mine' && mineCount" class="tab-count">{{ mineCount }}</text>
        </view>
      </view>
      <view v-if="activeTab === 'all'" class="chips">
        <text
          v-for="chip in STATUS_CHIPS"
          :key="chip.value"
          class="chip"
          :class="{ active: statusFilter === chip.value }"
          @click="switchStatus(chip.value)"
        >{{ $t(chip.label) }}</text>
      </view>
    </view>

    <view v-if="records.length" class="list">
      <view v-for="item in records" :key="item.id" class="card" @click="openDetail(item)">
        <view class="card-head">
          <view class="tag-row">
            <text class="type-tag">{{ docTypeLabel(item.doc_type) }}</text>
            <text class="status-pill" :class="statusClass(item.status)">
              {{ item.status_display }}
            </text>
          </view>
          <text class="time">{{ formatTime(item.created_at) }}</text>
        </view>
        <text class="title">{{ item.object_repr || item.flow_name }}</text>
        <view class="meta-row">
          <text class="meta">{{ $t("发起人") }} {{ item.created_by_name || "-" }}</text>
          <text v-if="item.current_node_name" class="meta">
            {{ $t("当前节点") }} {{ item.current_node_name }}
          </text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">审</text>
      <text class="ph-title">
        {{ activeTab === "mine" ? $t("没有待我审批的单据") : $t("暂无审批单") }}
      </text>
    </view>

    <view v-if="loading" class="loading">{{ $t("加载中...") }}</view>
    <view v-else-if="hasMore" class="loading" @click="loadMore">{{ $t("加载更多") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import {
  ERP_DOC_TYPE_LABELS, erpApi, type ErpApprovalRecord,
} from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const TABS = [
  { key: 'mine', label: '待我审批' },
  { key: 'all', label: '全部' },
] as const;

const STATUS_CHIPS = [
  { value: '', label: '全部状态' },
  { value: 'pending', label: '待审批' },
  { value: 'approved', label: '已通过' },
  { value: 'rejected', label: '已驳回' },
];

const PAGE_SIZE = 20;

const activeTab = ref<'mine' | 'all'>('mine');
const statusFilter = ref('');
const records = ref<ErpApprovalRecord[]>([]);
const total = ref(0);
const page = ref(1);
const loading = ref(false);

const hasMore = computed(() => records.value.length < total.value);
const mineCount = computed(() => (activeTab.value === 'mine' ? total.value : 0));

onLoad((query) => {
  if (query?.mine === '0' || query?.tab === 'all') activeTab.value = 'all';
});

onShow(() => {
  if (!getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/login' });
    return;
  }
  reload();
});

onPullDownRefresh(async () => {
  await reload();
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) loadMore();
});

function fetchPage(target: number) {
  const params: Parameters<typeof erpApi.approvals>[0] = {
    page: target,
    page_size: PAGE_SIZE,
  };
  if (activeTab.value === 'mine') params.mine = true;
  if (activeTab.value === 'all' && statusFilter.value) {
    params.status = statusFilter.value;
  }
  return erpApi.approvals(params);
}

async function reload() {
  loading.value = true;
  try {
    const res = await fetchPage(1);
    records.value = res.results || [];
    total.value = res.count || 0;
    page.value = 1;
  } catch (err) {
    if (getErpToken()) {
      uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

async function loadMore() {
  loading.value = true;
  try {
    const next = page.value + 1;
    const res = await fetchPage(next);
    records.value = records.value.concat(res.results || []);
    total.value = res.count || total.value;
    page.value = next;
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: 'mine' | 'all') {
  if (activeTab.value === key) return;
  activeTab.value = key;
  records.value = [];
  total.value = 0;
  reload();
}

function switchStatus(value: string) {
  if (statusFilter.value === value) return;
  statusFilter.value = value;
  records.value = [];
  total.value = 0;
  reload();
}

function openDetail(item: ErpApprovalRecord) {
  uni.navigateTo({ url: `/pages/erp/approvals/detail?id=${item.id}` });
}

function docTypeLabel(docType: string) {
  return ERP_DOC_TYPE_LABELS[docType] || docType || t('审批单');
}

function statusClass(status: string) {
  if (status === 'approved') return 'ok';
  if (status === 'rejected' || status === 'expired') return 'danger';
  if (status === 'cancelled') return 'muted';
  return 'pending';
}

function formatTime(raw: string) {
  if (!raw) return '';
  return raw.replace('T', ' ').slice(0, 16);
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 32rpx;
  background: #f2f4f8;
}
.toolbar {
  background: #fff;
  border-bottom: 1rpx solid #f0f2f5;
}
.tabs {
  display: flex;
  align-items: center;
}
.tab {
  position: relative;
  padding: 26rpx 24rpx 20rpx;
  font-size: 28rpx;
  color: #5f6b7d;
  border-bottom: 4rpx solid transparent;
}
.tab.active {
  color: #2f54eb;
  font-weight: 600;
  border-bottom-color: #2f54eb;
}
.tab-count {
  margin-left: 8rpx;
  padding: 0 10rpx;
  border-radius: 999rpx;
  background: #ff4d4f;
  color: #fff;
  font-size: 20rpx;
  line-height: 30rpx;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  padding: 0 24rpx 18rpx;
}
.chip {
  margin-right: 14rpx;
  padding: 6rpx 20rpx;
  border-radius: 999rpx;
  background: #f2f4f8;
  color: #5f6b7d;
  font-size: 22rpx;
}
.chip.active {
  background: #eef3ff;
  color: #2f54eb;
  font-weight: 600;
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
.tag-row {
  display: flex;
  align-items: center;
}
.type-tag {
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  background: #eef3ff;
  color: #2f54eb;
  font-size: 20rpx;
}
.status-pill {
  margin-left: 10rpx;
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  font-size: 20rpx;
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
.time {
  font-size: 22rpx;
  color: #a6aebb;
}
.title {
  display: block;
  margin-top: 16rpx;
  font-size: 28rpx;
  font-weight: 600;
  color: #1f2a44;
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
  padding: 32rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #9aa4b5;
}
</style>
