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
          <text v-if="tab.key === 'unread' && unreadCount" class="tab-count">{{ unreadCount }}</text>
        </view>
      </view>
      <view class="actions">
        <text v-if="unreadCount" class="action" @click="markAllRead">{{ $t("全部已读") }}</text>
        <text class="action danger" @click="clearAll">{{ $t("清空") }}</text>
      </view>
    </view>

    <view v-if="visibleMessages.length" class="list">
      <view
        v-for="item in visibleMessages"
        :key="item.id"
        class="card"
        :class="{ unread: !item.is_read }"
        @click="openMessage(item)"
      >
        <view class="card-head">
          <view class="tag-row">
            <text class="type-tag">{{ item.type_display }}</text>
            <text v-if="!item.is_read" class="dot" />
          </view>
          <text class="time">{{ formatTime(item.created_at) }}</text>
        </view>
        <text class="title">{{ item.title }}</text>
        <text class="content">{{ item.content }}</text>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">信</text>
      <text class="ph-title">{{ activeTab === "unread" ? $t("没有未读消息") : $t("暂无消息") }}</text>
    </view>

    <view v-if="loading" class="loading">{{ $t("加载中...") }}</view>
    <view v-else-if="hasMore" class="loading" @click="loadMore">{{ $t("加载更多") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import { erpApi, type ErpMessage } from '@/api/erp';
import { getErpToken } from '@/api/erp/client';
import { t } from '@/i18n';

const TABS = [
  { key: 'all', label: '全部' },
  { key: 'unread', label: '未读' },
] as const;

const PAGE_SIZE = 30;

const activeTab = ref<'all' | 'unread'>('all');
const messages = ref<ErpMessage[]>([]);
const unreadCount = ref(0);
const total = ref(0);
const page = ref(1);
const loading = ref(false);

const visibleMessages = computed(() =>
  activeTab.value === 'unread'
    ? messages.value.filter((item) => !item.is_read)
    : messages.value,
);
const hasMore = computed(() => messages.value.length < total.value);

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

async function fetchPage(target: number) {
  return erpApi.messages({ page: target, page_size: PAGE_SIZE });
}

async function reload() {
  loading.value = true;
  try {
    const res = await fetchPage(1);
    messages.value = res.results || [];
    total.value = res.count || 0;
    unreadCount.value = res.unread || 0;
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
    messages.value = messages.value.concat(res.results || []);
    total.value = res.count || total.value;
    unreadCount.value = res.unread || unreadCount.value;
    page.value = next;
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('加载失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchTab(key: 'all' | 'unread') {
  activeTab.value = key;
}

async function openMessage(item: ErpMessage) {
  try {
    const detail = await erpApi.messageDetail(item.id);
    item.is_read = true;
    unreadCount.value = Math.max(0, unreadCount.value - 1);
    uni.showModal({
      title: detail.title,
      content: detail.content,
      showCancel: false,
      confirmText: t('知道了'),
    });
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('打开失败'), icon: 'none' });
  }
}

async function markAllRead() {
  const ids = messages.value.filter((item) => !item.is_read).map((item) => item.id);
  if (!ids.length) {
    uni.showToast({ title: t('没有未读消息'), icon: 'none' });
    return;
  }
  try {
    await erpApi.markMessagesRead(ids);
    messages.value.forEach((item) => {
      item.is_read = true;
    });
    unreadCount.value = 0;
    uni.showToast({ title: t('已全部标记为已读'), icon: 'none' });
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('操作失败'), icon: 'none' });
  }
}

function clearAll() {
  if (!messages.value.length) return;
  uni.showModal({
    title: t('清空消息'),
    content: t('将删除当前账号的全部站内消息，确定继续吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await erpApi.clearMessages();
        messages.value = [];
        total.value = 0;
        unreadCount.value = 0;
        uni.showToast({ title: t('已清空'), icon: 'none' });
      } catch (err) {
        uni.showToast({ title: (err as Error).message || t('操作失败'), icon: 'none' });
      }
    },
  });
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
  padding: 0 24rpx 16rpx;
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
.actions {
  display: flex;
  justify-content: flex-end;
}
.action {
  margin-left: 24rpx;
  font-size: 24rpx;
  color: #2f54eb;
}
.action.danger {
  color: #ff4d4f;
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
.card.unread {
  box-shadow: 0 6rpx 20rpx rgba(47, 84, 235, 0.08);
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
.dot {
  width: 14rpx;
  height: 14rpx;
  margin-left: 10rpx;
  border-radius: 50%;
  background: #ff4d4f;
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
.content {
  display: block;
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #6b7588;
  line-height: 1.6;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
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