<template>
  <view class="diy-page">
    <template v-if="page">
      <view v-for="component in page.components" :key="component.id" class="diy-block-wrap">
        <!-- 轮播图 -->
        <view
          v-if="component.type === 'banner' && bannerItems(component).length"
          class="diy-banner"
          :style="{ height: px(component.props.height, 160), borderRadius: px(component.props.radius, 0) }"
        >
          <swiper
            class="diy-swiper"
            circular
            autoplay
            :indicator-dots="bannerItems(component).length > 1"
            indicator-active-color="#ff5000"
            :style="{ height: px(component.props.height, 160) }"
          >
            <swiper-item v-for="(item, index) in bannerItems(component)" :key="index">
              <image
                class="diy-banner-img"
                :src="mediaUrl(item.image)"
                mode="aspectFill"
                :style="{ height: px(component.props.height, 160) }"
                @click="openSiteLink(item.link)"
              />
            </swiper-item>
          </swiper>
        </view>

        <!-- 单图 -->
        <view
          v-else-if="component.type === 'image' && component.props.image"
          class="diy-image"
          :style="{ background: component.props.bg_color || undefined }"
        >
          <image
            class="diy-image-el"
            :src="mediaUrl(component.props.image)"
            mode="widthFix"
            @click="openSiteLink(component.props.link)"
          />
        </view>

        <!-- 文本 -->
        <view
          v-else-if="component.type === 'text'"
          class="diy-text"
          :style="{
            padding: px(component.props.padding, 12),
            background: component.props.bg_color || undefined,
            color: component.props.color || '#333',
            fontSize: px(component.props.font_size, 16),
            textAlign: component.props.align || 'left',
          }"
        >
          <text>{{ component.props.content }}</text>
        </view>

        <!-- 图标导航 -->
        <view
          v-else-if="component.type === 'nav' && (component.props.items || []).length"
          class="diy-nav"
          :style="{ background: component.props.bg_color || '#fff' }"
        >
          <view
            v-for="(item, index) in component.props.items"
            :key="index"
            class="diy-nav-item"
            :style="{ width: navItemWidth(component.props.columns) }"
            @click="openSiteLink(item.link)"
          >
            <view class="diy-nav-icon">
              <image
                v-if="isImageIcon(item.icon)"
                class="diy-nav-img"
                :src="mediaUrl(item.icon)"
                mode="aspectFit"
              />
              <text v-else class="diy-nav-emoji">{{ item.icon || '📌' }}</text>
            </view>
            <text class="diy-nav-title">{{ item.title }}</text>
          </view>
        </view>

        <!-- 商品橱窗 -->
        <view v-else-if="component.type === 'product_grid'" class="diy-section">
          <view v-if="component.props.title" class="diy-section-title">{{ component.props.title }}</view>
          <view
            v-if="(component.props.products || []).length"
            class="diy-product-grid"
          >
            <view
              v-for="product in component.props.products"
              :key="product.id"
              class="diy-product-card"
              :style="{ width: gridItemWidth(component.props.columns) }"
              @click="openProduct(product.id)"
            >
              <view class="diy-product-img">
                <image
                  v-if="product.featured_image?.url"
                  class="diy-product-img-el"
                  :src="mediaUrl(product.featured_image.url)"
                  mode="aspectFill"
                />
                <text v-else class="diy-product-img-ph">📦</text>
              </view>
              <text class="diy-product-title">{{ product.title }}</text>
              <view v-if="component.props.show_price !== false" class="diy-product-price-row">
                <text class="diy-product-price">¥{{ formatPrice(product.price_min) }}</text>
                <text v-if="Number(product.price_max) > Number(product.price_min)" class="diy-product-suffix">
                  {{ $t("起") }}
                </text>
              </view>
            </view>
          </view>
          <text v-else class="diy-empty">{{ $t("暂无商品") }}</text>
        </view>

        <!-- 分类导航 -->
        <view
          v-else-if="component.type === 'category_nav' && (component.props.categories || []).length"
          class="diy-section"
        >
          <view v-if="component.props.title" class="diy-section-title">{{ component.props.title }}</view>
          <view class="diy-categories">
            <view
              v-for="category in component.props.categories"
              :key="category.id"
              class="diy-category-item"
              :style="{ width: gridItemWidth(component.props.columns) }"
              @click="openCategory(category.id)"
            >
              <view class="diy-category-avatar">{{ (category.name || '?').slice(0, 1) }}</view>
              <text class="diy-category-name">{{ category.name }}</text>
            </view>
          </view>
        </view>

        <!-- 分类点单（左分类 + 右商品） -->
        <view
          v-else-if="component.type === 'menu_products' && visibleMenuGroups(component).length"
          class="diy-menu"
          :style="{
            height: px(component.props.height, 520),
            background: component.props.bg_color || '#f5f6f7',
          }"
        >
          <scroll-view class="diy-menu-rail" scroll-y>
            <view
              v-for="(group, index) in visibleMenuGroups(component)"
              :key="index"
              class="diy-menu-rail-item"
              :class="{ active: activeMenuGroup(component) === index }"
              @click="setActiveMenuGroup(component, index)"
            >
              <image
                v-if="isImageIcon(group.icon)"
                class="diy-menu-rail-img"
                :src="mediaUrl(group.icon)"
                mode="aspectFit"
              />
              <text v-else-if="group.icon" class="diy-menu-rail-emoji">{{ group.icon }}</text>
              <text class="diy-menu-rail-text">{{ group.title }}</text>
              <text v-if="group.badge" class="diy-menu-rail-badge">{{ group.badge }}</text>
            </view>
          </scroll-view>
          <scroll-view class="diy-menu-main" scroll-y>
            <template v-if="currentMenuGroup(component)">
              <view class="diy-menu-head">
                <text class="diy-menu-title">{{ currentMenuTitle(component) }}</text>
                <text v-if="currentMenuSubtitle(component)" class="diy-menu-subtitle">
                  {{ currentMenuSubtitle(component) }}
                </text>
              </view>
              <view
                v-for="product in currentMenuProducts(component)"
                :key="product.id"
                class="diy-menu-card"
                @click="openProduct(product.id)"
              >
                <view class="diy-menu-card-img">
                  <image
                    v-if="product.featured_image?.url"
                    class="diy-menu-card-img-el"
                    :src="mediaUrl(product.featured_image.url)"
                    mode="aspectFill"
                  />
                  <text v-else class="diy-menu-card-img-ph">📦</text>
                </view>
                <view class="diy-menu-card-info">
                  <text class="diy-menu-card-title">{{ product.title }}</text>
                  <view
                    v-if="component.props.show_tags !== false && (product.tags || []).length"
                    class="diy-menu-chips"
                  >
                    <text
                      v-for="(tag, tagIndex) in (product.tags || []).slice(0, 4)"
                      :key="tagIndex"
                      class="diy-menu-chip"
                    >{{ tag }}</text>
                  </view>
                  <text
                    v-if="component.props.show_description !== false && product.summary"
                    class="diy-menu-desc"
                  >{{ product.summary }}</text>
                  <text class="diy-menu-spec">{{ $t("规格") }}：{{ product.spec_display || $t("默认规格") }}</text>
                  <view class="diy-menu-card-bottom">
                    <text class="diy-menu-price">¥{{ formatPrice(product.price_min) }}</text>
                    <text
                      v-if="component.props.show_original_price !== false
                        && Number(product.original_price) > Number(product.price_min)"
                      class="diy-menu-original"
                    >¥{{ formatPrice(product.original_price) }}</text>
                  </view>
                </view>
              </view>
            </template>
          </scroll-view>
        </view>

        <!-- 辅助空白 -->
        <view
          v-else-if="component.type === 'spacer'"
          :style="{ height: px(component.props.height, 20), background: component.props.bg_color || 'transparent' }"
        />

        <!-- 公告条 -->
        <view
          v-else-if="component.type === 'notice'"
          class="diy-notice"
          :style="{
            background: component.props.bg_color || '#fff7e6',
            color: component.props.color || '#fa8c16',
          }"
          @click="openSiteLink(component.props.link)"
        >
          <text class="diy-notice-icon">{{ component.props.icon || '📢' }}</text>
          <text class="diy-notice-text">{{ component.props.text }}</text>
          <text v-if="component.props.link" class="diy-notice-arrow">›</text>
        </view>

        <!-- 倒计时 -->
        <view
          v-else-if="component.type === 'countdown'"
          class="diy-countdown"
          :style="{
            background: component.props.bg_color || '#ff4d4f',
            color: component.props.text_color || '#fff',
          }"
        >
          <text v-if="component.props.title" class="diy-countdown-title">{{ component.props.title }}</text>
          <text class="diy-countdown-clock">{{ countdownText(component) }}</text>
        </view>

        <!-- 视频 -->
        <view v-else-if="component.type === 'video' && component.props.url" class="diy-video">
          <video
            class="diy-video-el"
            :src="mediaUrl(component.props.url)"
            :poster="component.props.poster ? mediaUrl(component.props.poster) : undefined"
            controls
            object-fit="cover"
          />
          <text v-if="component.props.title" class="diy-video-title">{{ component.props.title }}</text>
        </view>

        <!-- 优惠券 -->
        <view v-else-if="component.type === 'coupon' && (component.props.coupons || []).length" class="diy-section">
          <view v-if="component.props.title" class="diy-section-title">{{ component.props.title }}</view>
          <view class="diy-coupons">
            <view
              v-for="coupon in component.props.coupons"
              :key="coupon.id"
              class="diy-coupon"
              :style="{ width: couponItemWidth(component.props.columns) }"
            >
              <view class="diy-coupon-left">
                <text class="diy-coupon-value">{{ couponValueText(coupon.type, coupon.value) }}</text>
                <text class="diy-coupon-threshold">
                  {{ Number(coupon.min_order_amount) > 0
                    ? $t("满") + formatPrice(coupon.min_order_amount) + $t("可用")
                    : $t("无门槛") }}
                </text>
              </view>
              <view class="diy-coupon-right">
                <text class="diy-coupon-name">{{ coupon.name }}</text>
                <text v-if="coupon.description" class="diy-coupon-desc">{{ coupon.description }}</text>
                <text class="diy-coupon-expire">{{ $t("有效期至") }} {{ formatDate(coupon.end_at) }}</text>
              </view>
              <view
                class="diy-coupon-claim"
                :class="{ claimed: claimedCoupons.has(coupon.id) || claimingId === coupon.id }"
                @click.stop="handleClaim(coupon.id)"
              >
                <text>{{ claimedCoupons.has(coupon.id) ? $t('已领取') : claimingId === coupon.id ? $t('领取中') : $t('领取') }}</text>
              </view>
            </view>
          </view>
        </view>

        <!-- 富文本 -->
        <view v-else-if="component.type === 'rich_text' && component.props.html" class="diy-rich-text">
          <rich-text :nodes="component.props.html" />
        </view>
      </view>
    </template>

    <view v-else-if="loading" class="diy-state">
      <text>{{ $t("加载中...") }}</text>
    </view>
    <view v-else class="diy-state">
      <text class="diy-state-icon">🏚️</text>
      <text class="diy-state-text">{{ $t("页面不存在或尚未发布") }}</text>
      <view class="diy-state-btn" @click="goHome">{{ $t("返回首页") }}</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { onUnmounted, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { formatPrice, mediaUrl } from '@/api/product';
import { couponApi, couponValueText, formatDate } from '@/api/coupon';
import { diyApi, type DiyComponent, type DiyPageDetail } from '@/api/diy';
import { authState, requireLogin } from '@/store/auth';
import { openSiteLink } from '@/utils/siteLink';
import { t } from '@/i18n';

const page = ref<DiyPageDetail | null>(null);
const loading = ref(true);
const activeGroups = ref<Record<string, number>>({});
const claimedCoupons = ref<Set<number>>(new Set());
const claimingId = ref<number | null>(null);
const serverOffset = ref(0);
const now = ref(Date.now());
let clock: ReturnType<typeof setInterval> | null = null;

onLoad((options) => {
  const pageCode = options?.pageCode || options?.page_code;
  if (!pageCode) {
    loading.value = false;
    return;
  }
  loadPage(pageCode);
});

onUnmounted(() => {
  if (clock) clearInterval(clock);
});

async function loadPage(pageCode: string) {
  loading.value = true;
  try {
    const data = await diyApi.detail(pageCode);
    page.value = data;
    uni.setNavigationBarTitle({ title: data.name || t('页面') });
    const countdown = (data.components || []).find((item) => item.type === 'countdown');
    if (countdown?.props?.server_time) {
      serverOffset.value = new Date(countdown.props.server_time).getTime() - Date.now();
    }
    clock = setInterval(() => {
      now.value = Date.now();
    }, 1000);
    await loadClaimed();
  } catch {
    page.value = null;
  } finally {
    loading.value = false;
  }
}

async function loadClaimed() {
  if (!authState.token) {
    claimedCoupons.value = new Set();
    return;
  }
  try {
    const res = await couponApi.my('unused');
    const ids = (res.results || []).map((item) => Number(item.coupon)).filter((id) => Number.isFinite(id));
    claimedCoupons.value = new Set(ids);
  } catch {
    claimedCoupons.value = new Set();
  }
}

async function handleClaim(couponId: number) {
  if (!requireLogin()) return;
  if (claimedCoupons.value.has(couponId) || claimingId.value) return;
  claimingId.value = couponId;
  try {
    await couponApi.claim(couponId);
    const next = new Set(claimedCoupons.value);
    next.add(couponId);
    claimedCoupons.value = next;
    uni.showToast({ title: t('领取成功'), icon: 'success' });
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    claimingId.value = null;
  }
}

function bannerItems(component: DiyComponent): any[] {
  return (component.props.items || []).filter((item: any) => item && item.image);
}

function visibleMenuGroups(component: DiyComponent): any[] {
  return (component.props.groups || []).filter((group: any) => (group.products || []).length > 0);
}

function activeMenuGroup(component: DiyComponent): number {
  const groups = visibleMenuGroups(component);
  const index = activeGroups.value[component.id] || 0;
  return Math.min(index, Math.max(0, groups.length - 1));
}

function setActiveMenuGroup(component: DiyComponent, index: number) {
  activeGroups.value = { ...activeGroups.value, [component.id]: index };
}

function currentMenuGroup(component: DiyComponent): any | null {
  const groups = visibleMenuGroups(component);
  if (!groups.length) return null;
  return groups[activeMenuGroup(component)];
}

function currentMenuTitle(component: DiyComponent): string {
  return currentMenuGroup(component)?.title || '';
}

function currentMenuSubtitle(component: DiyComponent): string {
  return currentMenuGroup(component)?.subtitle || '';
}

function currentMenuProducts(component: DiyComponent): any[] {
  return currentMenuGroup(component)?.products || [];
}

function navItemWidth(columns?: number): string {
  const count = Math.max(1, Number(columns) || 4);
  return `${100 / count}%`;
}

function gridItemWidth(columns?: number): string {
  const count = Math.max(1, Number(columns) || 2);
  return `${100 / count}%`;
}

function couponItemWidth(columns?: number): string {
  const count = Math.max(1, Number(columns) || 1);
  return `${100 / count - (count > 1 ? 2 : 0)}%`;
}

function px(value: any, fallback: number): string {
  const num = Number(value);
  return `${Number.isFinite(num) && num > 0 ? num : fallback}px`;
}

function isImageIcon(icon?: string): boolean {
  return !!icon && (icon.startsWith('http') || icon.startsWith('/'));
}

function formatCountdown(ms: number): string {
  if (ms <= 0) return '00:00:00';
  const total = Math.floor(ms / 1000);
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  const clockText = `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  return days > 0 ? `${days}${t('天')} ${clockText}` : clockText;
}

function countdownText(component: DiyComponent): string {
  const end = new Date(component.props.end_time).getTime();
  if (!Number.isFinite(end)) return '00:00:00';
  return formatCountdown(end - (now.value + serverOffset.value));
}

function openProduct(id: number) {
  uni.navigateTo({ url: `/pages/product/detail?id=${id}` });
}

function openCategory(id: number) {
  uni.navigateTo({ url: `/pages/product/list?category_id=${id}` });
}

function goHome() {
  uni.switchTab({ url: '/pages/index/index' });
}
</script>

<style scoped>
.diy-page {
  padding-bottom: 24rpx;
}
.diy-block-wrap {
  margin-bottom: 16rpx;
}
.diy-banner {
  overflow: hidden;
  background: #f7f7f7;
}
.diy-swiper,
.diy-banner-img {
  width: 100%;
}
.diy-banner-img {
  display: block;
}
.diy-image {
  overflow: hidden;
}
.diy-image-el {
  display: block;
  width: 100%;
}
.diy-text {
  line-height: 1.6;
  word-break: break-all;
}
.diy-nav {
  display: flex;
  flex-wrap: wrap;
  padding: 16rpx 0;
}
.diy-nav-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12rpx 0;
  box-sizing: border-box;
}
.diy-nav-icon {
  width: 80rpx;
  height: 80rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.diy-nav-img {
  width: 72rpx;
  height: 72rpx;
  border-radius: 16rpx;
}
.diy-nav-emoji {
  font-size: 48rpx;
}
.diy-nav-title {
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #333;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.diy-section {
  padding: 24rpx;
  background: #fff;
}
.diy-section-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #333;
  margin-bottom: 20rpx;
}
.diy-product-grid {
  display: flex;
  flex-wrap: wrap;
}
.diy-product-card {
  box-sizing: border-box;
  padding: 0 8rpx 24rpx;
}
.diy-product-img {
  width: 100%;
  height: 300rpx;
  border-radius: 12rpx;
  background: #f5f5f5;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.diy-product-img-el {
  width: 100%;
  height: 100%;
}
.diy-product-img-ph {
  font-size: 64rpx;
}
.diy-product-title {
  display: block;
  margin-top: 12rpx;
  font-size: 26rpx;
  color: #333;
  line-height: 36rpx;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.diy-product-price-row {
  display: flex;
  align-items: baseline;
  margin-top: 8rpx;
}
.diy-product-price {
  font-size: 30rpx;
  font-weight: 700;
  color: #ff5000;
}
.diy-product-suffix {
  margin-left: 4rpx;
  font-size: 22rpx;
  color: #ff5000;
}
.diy-empty {
  display: block;
  padding: 20rpx 0;
  font-size: 24rpx;
  color: #bbb;
}
.diy-categories {
  display: flex;
  flex-wrap: wrap;
}
.diy-category-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12rpx 0;
  box-sizing: border-box;
}
.diy-category-avatar {
  width: 84rpx;
  height: 84rpx;
  border-radius: 50%;
  background: #fff2ec;
  color: #ff5000;
  font-size: 34rpx;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}
.diy-category-name {
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #333;
}
.diy-menu {
  display: flex;
  overflow: hidden;
}
.diy-menu-rail {
  width: 180rpx;
  flex-shrink: 0;
  height: 100%;
  background: #f0f0f0;
}
.diy-menu-rail-item {
  position: relative;
  display: flex;
  align-items: center;
  padding: 24rpx 12rpx;
  font-size: 24rpx;
  color: #666;
}
.diy-menu-rail-item.active {
  background: #fff;
  color: #ff5000;
  font-weight: 600;
}
.diy-menu-rail-img {
  width: 32rpx;
  height: 32rpx;
  margin-right: 8rpx;
}
.diy-menu-rail-emoji {
  margin-right: 8rpx;
  font-size: 26rpx;
}
.diy-menu-rail-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.diy-menu-rail-badge {
  margin-left: 6rpx;
  padding: 0 6rpx;
  border-radius: 8rpx;
  background: #ff5000;
  color: #fff;
  font-size: 18rpx;
}
.diy-menu-main {
  flex: 1;
  height: 100%;
  padding: 16rpx 16rpx 0;
  box-sizing: border-box;
}
.diy-menu-head {
  margin-bottom: 12rpx;
}
.diy-menu-title {
  display: block;
  font-size: 28rpx;
  font-weight: 700;
  color: #333;
}
.diy-menu-subtitle {
  display: block;
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
}
.diy-menu-card {
  display: flex;
  padding: 16rpx;
  margin-bottom: 16rpx;
  background: #fff;
  border-radius: 12rpx;
}
.diy-menu-card-img {
  width: 140rpx;
  height: 140rpx;
  flex-shrink: 0;
  border-radius: 10rpx;
  background: #f5f5f5;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.diy-menu-card-img-el {
  width: 100%;
  height: 100%;
}
.diy-menu-card-img-ph {
  font-size: 44rpx;
}
.diy-menu-card-info {
  flex: 1;
  min-width: 0;
  margin-left: 16rpx;
  display: flex;
  flex-direction: column;
}
.diy-menu-card-title {
  font-size: 26rpx;
  font-weight: 600;
  color: #333;
  line-height: 36rpx;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.diy-menu-chips {
  display: flex;
  flex-wrap: wrap;
  margin-top: 6rpx;
}
.diy-menu-chip {
  padding: 2rpx 10rpx;
  margin-right: 8rpx;
  margin-bottom: 4rpx;
  border-radius: 6rpx;
  background: #f5f6f7;
  color: #888;
  font-size: 18rpx;
}
.diy-menu-desc {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.diy-menu-spec {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #bbb;
}
.diy-menu-card-bottom {
  display: flex;
  align-items: baseline;
  margin-top: 8rpx;
}
.diy-menu-price {
  font-size: 28rpx;
  font-weight: 700;
  color: #ff5000;
}
.diy-menu-original {
  margin-left: 10rpx;
  font-size: 22rpx;
  color: #bbb;
  text-decoration: line-through;
}
.diy-notice {
  display: flex;
  align-items: center;
  padding: 18rpx 24rpx;
  font-size: 24rpx;
}
.diy-notice-icon {
  margin-right: 12rpx;
  font-size: 30rpx;
}
.diy-notice-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.diy-notice-arrow {
  margin-left: 12rpx;
  font-size: 30rpx;
}
.diy-countdown {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 28rpx 24rpx;
}
.diy-countdown-title {
  font-size: 26rpx;
  margin-bottom: 12rpx;
}
.diy-countdown-clock {
  font-size: 40rpx;
  font-weight: 700;
  letter-spacing: 4rpx;
}
.diy-video {
  background: #fff;
}
.diy-video-el {
  width: 100%;
  height: 400rpx;
}
.diy-video-title {
  display: block;
  padding: 16rpx 24rpx;
  font-size: 26rpx;
  color: #333;
}
.diy-coupons {
  display: flex;
  flex-wrap: wrap;
}
.diy-coupon {
  display: flex;
  align-items: center;
  box-sizing: border-box;
  margin-bottom: 16rpx;
  padding: 20rpx;
  background: #fff8f4;
  border: 1rpx dashed #ffd2bd;
  border-radius: 12rpx;
}
.diy-coupon-left {
  width: 150rpx;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  border-right: 1rpx dashed #ffd2bd;
}
.diy-coupon-value {
  font-size: 36rpx;
  font-weight: 700;
  color: #ff5000;
}
.diy-coupon-threshold {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #999;
}
.diy-coupon-right {
  flex: 1;
  min-width: 0;
  padding: 0 16rpx;
  display: flex;
  flex-direction: column;
}
.diy-coupon-name {
  font-size: 26rpx;
  font-weight: 600;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.diy-coupon-desc {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #999;
}
.diy-coupon-expire {
  margin-top: 6rpx;
  font-size: 20rpx;
  color: #bbb;
}
.diy-coupon-claim {
  flex-shrink: 0;
  padding: 10rpx 24rpx;
  border-radius: 28rpx;
  background: #ff5000;
  color: #fff;
  font-size: 22rpx;
}
.diy-coupon-claim.claimed {
  background: #f0f0f0;
  color: #999;
}
.diy-rich-text {
  padding: 0 24rpx;
  background: #fff;
  font-size: 26rpx;
  color: #333;
  line-height: 1.7;
}
.diy-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 160rpx 40rpx;
}
.diy-state-icon {
  font-size: 96rpx;
}
.diy-state-text {
  margin-top: 20rpx;
  font-size: 28rpx;
  color: #999;
}
.diy-state-btn {
  margin-top: 32rpx;
  padding: 14rpx 40rpx;
  border-radius: 32rpx;
  border: 1rpx solid #ff5000;
  color: #ff5000;
  font-size: 26rpx;
}
</style>
