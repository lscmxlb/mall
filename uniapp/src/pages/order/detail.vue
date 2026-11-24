<template>
  <view class="page" v-if="order">
    <!-- 状态头 -->
    <view class="status-banner" :class="'bg-' + order.status">
      <text class="status-title">{{ statusLabel(order.status) }}</text>
      <text class="status-desc">{{ statusDesc(order.status) }}</text>
    </view>

    <!-- 门店自提信息 -->
    <view v-if="order.store" class="section store-section">
      <view class="store-head">
        <text class="store-name">{{ order.store.store_name }}</text>
        <text class="store-status">{{ order.store.pickup_status_display }}</text>
      </view>
      <view v-if="order.store.pickup_status !== 'cancelled'" class="pickup-box">
        <text class="pickup-label">{{ $t("自提码") }}</text>
        <text class="pickup-code">{{ order.store.pickup_code }}</text>
      </view>
      <text class="store-line">📍 {{ order.store.address }}</text>
      <text class="store-line">🕘 {{ order.store.business_hours }}</text>
      <text v-if="order.store.contact_name" class="store-line">
        👤 {{ order.store.contact_name }} {{ order.store.contact_phone }}
      </text>
      <text v-if="order.store.remark" class="store-line">📝 {{ order.store.remark }}</text>
      <text class="store-hint">{{ pickupHint }}</text>
    </view>

    <!-- 商品信息 -->
    <view class="section">
      <view class="section-title">{{ $t("商品信息") }}</view>
      <view v-for="item in order.items || []" :key="item.id" class="goods">
        <image
          v-if="item.product_image"
          class="goods-img"
          :src="mediaUrl(item.product_image)"
          mode="aspectFill"
        />
        <view v-else class="goods-img goods-img-empty"><text>🛒</text></view>
        <view class="goods-info">
          <text class="goods-name">{{ item.product_name }}</text>
          <text v-if="specText(item)" class="goods-spec">{{ specText(item) }}</text>
          <view class="goods-row">
            <text class="goods-price">¥{{ Number(item.unit_price).toFixed(2) }}</text>
            <text class="goods-qty">×{{ item.quantity }}</text>
          </view>
        </view>
      </view>
    </view>

    <!-- 订单信息 -->
    <view class="section">
      <view class="section-title">{{ $t("订单信息") }}</view>
      <view class="info-row">
        <text class="info-label">{{ $t("订单编号") }}</text>
        <text class="info-value">{{ order.order_number }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("下单时间") }}</text>
        <text class="info-value">{{ formatTime(order.created_at) }}</text>
      </view>
      <view v-if="order.receiver" class="info-row">
        <text class="info-label">{{ $t("收货信息") }}</text>
        <view class="info-value receiver">
          <text>{{ order.receiver.name }} {{ order.receiver.phone }}</text>
          <text class="receiver-addr">{{ order.receiver.full_address || order.shipping_address }}</text>
        </view>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("商品总额") }}</text>
        <text class="info-value">¥{{ Number(order.total_amount).toFixed(2) }}</text>
      </view>
      <view v-if="Number(order.discount_amount) > 0" class="info-row">
        <text class="info-label">{{ $t("优惠金额") }}</text>
        <text class="info-value discount">-¥{{ Number(order.discount_amount).toFixed(2) }}</text>
      </view>
      <view v-if="Number(order.delivery_fee) > 0" class="info-row">
        <text class="info-label">{{ $t("配送费") }}</text>
        <text class="info-value">¥{{ Number(order.delivery_fee).toFixed(2) }}</text>
      </view>
      <view v-if="Number(order.deposit_amount) > 0" class="info-row">
        <text class="info-label">{{ $t("桶押金") }}</text>
        <text class="info-value">¥{{ Number(order.deposit_amount).toFixed(2) }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("实付金额") }}</text>
        <text class="info-value amount">¥{{ Number(order.final_amount).toFixed(2) }}</text>
      </view>
      <view v-if="order.notes" class="info-row">
        <text class="info-label">{{ $t("买家留言") }}</text>
        <text class="info-value">{{ order.notes }}</text>
      </view>
    </view>

    <!-- 电子合同（大鸿签） -->
    <view v-if="order.contract" class="section">
      <view class="section-title">{{ $t("电子合同") }}</view>
      <view class="info-row">
        <text class="info-label">{{ $t("合同编号") }}</text>
        <text class="info-value">{{ order.contract.contract_no }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("合同状态") }}</text>
        <text class="info-value">{{ order.contract.status_label || contractLabel(order.contract.status) }}</text>
      </view>
      <view v-if="order.contract.signed_at" class="info-row">
        <text class="info-label">{{ $t("签署时间") }}</text>
        <text class="info-value">{{ formatTime(order.contract.signed_at) }}</text>
      </view>
      <view v-if="canSignContract" class="contract-sign-btn" @click="handleSignContract">
        <text>{{ $t("去签署合同") }}</text>
      </view>
    </view>

    <!-- 售后信息 -->
    <view v-if="order.aftersale" class="section">
      <view class="section-title">{{ $t("售后信息") }}</view>
      <view class="info-row" @click="goAftersale">
        <text class="info-label">{{ order.aftersale.type_display }}</text>
        <text class="info-value link-value">{{ order.aftersale.status_display }} ›</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("退款金额") }}</text>
        <text class="info-value">¥{{ Number(order.aftersale.amount).toFixed(2) }}</text>
      </view>
    </view>

    <!-- 我的评价 -->
    <view v-if="order.review" class="section">
      <view class="section-title">{{ $t("我的评价") }}</view>
      <view class="info-row">
        <text class="info-label">{{ $t("评分") }}</text>
        <text class="info-value">{{ order.review.rating }} {{ $t("星") }}</text>
      </view>
      <view class="info-row">
        <text class="info-label">{{ $t("评价状态") }}</text>
        <text class="info-value">{{ order.review.status_display }}</text>
      </view>
    </view>

    <!-- 操作栏 -->
    <view v-if="showBottomBar" class="bottom-bar">
      <template v-if="order.status === 'pending'">
        <view class="bottom-btn outline" @click="handleCancel">{{ $t("取消订单") }}</view>
        <view class="bottom-btn primary" :class="{ disabled: acting }" @click="handlePay">{{ $t("去支付") }}</view>
      </template>
      <template v-else>
        <view v-if="order.aftersale" class="bottom-btn outline" @click="goAftersale">
          {{ $t("售后进度") }}
        </view>
        <view v-if="canApplyAftersale" class="bottom-btn outline" @click="goApplyAftersale">
          {{ order.aftersale ? $t("再次申请") : $t("申请售后") }}
        </view>
        <view v-if="order.status === 'shipped' && order.channel_code !== 'store'" class="bottom-btn primary" :class="{ disabled: acting }" @click="handleConfirm">
          {{ $t("确认收货") }}
        </view>
        <template v-else-if="order.status === 'delivered'">
          <view v-if="!order.review" class="bottom-btn primary" @click="goReview">
            {{ $t("去评价") }}
          </view>
          <view v-else class="bottom-btn outline" @click="goMyReviews">
            {{ $t("已评价") }}
          </view>
        </template>
      </template>
    </view>
  </view>

  <view v-else-if="!loading" class="placeholder">
    <text class="ph-title">{{ $t("订单不存在") }}</text>
  </view>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { orderApi, payOrderConfirm, pickPayChannel, statusLabel, type Order, type OrderItem } from '@/api/order';
