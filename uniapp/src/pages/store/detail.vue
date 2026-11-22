<template>
  <view class="page">
    <template v-if="store">
      <view class="hero">
        <view class="hero-head">
          <text class="hero-name">{{ store.name }}</text>
          <text class="hero-tag">{{ $t("自提门店") }}</text>
        </view>
        <text class="hero-line">📍 {{ store.full_address || store.address }}</text>
        <text class="hero-line">🕘 {{ $t("营业时间") }} {{ store.business_hours }}</text>
        <view class="hero-actions">
          <view class="hero-btn" @click="callStore">📞 {{ $t("联系门店") }}</view>
        </view>
      </view>

      <view class="section-title">{{ $t("门店在售商品") }}</view>

      <view v-if="products.length" class="products">
        <view v-for="item in products" :key="item.id" class="product-card">
          <image
            v-if="item.featured_image?.url"
            class="product-img"
            :src="mediaUrl(item.featured_image.url)"
            mode="aspectFill"
          />
          <view v-else class="product-img product-img-empty"><text>📦</text></view>
          <view class="product-info">
            <text class="product-name">{{ item.title }}</text>
            <text v-if="item.summary" class="product-summary">{{ item.summary }}</text>
            <view class="product-price-row">
              <text class="product-price">¥{{ priceText(item) }}</text>
              <text class="product-stock">{{ item.stock > 0 ? $t('库存') + item.stock : $t('售罄') }}</text>
            </view>
            <view class="product-actions">
              <text class="product-hint">{{ $t("到店自提") }}</text>
              <view
                class="product-btn"
                :class="{ disabled: item.stock <= 0 }"
                @click="startPickup(item)"
              >
                {{ item.stock > 0 ? $t("立即自提") : $t("已售罄") }}
              </view>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="!loading" class="placeholder">
        <text class="ph-icon">🛍️</text>
        <text class="ph-title">{{ $t("该门店暂未上架商品") }}</text>
      </view>

      <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
    </template>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-title">{{ $t("门店不存在或未营业") }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad, onPullDownRefresh } from '@dcloudio/uni-app';
import { mediaUrl, formatPrice } from '@/api/product';
import { storeApi, type StoreInfo, type StoreProduct } from '@/api/store';
import { t } from '@/i18n';

const store = ref<StoreInfo | null>(null);
const products = ref<StoreProduct[]>([]);
const loading = ref(true);
let storeId = 0;

onLoad((options) => {
  storeId = Number(options?.id);
  if (!storeId) {
    loading.value = false;
    return;
  }
  load();
});

onPullDownRefresh(async () => {
  await load();
  uni.stopPullDownRefresh();
});

async function load() {
  loading.value = true;
  try {
    const res = await storeApi.detail(storeId);
    store.value = res.store;
    products.value = res.products || [];
    uni.setNavigationBarTitle({ title: res.store?.name || t('门店详情') });
  } catch {
    store.value = null;
    products.value = [];
  }
  loading.value = false;
}

function priceText(item: StoreProduct): string {
  if (Number(item.price_max) > Number(item.price_min)) {
    return `${formatPrice(item.price_min)} - ${formatPrice(item.price_max)}`;
  }
  return formatPrice(item.price_min);
}

function startPickup(item: StoreProduct) {
  if (item.stock <= 0) return;
  uni.navigateTo({
    url: `/pages/store/checkout?store_id=${storeId}&product_id=${item.id}`,
  });
}

function callStore() {
  const phone = store.value?.phone;
  if (!phone) return;
  uni.makePhoneCall({ phoneNumber: phone, fail: () => {} });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 40rpx;
}
.hero {
  padding: 30rpx 28rpx;
  border-radius: 20rpx;
  background: linear-gradient(135deg, #ff8c5a, #ff5000);
  color: #fff;
}
.hero-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.hero-name {
  font-size: 36rpx;
  font-weight: 700;
}
.hero-tag {
  font-size: 20rpx;
  padding: 4rpx 14rpx;
  border-radius: 16rpx;
  background: rgba(255, 255, 255, 0.2);
}
.hero-line {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  opacity: 0.92;
}
.hero-actions {
  display: flex;
  margin-top: 20rpx;
}
.hero-btn {
  padding: 12rpx 28rpx;
  border-radius: 30rpx;
  background: #fff;
  color: #ff5000;
  font-size: 24rpx;
}
.section-title {
  margin: 28rpx 4rpx 16rpx;
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}
.product-card {
  display: flex;
  background: #fff;
  border-radius: 16rpx;
  padding: 20rpx;
  margin-bottom: 18rpx;
}
.product-img {
  width: 176rpx;
  height: 176rpx;
  border-radius: 12rpx;
  background: #f7f7f7;
  flex-shrink: 0;
}
.product-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 64rpx;
}
.product-info {
  flex: 1;
  margin-left: 20rpx;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.product-name {
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
  line-height: 38rpx;
}
.product-summary {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.product-price-row {
  display: flex;
  align-items: baseline;
  margin-top: 10rpx;
}
.product-price {
  font-size: 32rpx;
  font-weight: 700;
  color: #ff5000;
}
.product-stock {
  margin-left: 14rpx;
  font-size: 22rpx;
  color: #999;
}
.product-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
}
.product-hint {
  font-size: 22rpx;
  color: #ff5000;
}
.product-btn {
  padding: 10rpx 26rpx;
  border-radius: 26rpx;
  background: #ff5000;
  color: #fff;
  font-size: 24rpx;
}
.product-btn.disabled {
  background: #ccc;
}
.placeholder {
  margin-top: 30rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 100rpx 40rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 18rpx;
  font-size: 26rpx;
  color: #999;
}
.loading-tip {
  text-align: center;
  padding: 40rpx;
  font-size: 26rpx;
  color: #999;
}
</style>
