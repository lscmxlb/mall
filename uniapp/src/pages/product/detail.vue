<template>
  <view class="page">
    <template v-if="product">
      <!-- 图片轮播 -->
      <swiper
        v-if="imageUrls.length"
        class="gallery"
        circular
        indicator-dots
        indicator-active-color="#ff5000"
      >
        <swiper-item v-for="(url, index) in imageUrls" :key="index">
          <image class="gallery-img" :src="url" mode="aspectFill" />
        </swiper-item>
      </swiper>
      <view v-else class="gallery gallery-placeholder">
        <text>📦</text>
      </view>

      <!-- 价格与标题 -->
      <view class="card info-card">
        <view class="price-row">
          <text class="price">¥{{ displayPrice }}</text>
          <text v-if="displayOriginalPrice" class="price-original">¥{{ displayOriginalPrice }}</text>
          <text v-if="showPriceRange" class="price-range">{{ $t("起") }}</text>
        </view>
        <text class="title">{{ product.title }}</text>
        <text v-if="product.summary" class="summary">{{ product.summary }}</text>
        <view class="meta-row">
          <text class="meta">{{ $t("库存") }} {{ displayStock }}</text>
          <text v-if="product.material_type_display" class="meta">{{ product.material_type_display }}</text>
        </view>
      </view>

      <!-- SKU 选择 -->
      <view v-if="activeSkus.length" class="card sku-card">
        <text class="card-title">{{ $t("选择规格") }}</text>
        <view class="sku-list">
          <view
            v-for="sku in activeSkus"
            :key="sku.id"
            class="sku-item"
            :class="{ active: selectedSkuId === sku.id, disabled: sku.stock <= 0 }"
            @click="selectSku(sku)"
          >
            <text class="sku-name">{{ sku.spec_display || sku.code }}</text>
            <text class="sku-stock">{{ sku.stock > 0 ? $t('库存') + sku.stock : $t('售罄') }}</text>
          </view>
        </view>
      </view>

      <!-- 数量 -->
      <view class="card qty-card">
        <text class="card-title">{{ $t("购买数量") }}</text>
        <view class="stepper">
          <view class="stepper-btn" :class="{ disabled: quantity <= 1 }" @click="decrease">−</view>
          <text class="stepper-value">{{ quantity }}</text>
          <view class="stepper-btn" :class="{ disabled: quantity >= maxQuantity }" @click="increase">＋</view>
        </view>
      </view>

      <!-- 详情简介 -->
      <view v-if="product.content" class="card detail-card">
        <text class="card-title">{{ $t("商品详情") }}</text>
        <rich-text class="detail-content" :nodes="product.content" />
      </view>
    </template>

    <view v-else-if="loading" class="state-tip">
      <text>{{ $t("加载中...") }}</text>
    </view>
    <view v-else class="state-tip">
      <text>{{ $t("商品不存在或已下架") }}</text>
    </view>

    <!-- 底部操作栏 -->
    <view class="action-bar">
      <view class="action-cart" @click="goCart">
        <text class="action-cart-icon">🛒</text>
        <text class="action-cart-label">{{ $t("购物车") }}</text>
      </view>
      <view
        class="action-btn"
        :class="{ disabled: soldOut || loading }"
        @click="handleAddToCart"
      >
        <text>{{ soldOut ? $t('已售罄') : needSelectSku && !selectedSku ? $t('请选择规格') : $t('加入购物车') }}</text>
      </view>
    </view>
    <view class="action-bar-holder" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { formatPrice, mediaUrl, productApi, type Product, type Sku } from '@/api/product';
import { cartApi } from '@/api/cart';
import { requireLogin } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';
import { t } from '@/i18n';

const product = ref<Product | null>(null);
const imageUrls = ref<string[]>([]);
const selectedSkuId = ref<number | null>(null);
const quantity = ref(1);
const loading = ref(true);
const adding = ref(false);

onLoad((options) => {
  const id = Number(options?.id);
  if (!id) {
    loading.value = false;
    return;
  }
  loadDetail(id);
});

const activeSkus = computed<Sku[]>(() => (product.value?.skus || []).filter((s) => s.is_active));
const selectedSku = computed<Sku | null>(
  () => activeSkus.value.find((s) => s.id === selectedSkuId.value) || null,
);
const needSelectSku = computed(() => activeSkus.value.length > 1);

const displayPrice = computed(() =>
  formatPrice(selectedSku.value ? selectedSku.value.price : product.value?.price_min),
);
const displayOriginalPrice = computed(() => {
  const value = selectedSku.value?.original_price;
  return value ? formatPrice(value) : '';
});
const showPriceRange = computed(
  () =>
    !selectedSku.value &&
    !!product.value &&
    Number(product.value.price_max) > Number(product.value.price_min),
);
const displayStock = computed(() => {
  if (!product.value) return 0;
  return selectedSku.value ? selectedSku.value.stock : product.value.stock;
});
const soldOut = computed(() => {
  if (!product.value) return true;
  if (!activeSkus.value.length) return true;
  return selectedSku.value
    ? selectedSku.value.stock <= 0
    : activeSkus.value.every((s) => s.stock <= 0);
});
const maxQuantity = computed(() => {
  const stock = displayStock.value;
  if (needSelectSku.value && !selectedSku.value) return 99;
  return Math.max(1, Math.min(stock || 1, 99));
});

