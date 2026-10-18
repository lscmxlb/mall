<template>
  <view class="product-card" @click="goDetail">
    <view class="product-card-img">
      <image
        v-if="imageUrl"
        class="product-card-img-inner"
        :src="imageUrl"
        mode="aspectFill"
      />
      <view v-else class="product-card-placeholder">
        <text>📦</text>
      </view>
      <text v-if="product.is_featured" class="product-card-tag">{{ $t("热门") }}</text>
    </view>
    <view class="product-card-info">
      <text class="product-card-title">{{ product.title }}</text>
      <view class="product-card-bottom">
        <text class="product-card-price">¥{{ formatPrice(product.price_min) }}</text>
        <text v-if="hasPriceRange" class="product-card-price-sub">{{ $t("起") }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { formatPrice, mediaUrl, type Product } from '@/api/product';

const props = defineProps<{ product: Product }>();

const imageUrl = computed(() =>
  props.product.featured_image?.url ? mediaUrl(props.product.featured_image.url) : '',
);

const hasPriceRange = computed(
  () => Number(props.product.price_max) > Number(props.product.price_min),
);

function goDetail() {
  uni.navigateTo({ url: `/pages/product/detail?id=${props.product.id}` });
}
</script>

<style scoped>
.product-card {
  background: #fff;
  border-radius: 16rpx;
  overflow: hidden;
}
.product-card-img {
  position: relative;
  width: 100%;
  height: 320rpx;
  background: #f7f7f7;
}
.product-card-img-inner {
  width: 100%;
  height: 100%;
}
.product-card-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 64rpx;
}
.product-card-tag {
  position: absolute;
  top: 12rpx;
  left: 12rpx;
  padding: 4rpx 14rpx;
  border-radius: 20rpx;
  background: #ff5000;
  color: #fff;
  font-size: 20rpx;
}
.product-card-info {
  padding: 16rpx 20rpx 20rpx;
}
.product-card-title {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  font-size: 26rpx;
  line-height: 36rpx;
  color: #333;
  min-height: 72rpx;
}
.product-card-bottom {
  margin-top: 12rpx;
  display: flex;
  align-items: baseline;
}
.product-card-price {
  color: #ff5000;
  font-size: 32rpx;
  font-weight: 600;
}
.product-card-price-sub {
  margin-left: 6rpx;
  color: #ff5000;
  font-size: 22rpx;
}
</style>
