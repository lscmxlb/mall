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
          <text v-if="tab.key === 'overdue' && stats.overdue" class="tab-count">
            {{ stats.overdue }}
          </text>
        </view>
      </view>

      <view v-if="activeTab !== 'overdue'" class="chips">
        <text
          v-for="chip in STATUS_CHIPS"
          :key="chip.value"
          class="chip"
          :class="{ active: statusFilter === chip.value }"
          @click="switchStatus(chip.value)"
        >{{ $t(chip.label) }}</text>
      </view>

      <view class="search-row">
        <input
          v-model="keyword"
          class="search-input"
          :placeholder="$t('搜索工单编号 / 标题')"
          confirm-type="search"
          @confirm="applySearch"
        />
        <text class="search-btn" @click="applySearch">{{ $t("搜索") }}</text>
      </view>
    </view>

    <view v-if="statsReady" class="stats">
      <view class="stat">
        <text class="stat-num">{{ statusCount("new") }}</text>
        <text class="stat-label">{{ $t("新建") }}</text>
      </view>
      <view class="stat">
        <text class="stat-num">{{ statusCount("in_progress") }}</text>
        <text class="stat-label">{{ $t("处理中") }}</text>
      </view>
      <view class="stat">
        <text class="stat-num">{{ statusCount("resolved") }}</text>
        <text class="stat-label">{{ $t("已解决") }}</text>
      </view>
      <view class="stat">
        <text class="stat-num" :class="{ warn: stats.overdue > 0 }">{{ stats.overdue }}</text>
        <text class="stat-label">{{ $t("SLA 超时") }}</text>
      </view>
    </view>

    <view v-if="!canView && permissionReady" class="banner">
      {{ $t("当前账号无工单查看权限") }}
    </view>

    <view v-if="tickets.length" class="list">
      <view v-for="item in tickets" :key="item.id" class="card" @click="openDetail(item)">
        <view class="card-head">
          <text class="code">{{ item.code }}</text>
          <view class="tag-row">
            <text class="priority" :class="priorityClass(item.priority)">
              {{ item.priority_display }}
            </text>
            <text class="status-pill" :class="statusClass(item.status)">
              {{ item.status_display }}
            </text>
          </view>
        </view>
        <text class="title">{{ item.summary }}</text>
        <view class="meta-row">
          <text class="meta">{{ item.request_type_name }}</text>
          <text v-if="item.assigned_to_name" class="meta">
            {{ $t("处理人") }} {{ item.assigned_to_name }}
          </text>
          <text v-if="item.escalation_level" class="meta escalation">
            {{ $t("已升级") }} L{{ item.escalation_level }}
          </text>
        </view>
        <view class="foot-row">
          <view class="overdue-row">
            <text v-if="item.overdue_response" class="overdue">{{ $t("响应超时") }}</text>
            <text v-if="item.overdue_resolve" class="overdue">{{ $t("解决超时") }}</text>
          </view>
          <text class="time">{{ formatTime(item.created_at) }}</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading && canView" class="placeholder">
      <text class="ph-icon">单</text>
      <text class="ph-title">{{ $t("暂无工单") }}</text>
    </view>

    <view v-if="loading" class="loading">{{ $t("加载中...") }}</view>
    <view v-else-if="hasMore" class="loading" @click="loadMore">{{ $t("加载更多") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpTicket, type ErpTicketStats } from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const TABS = [
  { key: 'mine', label: '我的' },
  { key: 'all', label: '全部' },
  { key: 'overdue', label: '超时' },
] as const;

const STATUS_CHIPS = [
  { value: '', label: '全部状态' },
  { value: 'new', label: '新建' },
  { value: 'in_progress', label: '处理中' },
  { value: 'resolved', label: '已解决' },
  { value: 'closed', label: '已关闭' },
];

const PAGE_SIZE = 20;

const activeTab = ref<'mine' | 'all' | 'overdue'>('mine');
const statusFilter = ref('');
const keyword = ref('');

const tickets = ref<ErpTicket[]>([]);
const total = ref(0);
const page = ref(1);
const loading = ref(false);

const stats = ref<ErpTicketStats>({ by_status: {}, overdue: 0 });
const statsReady = ref(false);
const permissionReady = ref(false);
const canView = ref(true);

const myId = ref<number | null>(null);
let bootstrapLoaded = false;

const hasMore = computed(() => tickets.value.length < total.value);

onLoad((query) => {
  if (query?.tab === 'all' || query?.tab === 'overdue') {
    activeTab.value = query.tab as 'all' | 'overdue';
  }
  if (query?.status) statusFilter.value = String(query.status);
  if (query?.q) keyword.value = String(query.q);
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
  await loadBootstrap();
  await Promise.all([loadStats(), reload()]);
}

async function loadBootstrap() {
  if (bootstrapLoaded) return;
  try {
    const data = await erpApi.bootstrap();
    myId.value = data.user?.id || null;
    const keys = data.permission_keys || [];
    canView.value = Boolean(data.user?.is_superuser) || keys.includes('request:ticket:view');
    bootstrapLoaded = true;
  } catch {
    // 引导失败不阻断，列表请求会给出最终结果
  } finally {
    permissionReady.value = true;
  }
}

async function loadStats() {
  try {
    stats.value = await erpApi.ticketStats();
    statsReady.value = true;
  } catch {
    statsReady.value = false;
  }
}

function statusCount(status: string) {
  return stats.value.by_status?.[status] || 0;
}

function fetchPage(target: number) {
  return erpApi.tickets({
    status: activeTab.value !== 'overdue' && statusFilter.value ? statusFilter.value : undefined,
    assigned_to: activeTab.value === 'mine' && myId.value ? myId.value : undefined,
    overdue: activeTab.value === 'overdue',
    q: keyword.value.trim() || undefined,
    page: target,
    page_size: PAGE_SIZE,
  });
}

async function reload() {
  if (!canView.value) return;
  loading.value = true;
  try {
    const res = await fetchPage(1);
    tickets.value = res.results || [];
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
  if (loading.value) return;
  loading.value = true;
  try {
    const next = page.value + 1;
    const res = await fetchPage(next);
    tickets.value = tickets.value.concat(res.results || []);
    total.value = res.count || total.value;
    page.value = next;
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: 'mine' | 'all' | 'overdue') {
  if (activeTab.value === key) return;
  activeTab.value = key;
  if (key === 'overdue') statusFilter.value = '';
  tickets.value = [];
  total.value = 0;
  reload();
}

function switchStatus(value: string) {
  if (statusFilter.value === value) return;
  statusFilter.value = value;
  tickets.value = [];
  total.value = 0;
  reload();
}

function applySearch() {
  tickets.value = [];
  total.value = 0;
  reload();
}

function openDetail(item: ErpTicket) {
  uni.navigateTo({ url: `/pages/erp/tickets/detail?id=${item.id}` });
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
  padding: 26rpx 28rpx 20rpx;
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
  padding: 0 24rpx 16rpx;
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
.search-row {
  display: flex;
  align-items: center;
  padding: 0 24rpx 20rpx;
}
.search-input {
  flex: 1;
  height: 72rpx;
  padding: 0 22rpx;
  background: #f5f7fb;
  border-radius: 14rpx;
  font-size: 26rpx;
}
.search-btn {
  margin-left: 16rpx;
  font-size: 24rpx;
  color: #2f54eb;
}
.stats {
  display: flex;
  margin: 20rpx 24rpx 0;
  padding: 20rpx 0;
  border-radius: 16rpx;
  background: #fff;
}
.stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.stat-num {
  font-size: 34rpx;
  font-weight: 700;
  color: #1f2a44;
}
.stat-num.warn {
  color: #ff4d4f;
}
.stat-label {
  margin-top: 4rpx;
  font-size: 20rpx;
  color: #9aa4b5;
}
.banner {
  margin: 20rpx 24rpx 0;
  padding: 16rpx 20rpx;
  border-radius: 12rpx;
  background: #fff7e6;
  color: #d46b08;
  font-size: 22rpx;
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
.code {
  font-size: 24rpx;
  color: #8a94a6;
}
.tag-row {
  display: flex;
  align-items: center;
}
.priority {
  padding: 4rpx 12rpx;
  border-radius: 8rpx;
  font-size: 20rpx;
  background: #f5f5f5;
  color: #8c8c8c;
}
.priority.high {
  background: #fff7e6;
  color: #d46b08;
}
.priority.urgent {
  background: #fff1f0;
  color: #cf1322;
}
.status-pill {
  margin-left: 10rpx;
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  font-size: 20rpx;
  background: #fff7e6;
  color: #d46b08;
}
.status-pill.doing {
  background: #eef3ff;
  color: #2f54eb;
}
.status-pill.ok {
  background: #f6ffed;
  color: #389e0d;
}
.status-pill.muted {
  background: #f5f5f5;
  color: #8c8c8c;
}
.title {
  display: block;
  margin-top: 14rpx;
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
.meta.escalation {
  color: #d46b08;
}
.foot-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12rpx;
}
.overdue-row {
  display: flex;
  align-items: center;
}
.overdue {
  margin-right: 14rpx;
  font-size: 20rpx;
  color: #ff4d4f;
}
.time {
  font-size: 22rpx;
  color: #a6aebb;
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