async function loadDetail(id: number) {
  loading.value = true;
  try {
    const [detail, images] = await Promise.all([
      productApi.getDetail(id),
      productApi.getImages(id).catch(() => [] as any[]),
    ]);
    product.value = detail;
    const list = Array.isArray(images) ? images : (images as any).results || [];
    const urls = list
      .map((img: any) => (img.image?.url ? mediaUrl(img.image.url) : ''))
      .filter(Boolean);
    if (!urls.length && detail.featured_image?.url) {
      urls.push(mediaUrl(detail.featured_image.url));
    }
    imageUrls.value = urls;

    const skus = (detail.skus || []).filter((s) => s.is_active);
    if (skus.length === 1) {
      selectedSkuId.value = skus[0].id;
    }
    uni.setNavigationBarTitle({ title: detail.title || t('商品详情') });
  } catch {
    product.value = null;
  }
  loading.value = false;
}

function selectSku(sku: Sku) {
  if (sku.stock <= 0) return;
  selectedSkuId.value = sku.id;
  quantity.value = Math.min(quantity.value, Math.max(1, Math.min(sku.stock, 99)));
}

function decrease() {
  if (quantity.value > 1) quantity.value -= 1;
}

function increase() {
  if (quantity.value < maxQuantity.value) {
    quantity.value += 1;
  } else {
    uni.showToast({ title: `${t('最多可购')} ${maxQuantity.value} ${t('件')}`, icon: 'none' });
  }
}

function goCart() {
  uni.switchTab({ url: '/pages/cart/index' });
}

async function handleAddToCart() {
  if (!product.value || adding.value) return;
  if (soldOut.value) return;
  if (!requireLogin()) return;
  if (needSelectSku.value && !selectedSku.value) {
    uni.showToast({ title: t('请选择商品规格'), icon: 'none' });
    return;
  }
  adding.value = true;
  try {
    await cartApi.add(product.value.id, selectedSku.value?.id ?? null, quantity.value);
    refreshCartBadge();
    uni.showToast({ title: t('已加入购物车'), icon: 'success' });
  } catch (err: any) {
    uni.showToast({ title: err?.message || t('操作失败'), icon: 'none' });
  }
  adding.value = false;
}
</script>

<style scoped>
.page {
  padding-bottom: 24rpx;
}
.gallery {
  height: 750rpx;
  background: #f7f7f7;
}
.gallery-img {
  width: 100%;
  height: 100%;
}
.gallery-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 120rpx;
}
.card {
  margin: 16rpx 16rpx 0;
  padding: 24rpx;
  background: #fff;
  border-radius: 16rpx;
}
.price-row {
  display: flex;
  align-items: baseline;
}
.price {
  color: #ff5000;
  font-size: 44rpx;
  font-weight: 700;
}
.price-original {
  margin-left: 16rpx;
  color: #999;
  font-size: 26rpx;
  text-decoration: line-through;
}
.price-range {
  margin-left: 8rpx;
  color: #ff5000;
  font-size: 24rpx;
}
.title {
  display: block;
  margin-top: 16rpx;
  font-size: 32rpx;
  font-weight: 600;
  line-height: 44rpx;
  color: #333;
}
.summary {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.meta-row {
  display: flex;
  justify-content: space-between;
  margin-top: 16rpx;
}
.meta {
  font-size: 22rpx;
  color: #999;
}
.card-title {
  display: block;
  margin-bottom: 20rpx;
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}
.sku-list {
  display: flex;
  flex-wrap: wrap;
}
.sku-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 140rpx;
  padding: 16rpx 24rpx;
  margin: 0 16rpx 16rpx 0;
  border-radius: 12rpx;
  background: #f5f5f5;
  border: 2rpx solid transparent;
}
.sku-item.active {
  background: #fff2ec;
  border-color: #ff5000;
}
.sku-item.disabled {
  opacity: 0.4;
}
.sku-name {
  font-size: 26rpx;
  color: #333;
}
.sku-stock {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #999;
}
.qty-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.qty-card .card-title {
  margin-bottom: 0;
}
.stepper {
  display: flex;
  align-items: center;
}
.stepper-btn {
  width: 56rpx;
  height: 56rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f5f5;
  border-radius: 8rpx;
  font-size: 32rpx;
  color: #333;
}
.stepper-btn.disabled {
  color: #ccc;
}
.stepper-value {
  min-width: 88rpx;
  text-align: center;
  font-size: 28rpx;
  color: #333;
}
.detail-content {
  font-size: 26rpx;
  color: #666;
  line-height: 40rpx;
}
.state-tip {
  padding: 120rpx 0;
  text-align: center;
  font-size: 26rpx;
  color: #999;
}
.action-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
}
.action-bar-holder {
  height: 120rpx;
}
.action-cart {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-right: 32rpx;
}
.action-cart-icon {
  font-size: 40rpx;
}
.action-cart-label {
  font-size: 20rpx;
  color: #666;
}
.action-btn {
  flex: 1;
  height: 80rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 40rpx;
  background: #ff5000;
  color: #fff;
  font-size: 30rpx;
}
.action-btn.disabled {
  background: #ccc;
}
</style>
