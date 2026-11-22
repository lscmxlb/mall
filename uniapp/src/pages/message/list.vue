<template>
  <view class="page">
    <!-- 类型筛选 -->
    <scroll-view class="tabs" scroll-x>
      <view
        v-for="tab in TABS"
        :key="tab.key"
        class="tab"
        :class="{ active: activeType === tab.key }"
        @click="switchType(tab.key)"
      >
        <text>{{ $t(tab.label) }}</text>
        <text v-if="tab.key === '' && unread > 0" class="tab-badge">{{ unread }}</text>
      </view>
    </scroll-view>

    <!-- 操作栏 -->
    <view class="toolbar">
      <text class="toolbar-count">
        {{ $t("共") }} {{ total }} {{ $t("条") }}<template v-if="unread > 0">，{{ unread }} {{ $t("条未读") }}</template>
      </text>
      <view class="toolbar-actions">
        <text class="toolbar-btn" :class="{ disabled: unread <= 0 }" @click="markAllRead">{{ $t("全部已读") }}</text>
        <text class="toolbar-btn danger" :class="{ disabled: !total }" @click="clearAll">{{ $t("清空") }}</text>
      </view>
    </view>

    <view v-if="messages.length" class="list">
      <view
        v-for="item in messages"
        :key="item.id"
        class="msg-card"
        :class="{ unread: !item.is_read }"
        @click="openDetail(item)"
      >
        <view class="msg-head">
          <view class="msg-type" :class="'tp-' + item.type">{{ item.type_display || typeLabel(item.type) }}</view>
          <text class="msg-title">{{ item.title }}</text>
          <text v-if="!item.is_read" class="msg-dot" />
        </view>
        <text class="msg-content">{{ item.content }}</text>
        <text class="msg-time">{{ formatDateTime(item.created_at) }}</text>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">📭</text>
      <text class="ph-title">{{ $t("暂无消息") }}</text>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
    <view v-else-if="messages.length && !hasMore" class="loading-tip">{{ $t("没有更多了") }}</view>

    <!-- 消息详情 -->
    <view v-if="detail" class="detail-mask" @click="closeDetail">
      <view class="detail-panel" @click.stop>
        <view class="detail-head">
          <text class="detail-type">{{ detail.type_display || typeLabel(detail.type) }}</text>
          <text class="detail-time">{{ formatDateTime(detail.created_at) }}</text>
        </view>
        <text class="detail-title">{{ detail.title }}</text>
        <scroll-view class="detail-body" scroll-y>
          <text class="detail-content">{{ detail.content }}</text>
        </scroll-view>
        <view class="detail-actions">
          <view class="detail-btn" @click="closeDetail">{{ $t("关闭") }}</view>
          <view v-if="detail.related_type === 'order' && detail.related_id" class="detail-btn primary" @click="goRelated">
            {{ $t("查看订单") }}
          </view>
          <view v-else-if="detail.related_type === 'aftersale' && detail.related_id" class="detail-btn primary" @click="goRelated">
            {{ $t("查看售后") }}
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { messageApi, type MallMessage, type MessageType } from '@/api/message';
import { t } from '@/i18n';

const TABS = [
  { key: '', label: '全部' },
  { key: 'system', label: '系统通知' },
  { key: 'order', label: '订单通知' },
  { key: 'aftersale', label: '售后通知' },
  { key: 'promotion', label: '促销通知' },
  { key: 'personal', label: '私信' },
] as const;

const PAGE_SIZE = 20;

const activeType = ref<MessageType | ''>('');
const messages = ref<MallMessage[]>([]);
const total = ref(0);
const unread = ref(0);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);
const detail = ref<MallMessage | null>(null);

onShow(() => {
  if (!requireLogin()) return;
  load(1);
});

onPullDownRefresh(async () => {
  await load(1);
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (loading.value || !hasMore.value) return;
  load(page.value + 1);
});

