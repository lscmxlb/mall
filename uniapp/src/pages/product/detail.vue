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

      <!-- 商品视频 -->
      <video
        v-if="product.video_url"
        class="product-video"
        :src="product.video_url"
        :poster="imageUrls[0]"
        controls
      />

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

      <!-- 水业务信息 -->
      <view v-if="waterConfig && waterConfig.water_type > 0" class="card water-card">
        <text class="card-title">{{ waterTypeLabel }}</text>
        <view v-if="waterConfig.buy_count > 0 || waterConfig.give_buckets > 0" class="water-line">
          <text>买 {{ waterConfig.buy_count }} 赠 {{ waterConfig.give_buckets }} · 共 {{ waterTotalBuckets }} 桶</text>
        </view>
        <view v-if="waterConfig.expire_days > 0" class="water-line">
          <text>水票有效期 {{ waterConfig.expire_days }} 天</text>
        </view>
        <view v-if="waterConfig.is_bucket_deposit && Number(waterConfig.deposit_price) > 0" class="water-line">
          <text>循环桶押金 ¥{{ formatPrice(waterConfig.deposit_price) }}/桶，可退</text>
        </view>
        <view class="water-line water-line-muted">
          <text>{{ deliveryFeeText }}</text>
        </view>
      </view>

      <!-- 服务保障 -->
      <view v-if="serviceTags.length" class="card service-card">
        <text v-for="tag in serviceTags" :key="tag" class="service-tag">✓ {{ tag }}</text>
      </view>

      <!-- 领券入口（登录后且存在可领券时展示） -->
      <view v-if="couponCount > 0" class="card coupon-strip" @click="goCouponCenter">
        <view class="coupon-strip-left">
          <text class="coupon-strip-icon">🎫</text>
          <text class="coupon-strip-text">{{ couponCount }} {{ $t("张优惠券可领") }}</text>
        </view>
        <text class="coupon-strip-link">{{ $t("去领取") }} ›</text>
      </view>

      <!-- 评价摘要 -->
      <view class="card review-card" @click="goReviews">
        <view class="review-head">
          <text class="card-title">{{ $t("商品评价") }}（{{ reviewSummary?.total_reviews || 0 }}）</text>
          <text class="coupon-strip-link">{{ $t("查看全部") }} ›</text>
        </view>
        <template v-if="reviewSummary && reviewSummary.total_reviews > 0">
          <view class="review-score-row">
            <text class="review-score">{{ reviewSummary.avg_rating.toFixed(1) }}</text>
            <view class="review-stars">
              <text
                v-for="star in 5"
                :key="star"
                class="review-star"
                :class="{ active: star <= Math.round(reviewSummary.avg_rating) }"
              >★</text>
            </view>
            <text class="review-extra">{{ reviewSummary.with_image_count }} {{ $t("条带图") }}</text>
          </view>
          <view v-for="item in reviewSummary.recent" :key="item.id" class="review-line">
            <text class="review-line-user">{{ item.user_name }}：</text>
            <text class="review-line-text">{{ item.content || $t("用户未填写评价内容") }}</text>
          </view>
        </template>
        <text v-else class="review-empty">{{ $t("暂无评价，购买后可发表评价") }}</text>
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

      <!-- 商品参数 -->
      <view v-if="paramRows.length" class="card params-card">
        <text class="card-title">{{ $t("商品参数") }}</text>
        <view
          v-for="(row, index) in paramRows"
          :key="index"
          class="param-row"
          :class="{ 'param-row-alt': index % 2 === 1 }"
        >
          <text class="param-label">{{ row.label }}</text>
          <text class="param-value">{{ row.value }}</text>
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
      <view class="action-fav" @click="toggleFavorite">
        <text class="action-cart-icon">{{ isFavorite ? '💛' : '🤍' }}</text>
        <text class="action-cart-label">{{ isFavorite ? $t("已收藏") : $t("收藏") }}</text>
      </view>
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
import { onLoad, onShow } from '@dcloudio/uni-app';
import { formatPrice, mediaUrl, productApi, type Product, type Sku } from '@/api/product';
import { cartApi } from '@/api/cart';
import { couponApi } from '@/api/coupon';
import { favoriteApi } from '@/api/favorite';
import { reviewApi, type ProductReviewSummary } from '@/api/review';
import { authState, requireLogin } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';
import { t } from '@/i18n';

