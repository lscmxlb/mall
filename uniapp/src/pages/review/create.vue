<template>
  <view class="page" v-if="order">
    <!-- 已评价提示 -->
    <view v-if="order.review" class="section tip-section">
      <text class="tip-title">{{ $t("该订单已评价") }}</text>
      <text class="tip-desc">{{ $t("评价审核通过后将在商品页展示") }}</text>
      <view class="tip-btn" @click="goMine">{{ $t("查看我的评价") }}</view>
    </view>

    <template v-else>
      <!-- 商品 -->
      <view class="section">
        <view class="section-title">{{ $t("评价商品") }}</view>
        <view v-if="products.length > 1" class="product-list">
          <view
            v-for="item in products"
            :key="item.id"
            class="product-chip"
            :class="{ active: selectedProductId === item.id }"
            @click="selectedProductId = item.id"
          >
            {{ item.title }}
          </view>
        </view>
        <view v-else-if="products.length === 1" class="product-single">
          {{ products[0].title }}
        </view>
        <text v-else class="hint">{{ $t("订单商品信息缺失，暂无法评价") }}</text>
      </view>

      <!-- 评分 -->
      <view class="section">
        <view class="section-title">{{ $t("商品评分") }}</view>
        <view class="stars">
          <text
            v-for="star in 5"
            :key="star"
            class="star"
            :class="{ active: star <= rating }"
            @click="rating = star"
          >★</text>
          <text class="rating-text">{{ RATING_TEXT[rating] || '' }}</text>
        </view>
      </view>

      <!-- 评价内容 -->
      <view class="section">
        <view class="section-title">{{ $t("评价内容") }}</view>
        <textarea
          class="content-input"
          v-model="content"
          maxlength="500"
          :placeholder="$t('说说商品的使用感受，帮助更多买家')"
        />
        <text class="counter">{{ content.length }}/500</text>
      </view>

      <!-- 图片 -->
      <view class="section">
        <view class="section-title">{{ $t("图片") }}（{{ $t("选填，最多 6 张") }}）</view>
        <ImageUploader v-model="images" :max="6" />
      </view>

      <view class="bottom-bar">
        <view class="submit-btn" :class="{ disabled: submitting }" @click="submit">
          {{ submitting ? $t("提交中...") : $t("发布评价") }}
        </view>
      </view>
    </template>
  </view>

  <view v-else-if="!loading" class="state-tip">
    <text>{{ $t("订单不存在") }}</text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { orderApi, type Order } from '@/api/order';
import { reviewApi } from '@/api/review';
import type { UploadedMedia } from '@/api/client';
import ImageUploader from '@/components/ImageUploader.vue';
import { requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const RATING_TEXT: Record<number, string> = {
  1: '非常差',
  2: '较差',
  3: '一般',
  4: '满意',
  5: '非常满意',
};

const order = ref<Order | null>(null);
const loading = ref(true);
const submitting = ref(false);
const selectedProductId = ref(0);
const rating = ref(5);
const content = ref('');
const images = ref<UploadedMedia[]>([]);
let orderId = 0;

const products = computed(() => {
  const seen = new Set<number>();
  const list: { id: number; title: string }[] = [];
  for (const item of order.value?.items || []) {
    const id = item.product?.id;
    if (!id || seen.has(id)) continue;
    seen.add(id);
    list.push({ id, title: item.product_name });
  }
  return list;
});

onLoad((options?: Record<string, string>) => {
  if (!requireLogin()) return;
  orderId = Number(options?.id || options?.order_id || 0);
  load();
});

async function load() {
  if (!orderId) {
    loading.value = false;
    return;
  }
  try {
    order.value = await orderApi.getDetail(orderId);
    if (products.value.length) selectedProductId.value = products.value[0].id;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

async function submit() {
  if (!order.value || submitting.value) return;
  if (order.value.status !== 'delivered') {
    uni.showToast({ title: t('订单完成后才能评价'), icon: 'none' });
    return;
  }
  if (!selectedProductId.value) {
    uni.showToast({ title: t('请选择要评价的商品'), icon: 'none' });
    return;
  }
  if (!rating.value) {
    uni.showToast({ title: t('请选择评分'), icon: 'none' });
    return;
  }
  submitting.value = true;
  try {
    await reviewApi.create({
      order: order.value.id,
      product: selectedProductId.value,
      rating: rating.value,
      content: content.value.trim(),
      images: images.value.map((item) => item.id).filter(Boolean),
    });
    uni.showToast({ title: t('评价已提交，等待审核'), icon: 'none' });
    setTimeout(() => {
      uni.redirectTo({ url: '/pages/review/mine' });
    }, 800);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    submitting.value = false;
  }
}

function goMine() {
  uni.redirectTo({ url: '/pages/review/mine' });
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
.tip-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 60rpx 24rpx;
}
.tip-title {
  font-size: 30rpx;
  color: #333;
  font-weight: 600;
}
.tip-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.tip-btn {
  margin-top: 32rpx;
  padding: 14rpx 40rpx;
  border-radius: 32rpx;
  border: 1rpx solid #ff5000;
  color: #ff5000;
  font-size: 26rpx;
}
.product-list {
  display: flex;
  flex-wrap: wrap;
}
.product-chip {
  padding: 14rpx 24rpx;
  margin: 0 16rpx 16rpx 0;
  border-radius: 10rpx;
  background: #f5f5f5;
  border: 2rpx solid transparent;
  font-size: 24rpx;
  color: #333;
}
.product-chip.active {
  background: #fff2ec;
  border-color: #ff5000;
  color: #ff5000;
}
.product-single {
  font-size: 26rpx;
  color: #333;
}
.hint {
  font-size: 24rpx;
  color: #999;
}
.stars {
  display: flex;
  align-items: center;
}
.star {
  font-size: 52rpx;
  color: #ddd;
  margin-right: 12rpx;
}
.star.active {
  color: #ffb400;
}
.rating-text {
  margin-left: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.content-input {
  width: 100%;
  min-height: 200rpx;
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