import { mediaUrl } from '@/api/product';
import { t } from '@/i18n';

const order = ref<Order | null>(null);
const loading = ref(false);
const acting = ref(false);
let orderId = 0;

const STATUS_DESCS: Record<string, string> = {
  pending: '请尽快完成支付',
  confirmed: '商家正在备货',
  shipped: '商品正在配送中',
  delivered: '交易完成，感谢您的购买',
  cancelled: '订单已取消',
  refunded: '退款已完成',
};

onLoad((options?: Record<string, string>) => {
  orderId = Number(options?.id || 0);
});

onShow(() => {
  if (orderId) load();
});

async function load() {
  loading.value = true;
  try {
    order.value = await orderApi.getDetail(orderId);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function statusDesc(status: string): string {
  if (order.value?.channel_code === 'store') {
    if (status === 'confirmed') return t('门店正在备货');
    if (status === 'shipped') return t('请携带自提码到店提货');
    if (status === 'delivered') return t('自提已完成');
  }
  return STATUS_DESCS[status] ? t(STATUS_DESCS[status]) : '';
}

const pickupHint = computed(() => {
  const ext = order.value?.store;
  if (!ext) return '';
  if (ext.pickup_status === 'cancelled') return t('订单已取消，无需到店');
  if (ext.pickup_status === 'picked_up') return t('商品已提走，感谢您的光临');
  if (ext.pickup_status === 'ready') return t('门店已备货完成，请携带自提码到店提货');
  return order.value?.status === 'pending'
    ? t('完成支付后门店将为您备货')
    : t('门店备货中，完成后会通知您');
});

function specText(item: OrderItem): string {
  return (item.specs_snapshot || [])
    .map((s) => s.value)
    .filter(Boolean)
    .join(' / ');
}

function formatTime(value: string): string {
  return (value || '').replace('T', ' ').slice(0, 16);
}

const CONTRACT_LABELS: Record<string, string> = {
  created: '已创建',
  signing: '签署中',
  signed: '已签署',
  revoked: '已撤销',
  failed: '签署失败',
};

function contractLabel(status: string): string {
  return CONTRACT_LABELS[status] || status;
}

const canSignContract = computed(() => {
  const c = order.value?.contract;
  return !!c?.sign_url && (c.status === 'created' || c.status === 'signing');
});

const showBottomBar = computed(() =>
  ['pending', 'confirmed', 'shipped', 'delivered'].includes(order.value?.status || ''),
);

const hasActiveAftersale = computed(() => {
  const status = order.value?.aftersale?.status;
  return !!status && ['pending', 'waiting_return', 'reviewing'].includes(status);
});

const canApplyAftersale = computed(() => {
  const status = order.value?.status;
  if (!['confirmed', 'shipped', 'delivered'].includes(status || '')) return false;
  return !hasActiveAftersale.value;
});

function goAftersale() {
  const id = order.value?.aftersale?.id;
  if (!id) return;
  uni.navigateTo({ url: `/pages/aftersale/detail?id=${id}` });
}

function goApplyAftersale() {
  const id = order.value?.id;
  if (!id) return;
  uni.navigateTo({ url: `/pages/aftersale/apply?id=${id}` });
}

function goReview() {
  const id = order.value?.id;
  if (!id) return;
  uni.navigateTo({ url: `/pages/review/create?id=${id}` });
}

function goMyReviews() {
  uni.navigateTo({ url: '/pages/review/mine' });
}

function handleSignContract() {
  const url = order.value?.contract?.sign_url;
  if (!url) return;
  if (url.includes('mock.')) {
    uni.showToast({ title: t('调试环境：模拟签署链接（生产环境将打开签章平台）'), icon: 'none' });
    return;
  }
  // #ifdef MP-WEIXIN
  uni.navigateTo({ url: `/pages/webview/index?url=${encodeURIComponent(url)}` });
  // #endif
  // #ifdef H5
  window.open(url);
  // #endif
}

async function handlePay() {
  if (acting.value) return;
  const channel = await pickPayChannel();
  if (!channel) return;
  acting.value = true;
  try {
    const message = await payOrderConfirm(orderId, channel);
    uni.showToast({ title: message, icon: 'success' });
    await load();
  } catch (e) {
    uni.showToast({ title: (e as Error).message || t('支付失败'), icon: 'none' });
  } finally {
    acting.value = false;
  }
}

function handleCancel() {
  uni.showModal({
    title: t('取消订单'),
    content: t('确定取消该订单吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      acting.value = true;
      try {
        await orderApi.cancel(orderId);
        uni.showToast({ title: t('订单已取消'), icon: 'success' });
        await load();
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      } finally {
        acting.value = false;
      }
    },
  });
}

function handleConfirm() {
  uni.showModal({
    title: t('确认收货'),
    content: t('确认已收到商品吗？'),
    success: async (res) => {
      if (!res.confirm) return;
      acting.value = true;
      try {
        await orderApi.complete(orderId);
        uni.showToast({ title: t('已确认收货'), icon: 'success' });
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
.status-banner.bg-delivered,
.status-banner.bg-cancelled,
.status-banner.bg-refunded {
  background: #999;
}
.status-banner.bg-confirmed {
  background: #1677ff;
}
.status-banner.bg-shipped {
  background: #07c160;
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
.goods {
  display: flex;
  padding: 16rpx 0;
  border-bottom: 1rpx solid #f5f5f5;
}
.goods:last-child {
  border-bottom: none;
}
.goods-img {
  width: 140rpx;
  height: 140rpx;
  border-radius: 12rpx;
  background: #f5f5f5;
  flex-shrink: 0;
}
.goods-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 44rpx;
}
.goods-info {
  flex: 1;
  margin-left: 20rpx;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.goods-name {
  font-size: 28rpx;
  color: #333;
  line-height: 1.4;
}
.goods-spec {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
}
.goods-row {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.goods-price {
  color: #ff5000;
  font-size: 28rpx;
  font-weight: 600;
}
.goods-qty {
  font-size: 26rpx;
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
.info-value.receiver {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.receiver-addr {
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #666;
}
.discount {
  color: #ff5000;
}
.link-value {
  color: #ff5000;
}
.amount {
  color: #ff5000;
  font-size: 30rpx;
  font-weight: 600;
}
.contract-sign-btn {
  margin-top: 20rpx;
  height: 76rpx;
  line-height: 76rpx;
  text-align: center;
  background: #ff5000;
  color: #fff;
  border-radius: 38rpx;
  font-size: 28rpx;
}
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: var(--window-bottom, 0);
  height: 104rpx;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 0 24rpx;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
  z-index: 10;
}
.bottom-btn {
  margin-left: 20rpx;
  padding: 0 44rpx;
  height: 72rpx;
  line-height: 72rpx;
  border-radius: 36rpx;
  font-size: 28rpx;
}
.bottom-btn.primary {
  background: #ff5000;
  color: #fff;
}
.bottom-btn.outline {
  border: 2rpx solid #ccc;
  color: #666;
}
.bottom-btn.disabled {
  opacity: 0.5;
}
.placeholder {
  display: flex;
  justify-content: center;
  padding-top: 200rpx;
}
.ph-title {
  font-size: 30rpx;
  color: #999;
}
.store-section {
  border: 2rpx solid #ffe0d0;
  background: #fffaf7;
}
.store-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.store-name {
  font-size: 30rpx;
  font-weight: 600;
  color: #333;
}
.store-status {
  font-size: 22rpx;
  color: #ff5000;
  background: #fff2ec;
  padding: 4rpx 14rpx;
  border-radius: 16rpx;
}
.pickup-box {
  display: flex;
  align-items: baseline;
  margin: 18rpx 0 6rpx;
  padding: 18rpx 22rpx;
  border-radius: 12rpx;
  background: #fff;
  border: 1rpx dashed #ffb08a;
}
.pickup-label {
  font-size: 24rpx;
  color: #666;
  margin-right: 18rpx;
}
.pickup-code {
  font-size: 44rpx;
  font-weight: 700;
  letter-spacing: 6rpx;
  color: #ff5000;
}
.store-line {
  display: block;
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #666;
  line-height: 34rpx;
}
.store-hint {
  display: block;
  margin-top: 14rpx;
  font-size: 22rpx;
  color: #ff5000;
}
</style>