const product = ref<Product | null>(null);
const imageUrls = ref<string[]>([]);
const selectedSkuId = ref<number | null>(null);
const quantity = ref(1);
const loading = ref(true);
const adding = ref(false);
const couponCount = ref(0);
const reviewSummary = ref<ProductReviewSummary | null>(null);
const isFavorite = ref(false);
const favoriteLoading = ref(false);
let productId = 0;

onLoad((options) => {
  const id = Number(options?.id);
  if (!id) {
    loading.value = false;
    return;
  }
  productId = id;
  loadDetail(id);
  loadCoupons();
  loadReviewSummary(id);
  loadFavorite();
});

onShow(() => {
  // 从登录页返回后刷新收藏状态
  if (authState.token && productId) loadFavorite();
});

/** 收藏状态：后端仅提供收藏列表，按商品 ID 匹配 */
async function loadFavorite() {
  if (!authState.token || !productId) {
    isFavorite.value = false;
    return;
  }
  try {
    const res = await favoriteApi.list();
    isFavorite.value = (res.results || []).some((item) => item.product_id === productId);
  } catch {
    isFavorite.value = false;
  }
}

async function toggleFavorite() {
  if (!product.value || favoriteLoading.value) return;
  if (!requireLogin()) return;
  favoriteLoading.value = true;
  try {
    const res = await favoriteApi.toggle(product.value.id);
    isFavorite.value = res.action === 'added';
    uni.showToast({
      title: isFavorite.value ? t('已加入收藏') : t('已取消收藏'),
      icon: 'none',
    });
  } catch (err: any) {
    uni.showToast({ title: err?.message || t('操作失败'), icon: 'none' });
  }
  favoriteLoading.value = false;
}

/** 评价摘要：公开接口，失败静默（不影响商品浏览） */
async function loadReviewSummary(id: number) {
  try {
    reviewSummary.value = await reviewApi.productSummary(id);
  } catch {
    reviewSummary.value = null;
  }
}

function goReviews() {
  if (!productId) return;
  const title = product.value?.title ? `&title=${encodeURIComponent(product.value.title)}` : '';
  uni.navigateTo({ url: `/pages/review/product?product_id=${productId}${title}` });
}

/** 领券入口：仅登录态拉取，失败静默（不影响商品浏览） */
async function loadCoupons() {
  if (!authState.token) return;
  try {
    const res = await couponApi.available();
    couponCount.value = res.count || 0;
  } catch {
    couponCount.value = 0;
  }
}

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

const serviceTags = computed(() =>
  (product.value?.service_tags || []).filter((tag) => !!tag && !!tag.trim()),
);

const waterConfig = computed(() =>
  product.value?.water_config?.status ? product.value.water_config : null,
);
const waterTotalBuckets = computed(() => {
  const cfg = waterConfig.value;
  if (!cfg) return 0;
  return cfg.total_buckets || cfg.buy_count + cfg.give_buckets;
});
const waterTypeLabel = computed(() => {
  const type = waterConfig.value?.water_type;
  if (type === 1) return t('水票套餐');
  if (type === 2) return t('促销套餐');
  return t('配送费商品');
});
const deliveryFeeText = computed(() => {
  const cfg = waterConfig.value;
  if (!cfg) return '';
  const fee = Number(cfg.delivery_fee) > 0
    ? `${t('配送费')} ¥${formatPrice(cfg.delivery_fee)}/${t('单')}`
    : t('免配送费');
  const min = cfg.min_delivery_buckets > 0 ? ` · ${cfg.min_delivery_buckets} ${t('桶起送')}` : '';
  const pickup = cfg.allow_pickup ? ` · ${t('支持网点自提')}` : '';
  return `${fee}${min}${pickup}`;
});

