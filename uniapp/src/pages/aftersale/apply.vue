<template>
  <view class="page" v-if="order">
    <!-- 订单信息 -->
    <view class="section">
      <view class="section-title">{{ $t("申请订单") }}</view>
      <view class="order-head">
        <text class="order-no">{{ order.order_number }}</text>
        <text class="order-amount">¥{{ Number(order.final_amount).toFixed(2) }}</text>
      </view>
      <view v-for="(item, index) in order.items || []" :key="index" class="order-item">
        <text class="order-item-name">{{ item.product_name }}</text>
        <text class="order-item-qty">×{{ item.quantity }}</text>
      </view>
    </view>

    <!-- 售后类型 -->
    <view class="section">
      <view class="section-title">{{ $t("售后类型") }}</view>
      <view class="type-list">
        <view
          v-for="option in TYPE_OPTIONS"
          :key="option.key"
          class="type-item"
          :class="{ active: form.type === option.key }"
          @click="form.type = option.key"
        >
          <view class="type-main">
            <text class="type-name">{{ $t(option.label) }}</text>
            <text class="type-desc">{{ $t(option.desc) }}</text>
          </view>
          <text class="type-radio">{{ form.type === option.key ? '●' : '○' }}</text>
        </view>
      </view>
    </view>

    <!-- 退款金额 -->
    <view class="section">
      <view class="section-title">{{ $t("退款金额") }}</view>
      <view class="amount-row">
        <text class="amount-symbol">¥</text>
        <input
          class="amount-input"
          type="digit"
          v-model="form.amount"
          :placeholder="$t('请输入退款金额')"
        />
        <text class="amount-max" @click="fillFull">{{ $t("全额") }}</text>
      </view>
      <text class="hint">{{ $t("最多可退") }} ¥{{ Number(order.final_amount).toFixed(2) }}</text>
    </view>

    <!-- 申请原因 -->
    <view class="section">
      <view class="section-title">{{ $t("申请原因") }}</view>
      <textarea
        class="reason-input"
        v-model="form.reason"
        maxlength="200"
        :placeholder="$t('请描述退款/退货原因，便于商家审核')"
      />
      <text class="counter">{{ form.reason.length }}/200</text>
    </view>

    <!-- 凭证图片 -->
    <view class="section">
      <view class="section-title">{{ $t("上传凭证") }}（{{ $t("选填，最多 9 张") }}）</view>
      <ImageUploader v-model="images" :max="9" />
    </view>

    <!-- 提交 -->
    <view class="bottom-bar">
      <view class="submit-btn" :class="{ disabled: submitting }" @click="submit">
        {{ submitting ? $t("提交中...") : $t("提交申请") }}
      </view>
    </view>
  </view>

  <view v-else-if="!loading" class="state-tip">
    <text>{{ $t("订单不存在") }}</text>
  </view>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { orderApi, type Order } from '@/api/order';
import { aftersaleApi, type AftersaleType } from '@/api/aftersale';
import type { UploadedMedia } from '@/api/client';
import ImageUploader from '@/components/ImageUploader.vue';
import { requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const TYPE_OPTIONS: { key: AftersaleType; label: string; desc: string }[] = [
  { key: 'only_refund', label: '仅退款', desc: '未收到货或无需退货，退款原路退回' },
  { key: 'return_refund', label: '退货退款', desc: '已收到货，需寄回商品后退款' },
];

const order = ref<Order | null>(null);
const loading = ref(true);
const submitting = ref(false);
const images = ref<UploadedMedia[]>([]);
let orderId = 0;

const form = reactive({
  type: 'only_refund' as AftersaleType,
  amount: '',
  reason: '',
});

onLoad((options?: Record<string, string>) => {
  if (!requireLogin()) return;
  orderId = Number(options?.id || options?.order_id || 0);
  if (options?.type === 'return_refund' || options?.type === 'only_refund') {
    form.type = options.type;
  }
  load();
});

async function load() {
  if (!orderId) {
    loading.value = false;
    return;
  }
  try {
    order.value = await orderApi.getDetail(orderId);
    form.amount = Number(order.value.final_amount || 0).toFixed(2);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function fillFull() {
  if (order.value) form.amount = Number(order.value.final_amount || 0).toFixed(2);
}

async function submit() {
  if (!order.value || submitting.value) return;
  const maxAmount = Number(order.value.final_amount || 0);
  const amount = Number(form.amount);
  if (!form.type) {
    uni.showToast({ title: t('请选择售后类型'), icon: 'none' });
    return;
  }
  if (!amount || Number.isNaN(amount) || amount <= 0) {
    uni.showToast({ title: t('请输入正确的退款金额'), icon: 'none' });
    return;
  }
  if (amount > maxAmount) {
    uni.showToast({ title: t('退款金额不能超过订单实付金额'), icon: 'none' });
    return;
  }
  if (!form.reason.trim()) {
    uni.showToast({ title: t('请填写申请原因'), icon: 'none' });
    return;
  }
  submitting.value = true;
  try {
    const res = await aftersaleApi.apply({
      order_id: order.value.id,
      type: form.type,
      amount: amount.toFixed(2),
      reason: form.reason.trim(),
      images: images.value.map((item) => item.url).filter(Boolean),
    });
    uni.showToast({ title: res.message || t('售后申请已提交'), icon: 'success' });
    uni.redirectTo({ url: `/pages/aftersale/detail?id=${res.id}` });
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.page {
  padding: 20rpx 20rpx 200rpx;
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
.order-amount {
  font-size: 28rpx;
  font-weight: 600;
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
  flex-shrink: 0;
}
.type-list {
  display: flex;
  flex-direction: column;
}
.type-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20rpx;
  border-radius: 12rpx;
  border: 2rpx solid #eee;
  margin-bottom: 16rpx;
}
.type-item:last-child {
  margin-bottom: 0;
}
.type-item.active {
  border-color: #ff5000;
  background: #fff7f3;
}
.type-main {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}
.type-name {
  font-size: 28rpx;
  color: #333;
  font-weight: 600;
}
.type-desc {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
}
.type-radio {
  margin-left: 20rpx;
  color: #ff5000;
  font-size: 28rpx;
}
.amount-row {
  display: flex;
  align-items: center;
  border-bottom: 1rpx solid #f0f0f0;
  padding-bottom: 12rpx;
}
.amount-symbol {
  font-size: 34rpx;
  color: #333;
  margin-right: 10rpx;
}
.amount-input {
  flex: 1;
  font-size: 34rpx;
  color: #333;
}
.amount-max {
  font-size: 24rpx;
  color: #ff5000;
  padding-left: 20rpx;
}
.hint {
  display: block;
  margin-top: 12rpx;
  font-size: 22rpx;
  color: #bbb;
}
.reason-input {
  width: 100%;
  min-height: 180rpx;
  font-size: 26rpx;
  color: #333;
  line-height: 40rpx;
}
.counter {
  display: block;
  text-align: right;
  font-size: 22rpx;
  color: #bbb;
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
.submit-btn {
  height: 84rpx;
  line-height: 84rpx;
  text-align: center;
  border-radius: 42rpx;
  background: #ff5000;
  color: #fff;
  font-size: 30rpx;
}
.submit-btn.disabled {
  opacity: 0.6;
}
.state-tip {
  padding: 120rpx 0;
  text-align: center;
  font-size: 26rpx;
  color: #999;
}
</style>