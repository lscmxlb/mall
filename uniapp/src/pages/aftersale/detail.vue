<template>
  <view class="page" v-if="detail">
    <!-- 状态头 -->
    <view class="status-banner" :class="'bg-' + detail.status">
      <text class="status-title">{{ detail.status_display }}</text>
      <text class="status-desc">{{ statusDesc(detail.status) }}</text>
    </view>

    <!-- 订单信息 -->
    <view class="section" @click="goOrder">
      <view class="section-title">{{ $t("关联订单") }}</view>
      <view class="order-head">
        <text class="order-no">{{ detail.order.order_number }}</text>
        <text class="link">{{ $t("查看订单") }} ›</text>
      </view>
      <view v-for="(item, index) in detail.order.items || []" :key="index" class="order-item">
        <text class="order-item-name">{{ item.product_name }}</text>
        <text class="order-item-qty">×{{ item.quantity }}</text>
      </view>
    </view>

    <!-- 售后信息 -->
    <view class="section">
      <view class="section-title">{{ $t("售后信息") }}</view>
      <view class="info-row">
        <text class="info-label">{{ $t("售后类型") }}</text>
        <text class="info-value">{{ detail.type_display }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("退款金额") }}</text>
        <text class="info-value amount">¥{{ Number(detail.amount).toFixed(2) }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("申请时间") }}</text>
        <text class="info-value">{{ detail.created_at }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("退款方式") }}</text>
        <text class="info-value">{{ detail.refund_method_text || refundMethodLabel(detail.refund_method) }}</text>
      </view>
      <view class="info-row reason-row">
        <text class="info-label">{{ $t("申请原因") }}</text>
        <text class="info-value reason">{{ detail.reason }}</text>
      </view>
      <view v-if="detail.images.length" class="images">
        <image
          v-for="(url, index) in detail.images"
          :key="index"
          class="image-item"
          :src="mediaUrl(url)"
          mode="aspectFill"
          @click="previewImage(index)"
        />
      </view>
    </view>

    <!-- 进度 -->
    <view class="section">
      <view class="section-title">{{ $t("处理进度") }}</view>
      <view class="timeline">
        <view v-for="(step, index) in detail.status_history" :key="index" class="timeline-item">
          <view class="timeline-dot" :class="{ active: index === 0 }" />
          <view class="timeline-body">
            <view class="timeline-head">
              <text class="timeline-title">{{ aftersaleStatusLabel(step.to_status) }}</text>
              <text class="timeline-time">{{ step.created_at }}</text>
            </view>
            <text v-if="step.reason" class="timeline-reason">{{ step.reason }}</text>
            <text class="timeline-operator">{{ $t("操作人") }}：{{ step.operator }}</text>
          </view>
        </view>
      </view>
    </view>

    <!-- 撤销 -->
    <view v-if="detail.can_cancel" class="bottom-bar">
      <view class="cancel-btn" :class="{ disabled: acting }" @click="handleCancel">
        {{ acting ? $t("处理中...") : $t("撤销申请") }}
      </view>
    </view>
  </view>

  <view v-else-if="!loading" class="state-tip">
    <text>{{ $t("售后申请不存在") }}</text>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import {
  aftersaleApi,
  aftersaleStatusLabel,
  type AftersaleDetail,
} from '@/api/aftersale';
import { mediaUrl } from '@/api/product';
import { requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const STATUS_DESCS: Record<string, string> = {
  pending: '商家将尽快审核您的售后申请',
  waiting_return: '商家已同意退货，请按指引寄回商品',
  reviewing: '商家正在处理您的售后申请',
  completed: '退款已完成，请注意查收',
  cancelled: '售后申请已撤销',
  rejected: '商家未通过您的售后申请',
};

const REFUND_METHODS: Record<string, string> = {
  original: '原路退回',
  balance: '退至余额',
  manual: '手动处理',
};

const detail = ref<AftersaleDetail | null>(null);
const loading = ref(true);
const acting = ref(false);
let aftersaleId = 0;

onLoad((options?: Record<string, string>) => {
  if (!requireLogin()) return;
  aftersaleId = Number(options?.id || 0);
  load();
});

async function load() {
  if (!aftersaleId) {
    loading.value = false;
    return;
  }
  loading.value = true;
  try {
    detail.value = await aftersaleApi.detail(aftersaleId);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function statusDesc(status: string): string {
  return STATUS_DESCS[status] ? t(STATUS_DESCS[status]) : '';
}

function refundMethodLabel(method: string): string {
  return REFUND_METHODS[method] ? t(REFUND_METHODS[method]) : method;
}

function previewImage(index: number) {
  const urls = (detail.value?.images || []).map((url) => mediaUrl(url)).filter(Boolean);
  if (!urls.length) return;
  uni.previewImage({ urls, current: urls[index] });
}

function goOrder() {
  if (!detail.value) return;
  uni.navigateTo({ url: `/pages/order/detail?id=${detail.value.order.id}` });
}

function handleCancel() {
  if (!detail.value || acting.value) return;
  uni.showModal({
    title: t('撤销申请'),
    content: t('确定撤销该售后申请吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      acting.value = true;
      try {
        await aftersaleApi.cancel(detail.value!.id);
        uni.showToast({ title: t('售后申请已撤销'), icon: 'success' });
        await load();
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      } finally {
        acting.value = false;
      }
    },
  });
}
</script>

<style scoped>
.page {
  padding: 20rpx 20rpx 200rpx;
}
.status-banner {
  padding: 40rpx 32rpx;
  border-radius: 16rpx;
  background: #ff5000;
  color: #fff;
  display: flex;
  flex-direction: column;
  margin-bottom: 20rpx;
}
.status-banner.bg-completed {
  background: #07c160;
}
.status-banner.bg-cancelled,
.status-banner.bg-rejected {
  background: #999;
}
.status-title {
  font-size: 36rpx;
  font-weight: 600;
}
.status-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  opacity: 0.85;
}
.section {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  margin-bottom: 20rpx;
}
.section-title {
  font-size: 26rpx;
  color: #666;
  margin-bottom: 16rpx;
}
.order-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 16rpx;
  border-bottom: 1rpx solid #f5f5f5;
}
.order-no {
  font-size: 26rpx;
  color: #333;
}
.link {
  font-size: 24rpx;
  color: #ff5000;
}
.order-item {
  display: flex;
  justify-content: space-between;
  padding-top: 14rpx;
  font-size: 26rpx;
}
.order-item-name {
  color: #333;
  flex: 1;
  margin-right: 20rpx;
}
.order-item-qty {
  color: #999;
}
.info-row {
  display: flex;
  justify-content: space-between;
  padding: 12rpx 0;
  font-size: 26rpx;
}
.info-label {
  color: #999;
  flex-shrink: 0;
  margin-right: 24rpx;
}
.info-value {
  color: #333;
  text-align: right;
  word-break: break-all;
}
.info-value.amount {
  color: #ff5000;
  font-weight: 600;
}
.reason-row {
  align-items: flex-start;
}
.info-value.reason {
  white-space: normal;
  line-height: 40rpx;
}
.images {
  display: flex;
  flex-wrap: wrap;
  margin-top: 16rpx;
}
.image-item {
  width: 160rpx;
  height: 160rpx;
  border-radius: 12rpx;
  margin: 0 16rpx 16rpx 0;
  background: #f5f5f5;
}
.timeline {
  display: flex;
  flex-direction: column;
}
.timeline-item {
  display: flex;
  padding-bottom: 24rpx;
}
.timeline-item:last-child {
  padding-bottom: 0;
}
.timeline-dot {
  width: 16rpx;
  height: 16rpx;
  border-radius: 50%;
  background: #ddd;
  margin: 8rpx 20rpx 0 0;
  flex-shrink: 0;
}
.timeline-dot.active {
  background: #ff5000;
}
.timeline-body {
  flex: 1;
  min-width: 0;
}
.timeline-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.timeline-title {
  font-size: 26rpx;
  color: #333;
  font-weight: 600;
}
.timeline-time {
  font-size: 22rpx;
  color: #bbb;
}
.timeline-reason {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #666;
  line-height: 36rpx;
}
.timeline-operator {
  display: block;
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
}
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
}
.cancel-btn {
  height: 84rpx;
  line-height: 84rpx;
  text-align: center;
  border-radius: 42rpx;
  border: 2rpx solid #ccc;
  color: #666;
  font-size: 30rpx;
  background: #fff;
}
.cancel-btn.disabled {
  opacity: 0.6;
}
.state-tip {
  padding: 120rpx 0;
  text-align: center;
  font-size: 26rpx;
  color: #999;
}
</style>