async function load(targetPage: number) {
  loading.value = true;
  try {
    const res = await messageApi.list({
      type: (activeType.value || undefined) as MessageType | undefined,
      page: targetPage,
      page_size: PAGE_SIZE,
    });
    const rows = res.results || [];
    if (targetPage === 1) {
      messages.value = rows;
    } else {
      messages.value = messages.value.concat(rows);
    }
    total.value = res.count || 0;
    // 「全部」页签展示全局未读数，分类页签以列表内未读为准
    unread.value = activeType.value ? rows.filter((item) => !item.is_read).length : res.unread || 0;
    page.value = targetPage;
    hasMore.value = messages.value.length < total.value;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function switchType(key: MessageType | '') {
  if (activeType.value === key) return;
  activeType.value = key;
  messages.value = [];
  total.value = 0;
  unread.value = 0;
  hasMore.value = true;
  load(1);
}

async function openDetail(item: MallMessage) {
  detail.value = item;
  if (item.is_read) return;
  try {
    const fresh = await messageApi.detail(item.id);
    detail.value = fresh;
    const target = messages.value.find((row) => row.id === item.id);
    if (target) {
      target.is_read = true;
      target.read_at = fresh.read_at || target.read_at;
    }
    unread.value = Math.max(0, unread.value - 1);
  } catch {
    // 详情拉取失败不影响已展开的列表内容
  }
}

function closeDetail() {
  detail.value = null;
}

/** 拉取当前筛选下的全部未读 ID（列表可能只加载了前几页） */
async function collectUnreadIds(): Promise<number[]> {
  const ids: number[] = [];
  let current = 1;
  let fetched = 0;
  for (;;) {
    const res = await messageApi.list({
      type: (activeType.value || undefined) as MessageType | undefined,
      page: current,
      page_size: 100,
    });
    const rows = res.results || [];
    rows.forEach((row) => {
      if (!row.is_read) ids.push(row.id);
    });
    fetched += rows.length;
    if (!rows.length || fetched >= (res.count || 0)) break;
    current += 1;
  }
  return ids;
}

async function markAllRead() {
  if (unread.value <= 0) return;
  try {
    const ids = await collectUnreadIds();
    if (ids.length) await messageApi.markRead(ids);
    messages.value.forEach((row) => {
      row.is_read = true;
    });
    unread.value = 0;
    uni.showToast({ title: t('已全部标记为已读'), icon: 'none' });
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

function clearAll() {
  if (!total.value) return;
  uni.showModal({
    title: t('清空消息'),
    content: t('确定要清空全部消息吗？此操作不可恢复'),
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await messageApi.clear();
        messages.value = [];
        total.value = 0;
        unread.value = 0;
        hasMore.value = false;
        uni.showToast({ title: t('已清空'), icon: 'none' });
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      }
    },
  });
}

function goRelated() {
  const target = detail.value;
  if (!target || !target.related_id) return;
  const url =
    target.related_type === 'order'
      ? `/pages/order/detail?id=${target.related_id}`
      : `/pages/aftersale/detail?id=${target.related_id}`;
  closeDetail();
  uni.navigateTo({ url });
}

function typeLabel(type: MessageType): string {
  const found = TABS.find((tab) => tab.key === type);
  return found ? t(found.label) : t('通知');
}

function formatDateTime(value?: string | null): string {
  if (!value) return '';
  return value.replace('T', ' ').slice(0, 16);
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.tabs {
  display: flex;
  white-space: nowrap;
  background: #fff;
  border-radius: 16rpx;
  padding: 12rpx 8rpx;
  margin-bottom: 16rpx;
}
.tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  padding: 14rpx 24rpx;
  margin: 0 6rpx;
  border-radius: 10rpx;
  font-size: 26rpx;
  color: #666;
}
.tab.active {
  color: #ff5000;
  font-weight: 600;
  background: #fff5ef;
}
.tab-badge {
  margin-left: 8rpx;
  min-width: 30rpx;
  height: 30rpx;
  padding: 0 8rpx;
  border-radius: 15rpx;
  background: #ff5000;
  color: #fff;
  font-size: 20rpx;
  line-height: 30rpx;
  text-align: center;
}
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6rpx 8rpx 18rpx;
}
.toolbar-count {
  font-size: 24rpx;
  color: #999;
}
.toolbar-actions {
  display: flex;
}
.toolbar-btn {
  margin-left: 24rpx;
  font-size: 24rpx;
  color: #ff5000;
}
.toolbar-btn.danger {
  color: #999;
}
.toolbar-btn.disabled {
  color: #ccc;
}
.list {
  display: flex;
  flex-direction: column;
}
.msg-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 16rpx;
}
.msg-head {
  display: flex;
  align-items: center;
}
.msg-type {
  flex-shrink: 0;
  padding: 4rpx 12rpx;
  border-radius: 8rpx;
  background: #f0f4ff;
  color: #4a6cf7;
  font-size: 20rpx;
}
.msg-type.tp-order {
  background: #fff5ef;
  color: #ff7a00;
}
.msg-type.tp-aftersale {
  background: #fff1f0;
  color: #f5533d;
}
.msg-type.tp-promotion {
  background: #fdf1ff;
  color: #b34ad6;
}
.msg-type.tp-personal {
  background: #f0fff4;
  color: #1fa84f;
}
.msg-title {
  flex: 1;
  margin-left: 12rpx;
  font-size: 28rpx;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.msg-card.unread .msg-title {
  font-weight: 700;
}
.msg-dot {
  flex-shrink: 0;
  width: 14rpx;
  height: 14rpx;
  margin-left: 10rpx;
  border-radius: 50%;
  background: #ff5000;
}
.msg-content {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #666;
  line-height: 36rpx;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.msg-time {
  display: block;
  margin-top: 12rpx;
  font-size: 22rpx;
  color: #bbb;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 120rpx 40rpx;
  background: #fff;
  border-radius: 16rpx;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 20rpx;
  font-size: 28rpx;
  color: #999;
}
.loading-tip {
  text-align: center;
  padding: 32rpx;
  font-size: 26rpx;
  color: #999;
}
.detail-mask {
  position: fixed;
  left: 0;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 99;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48rpx;
}
.detail-panel {
  width: 100%;
  max-height: 78vh;
  background: #fff;
  border-radius: 20rpx;
  padding: 32rpx;
  display: flex;
  flex-direction: column;
}
.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.detail-type {
  padding: 4rpx 14rpx;
  border-radius: 8rpx;
  background: #fff5ef;
  color: #ff5000;
  font-size: 22rpx;
}
.detail-time {
  font-size: 22rpx;
  color: #bbb;
}
.detail-title {
  margin-top: 20rpx;
  font-size: 32rpx;
  font-weight: 700;
  color: #333;
  line-height: 44rpx;
}
.detail-body {
  margin-top: 16rpx;
  max-height: 48vh;
}
.detail-content {
  font-size: 26rpx;
  color: #555;
  line-height: 42rpx;
  white-space: pre-wrap;
}
.detail-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 24rpx;
}
.detail-btn {
  margin-left: 20rpx;
  padding: 12rpx 36rpx;
  border-radius: 32rpx;
  border: 1rpx solid #ddd;
  font-size: 26rpx;
  color: #666;
}
.detail-btn.primary {
  border-color: #ff5000;
  background: #ff5000;
  color: #fff;
}
</style>
