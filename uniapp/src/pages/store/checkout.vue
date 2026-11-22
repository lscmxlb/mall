<template>
  <view class="page">
    <template v-if="store && product">
      <view class="section store-card">
        <view class="section-title">{{ $t("自提门店") }}</view>
        <text class="store-name">{{ store.name }}</text>
        <text class="store-line">📍 {{ store.full_address || store.address }}</text>
        <text class="store-line">🕘 {{ store.business_hours }}</text>
      </view>

      <view class="section goods">
        <image
          v-if="product.featured_image?.url"
          class="goods-img"
          :src="mediaUrl(product.featured_image.url)"
          mode="aspectFill"
        />
        <view v-else class="goods-img goods-img-empty"><text>📦</text></view>
        <view class="goods-info">
          <text class="goods-name">{{ product.title }}</text>
          <text v-if="selectedSku?.spec_display" class="goods-spec">{{ selectedSku.spec_display }}</text>
          <view class="goods-price-row">
            <text class="goods-price">¥{{ formatPrice(unitPrice) }}</text>
            <text class="goods-stock">{{ $t("库存") }} {{ maxQuantity }}</text>
          </view>
        </view>
      </view>

      <view v-if="skuOptions.length" class="section">
        <view class="section-title">{{ $t("选择规格") }}</view>
        <view class="sku-list">
          <view
            v-for="sku in skuOptions"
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

      <view class="section qty-card">
        <text class="section-title qty-title">{{ $t("购买数量") }}</text>
        <view class="stepper">
          <view class="stepper-btn" :class="{ disabled: quantity <= 1 }" @click="decrease">−</view>
          <text class="stepper-value">{{ quantity }}</text>
          <view
            class="stepper-btn"
            :class="{ disabled: quantity >= maxQuantity }"
            @click="increase"
          >＋</view>
        </view>
      </view>

      <view class="section form">
        <view class="section-title">{{ $t("自提人信息") }}</view>
        <view class="form-row">
          <text class="form-label">{{ $t("姓名") }}</text>
          <input v-model="contactName" class="form-input" :placeholder="$t('请填写自提人姓名')" />
        </view>
        <view class="form-row">
          <text class="form-label">{{ $t("手机号") }}</text>
          <input
            v-model="contactPhone"
            class="form-input"
            type="number"
            :placeholder="$t('用于到店核验')"
            maxlength="20"
          />
        </view>
        <view class="form-row">
          <text class="form-label">{{ $t("备注") }}</text>
          <input v-model="pickupRemark" class="form-input" :placeholder="$t('选填，如提货时间')" maxlength="60" />
        </view>
      </view>

      <view class="section summary">
        <view class="sum-row">
          <text>{{ $t("商品金额") }}</text>
          <text>¥{{ totalAmount }}</text>
        </view>
        <view class="sum-row">
          <text>{{ $t("配送方式") }}</text>
          <text class="sum-strong">{{ $t("到店自提（免运费）") }}</text>
        </view>
        <view class="sum-row sum-total">
          <text>{{ $t("应付总额") }}</text>
          <text class="amount">¥{{ totalAmount }}</text>
        </view>
      </view>

      <view class="bottom-bar">
        <view class="bottom-total">
          {{ $t("应付：") }}<text class="amount">¥{{ totalAmount }}</text>
        </view>
        <view class="bottom-btn" :class="{ disabled: submitting }" @click="submit">
          {{ submitting ? $t('提交中…') : $t('提交自提订单') }}
        </view>
      </view>
      <view class="bottom-holder" />
    </template>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-title">{{ $t("商品不存在或未在该门店上架") }}</text>
    </view>
    <view v-else class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { formatPrice, mediaUrl, type Sku } from '@/api/product';
import { storeApi, type StoreInfo, type StoreProduct } from '@/api/store';
import { orderApi } from '@/api/order';
import { authState, requireLogin } from '@/store/auth';
import { t } from '@/i18n';

const store = ref<StoreInfo | null>(null);
const product = ref<StoreProduct | null>(null);
const selectedSkuId = ref<number | null>(null);
const quantity = ref(1);
const contactName = ref('');
const contactPhone = ref('');
const pickupRemark = ref('');
const loading = ref(true);
const submitting = ref(false);
let storeId = 0;
let productId = 0;

onLoad((options) => {
  if (!requireLogin()) return;
  storeId = Number(options?.store_id);
  productId = Number(options?.product_id);
  if (!storeId || !productId) {
    loading.value = false;
    return;
  }
  contactName.value = authState.user?.first_name || authState.user?.username || '';
  load();
});