// 与 H5 同顺序合并系统字段与自定义参数，空值跳过
const paramRows = computed<{ label: string; value: string }[]>(() => {
  const rows: { label: string; value: string }[] = [];
  const p = product.value;
  if (!p) return rows;
  const push = (label: string, value?: string | number | null) => {
    const text = value === undefined || value === null ? '' : String(value).trim();
    if (text) rows.push({ label, value: text });
  };
  push(t('产地'), p.origin);
  push(t('生产厂家'), p.manufacturer);
  push(t('批准文号'), p.approval_number);
  push(t('批号'), p.batch_number);
  push(t('重量'), p.weight ? `${p.weight} kg` : '');
  push(t('尺寸'), p.dimensions);
  push(t('计量单位'), p.uom_name);
  if (Number(p.min_order_quantity) > 1) push(t('起购数量'), p.min_order_quantity);
  (p.params || []).forEach((item) => push(item.name, item.value));
  return rows;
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

function goCouponCenter() {
  uni.navigateTo({ url: '/pages/coupon/center' });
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
.product-video {
  width: 100%;
  height: 420rpx;
  background: #000;
}
.water-line {
  font-size: 26rpx;
  color: #333;
  line-height: 40rpx;
  margin-top: 8rpx;
}
.water-line-muted {
  color: #999;
  font-size: 24rpx;
}
.service-card {
  display: flex;
  flex-wrap: wrap;
}
.service-tag {
  font-size: 22rpx;
  color: #d4380d;
  background: #fff7f3;
  border: 1rpx solid #ffd3bd;
  border-radius: 20rpx;
  padding: 4rpx 16rpx;
  margin: 0 12rpx 8rpx 0;
}
.param-row {
  display: flex;
  font-size: 24rpx;
  line-height: 36rpx;
  padding: 8rpx 0;
}
.param-row-alt {
  background: #fafafa;
}
.param-label {
  width: 150rpx;
  flex-shrink: 0;
  color: #999;
}
.param-value {
  flex: 1;
  color: #333;
  word-break: break-all;
}
.card {
  margin: 16rpx 16rpx 0;
  padding: 24rpx;
  background: #fff;
  border-radius: 16rpx;
}
.coupon-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.coupon-strip-left {
  display: flex;
  align-items: center;
}
.coupon-strip-icon {
  font-size: 32rpx;
  margin-right: 12rpx;
}
.coupon-strip-text {
  font-size: 26rpx;
  color: #333;
}
.coupon-strip-link {
  font-size: 24rpx;
  color: #ff5000;
}
.review-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.review-head .card-title {
  margin-bottom: 0;
}
.review-score-row {
  display: flex;
  align-items: center;
  margin-top: 16rpx;
}
.review-score {
  font-size: 40rpx;
  font-weight: 700;
  color: #ff5000;
  line-height: 1;
}
.review-stars {
  display: flex;
  margin-left: 14rpx;
}
.review-star {
  font-size: 26rpx;
  color: #ddd;
  margin-right: 4rpx;
}
.review-star.active {
  color: #ffb400;
}
.review-extra {
  margin-left: auto;
  font-size: 22rpx;
  color: #999;
}
.review-line {
  margin-top: 14rpx;
  font-size: 24rpx;
  line-height: 36rpx;
  color: #666;
}
.review-line-user {
  color: #999;
}
.review-line-text {
  color: #666;
}
.review-empty {
  display: block;
  margin-top: 16rpx;
  font-size: 24rpx;
  color: #bbb;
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
.action-fav {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-right: 32rpx;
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