const skuOptions = computed<Sku[]>(() =>
  (product.value?.skus || []).filter((sku) => sku.is_active),
);
const selectedSku = computed<Sku | null>(
  () => skuOptions.value.find((sku) => sku.id === selectedSkuId.value) || null,
);
const maxQuantity = computed(() => {
  const stock = selectedSku.value ? selectedSku.value.stock : product.value?.stock || 0;
  return Math.max(1, Math.min(stock || 1, 99));
});
const unitPrice = computed(() =>
  selectedSku.value ? selectedSku.value.price : product.value?.price_min || 0,
);
const totalAmount = computed(() => {
  const total = Number(unitPrice.value || 0) * quantity.value;
  return total.toFixed(2);
});

async function load() {
  loading.value = true;
  try {
    const res = await storeApi.product(storeId, productId);
    store.value = res.store;
    product.value = res.product;
    const skus = (res.product.skus || []).filter((sku) => sku.is_active);
    const available = skus.find((sku) => sku.stock > 0) || skus[0];
    selectedSkuId.value = available ? available.id : null;
    uni.setNavigationBarTitle({ title: t('门店自提') });
  } catch {
    store.value = null;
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

async function submit() {
  if (submitting.value || !product.value || !store.value) return;
  if (product.value.has_specs && !selectedSku.value) {
    uni.showToast({ title: t('请选择商品规格'), icon: 'none' });
    return;
  }
  const name = contactName.value.trim();
  const phone = contactPhone.value.trim();
  if (!name || !phone) {
    uni.showToast({ title: t('请填写自提人姓名和手机号'), icon: 'none' });
    return;
  }
  submitting.value = true;
  try {
    const order = await orderApi.create({
      order_type: 'product',
      payment_method: 'wechat',
      channel_code: 'store',
      store_id: storeId,
      contact_name: name,
      contact_phone: phone,
      pickup_remark: pickupRemark.value.trim() || undefined,
      items: [
        {
          product_id: productId,
          sku_id: selectedSku.value?.id || null,
          quantity: quantity.value,
        },
      ],
    });
    uni.showToast({ title: t('自提订单已创建'), icon: 'success' });
    setTimeout(() => {
      uni.redirectTo({ url: `/pages/order/detail?id=${order.id}` });
    }, 600);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 40rpx;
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
  margin-bottom: 14rpx;
}
.store-card {
  background: linear-gradient(135deg, #fff5ef, #fff);
}
.store-name {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: #333;
}
.store-line {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #666;
}
.goods {
  display: flex;
}
.goods-img {
  width: 160rpx;
  height: 160rpx;
  border-radius: 12rpx;
  background: #f7f7f7;
  flex-shrink: 0;
}
.goods-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 56rpx;
}
.goods-info {
  flex: 1;
  margin-left: 20rpx;
  display: flex;
  flex-direction: column;
}
.goods-name {
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}
.goods-spec {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
}
.goods-price-row {
  margin-top: auto;
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}
.goods-price {
  font-size: 34rpx;
  font-weight: 700;
  color: #ff5000;
}
.goods-stock {
  font-size: 22rpx;
  color: #999;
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
  padding: 14rpx 22rpx;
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
  margin-top: 4rpx;
  font-size: 20rpx;
  color: #999;
}
.qty-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.qty-title {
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
.form-row {
  display: flex;
  align-items: center;
  padding: 16rpx 0;
  border-bottom: 1rpx solid #f5f5f5;
}
.form-row:last-child {
  border-bottom: none;
}
.form-label {
  width: 130rpx;
  font-size: 26rpx;
  color: #333;
}
.form-input {
  flex: 1;
  font-size: 26rpx;
  height: 56rpx;
}
.summary .sum-row {
  display: flex;
  justify-content: space-between;
  font-size: 26rpx;
  color: #666;
  padding: 8rpx 0;
}
.sum-strong {
  color: #333;
}
.sum-total {
  margin-top: 8rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid #f2f2f2;
  color: #333;
  font-weight: 600;
}
.amount {
  color: #ff5000;
  font-weight: 700;
}
.bottom-bar {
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
.bottom-holder {
  height: 120rpx;
}
.bottom-total {
  flex: 1;
  font-size: 26rpx;
  color: #333;
}
.bottom-btn {
  padding: 0 48rpx;
  height: 76rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 38rpx;
  background: #ff5000;
  color: #fff;
  font-size: 28rpx;
}
.bottom-btn.disabled {
  background: #ccc;
}
.placeholder {
  padding: 120rpx 40rpx;
  text-align: center;
}
.ph-title {
  font-size: 26rpx;
  color: #999;
}
.loading-tip {
  text-align: center;
  padding: 60rpx;
  font-size: 26rpx;
  color: #999;
}
</style>
