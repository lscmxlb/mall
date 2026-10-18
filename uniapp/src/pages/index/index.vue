<template>
  <view class="page">
    <!-- 搜索入口 -->
    <view class="search-bar">
      <view class="search-input" @click="goSearch">
        <text class="search-icon">🔍</text>
        <text class="search-placeholder">{{ $t("搜索商品") }}</text>
      </view>
    </view>

    <!-- 轮播图 -->
    <view v-if="slides.length" class="banner">
      <swiper
        class="banner-swiper"
        circular
        autoplay
        :interval="4000"
        indicator-dots
        indicator-active-color="#ff5000"
      >
        <swiper-item v-for="slide in slides" :key="slide.id" @click="goSlide(slide)">
          <image class="banner-img" :src="mediaUrl(slide.image_url)" mode="aspectFill" />
        </swiper-item>
      </swiper>
    </view>

    <!-- 快捷入口 -->
    <view class="nav-grid">
      <view
        v-for="(item, index) in navItems"
        :key="index"
        class="nav-item"
        @click="goNav(item)"
      >
        <view class="nav-icon">
          <image v-if="item.icon_url" class="nav-icon-img" :src="mediaUrl(item.icon_url)" mode="aspectFit" />
          <text v-else>{{ item.icon }}</text>
        </view>
        <text class="nav-label">{{ $t(item.title) }}</text>
      </view>
    </view>

    <!-- 推荐商品 -->
    <view class="section-header">
      <text class="section-title">{{ $t("推荐商品") }}</text>
      <text class="section-more" @click="goMore">{{ $t("查看更多 ›") }}</text>
    </view>

    <view v-if="loading && !products.length" class="state-tip">
      <text>{{ $t("加载中...") }}</text>
    </view>
    <view v-else-if="!products.length" class="state-tip">
      <text>{{ $t("暂无推荐商品") }}</text>
    </view>
    <view v-else class="product-grid">
      <view v-for="product in products" :key="product.id" class="product-grid-item">
        <ProductCard :product="product" />
      </view>
    </view>
    <view v-if="products.length && !hasMore" class="state-tip">
      <text>{{ $t("没有更多了") }}</text>
    </view>
    <view v-if="products.length && loading" class="state-tip">
      <text>{{ $t("加载中...") }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad, onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app';
import ProductCard from '@/components/ProductCard.vue';
import { mediaUrl, productApi, type Product } from '@/api/product';
import { http } from '@/api/client';
import { refreshCartBadge } from '@/store/cart';
import { t } from '@/i18n';
import { appnavApi, type AppNavItem } from '@/api/appnav';

interface Slide {
  id: number;
  title: string;
  image_url: string;
  link_url?: string;
}

interface QuickNavItem {
  id: number;
  title: string;
  icon_url?: string;
  link_url?: string;
}

interface NavEntry {
  title: string;
  icon: string;
  icon_url?: string;
  link?: string;
  target_type?: 'page' | 'url' | 'miniapp';
}

const PAGE_SIZE = 10;

const staticNavs: NavEntry[] = [
  { title: t('全部商品'), icon: '📦', link: '/pages/product/list' },
  { title: t('热门推荐'), icon: '🔥', link: '/pages/product/list' },
  { title: t('新品上架'), icon: '🆕', link: '/pages/product/list' },
  { title: t('购物车'), icon: '🛒', link: '/pages/cart/index' },
];

const slides = ref<Slide[]>([]);
const navItems = ref<NavEntry[]>([...staticNavs]);
const products = ref<Product[]>([]);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);

onLoad(() => {
  loadSlides();
  loadQuickNav();
  loadProducts(1);
});

onShow(() => {
  refreshCartBadge();
});

onPullDownRefresh(async () => {
  await Promise.all([loadSlides(), loadQuickNav(), loadProducts(1)]);
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) {
    loadProducts(page.value + 1);
  }
});

async function loadSlides() {
  try {
    const data = await http.get<Slide[] | { results: Slide[] }>('/api/display/slides/', { auth: false });
    slides.value = Array.isArray(data) ? data : data.results || [];
  } catch {
    // 轮播加载失败不阻塞首页
  }
}

function navFromConfig(item: AppNavItem): NavEntry {
  const isImage = /^https?:\/\//.test(item.icon || '');
  return {
    title: item.nav_name || item.name || '',
    icon: isImage ? '📌' : item.icon || '📌',
    icon_url: isImage ? item.icon : undefined,
    link: item.target_path,
    target_type: item.target_type,
  };
}

async function loadQuickNav() {
  try {
    const configured = await appnavApi.home();
    if (configured.length) {
      navItems.value = configured.slice(0, 8).map(navFromConfig);
      return;
    }
  } catch {
    // 配置接口不可用时回退到运营快捷入口
  }
  try {
    const data = await http.get<QuickNavItem[] | { results: QuickNavItem[] }>('/api/display/quick-nav/', {
      auth: false,
    });
    const list = Array.isArray(data) ? data : data.results || [];
    navItems.value = [
      ...staticNavs,
      ...list.slice(0, 4).map((item) => ({
        title: item.title,
        icon: '📌',
        icon_url: item.icon_url,
        link: item.link_url || '/pages/product/list',
      })),
    ];
  } catch {
    navItems.value = [...staticNavs];
  }
}

async function loadProducts(p: number) {
  loading.value = true;
  try {
    const res = await productApi.getList({ page: p, page_size: PAGE_SIZE });
    const list = res.results || [];
    products.value = p === 1 ? list : [...products.value, ...list];
    page.value = p;
    hasMore.value = list.length > 0 && p * PAGE_SIZE < res.count;
  } catch {
    if (p === 1) products.value = [];
    hasMore.value = false;
  }
  loading.value = false;
}

function goSearch() {
  uni.navigateTo({ url: '/pages/product/list' });
}

function goSlide(slide: Slide) {
  if (slide.link_url) {
    navigateToLink(slide.link_url);
  }
}

function goNav(item: NavEntry) {
  if (!item.link) return;
  if (item.target_type === 'url') {
    uni.navigateTo({ url: `/pages/webview/index?url=${encodeURIComponent(item.link)}` });
    return;
  }
  if (item.target_type === 'miniapp') {
    (uni as any).navigateToMiniProgram({
      appId: item.link,
      fail: () => uni.showToast({ title: t('无法打开目标小程序'), icon: 'none' }),
    });
    return;
  }
  navigateToLink(item.link);
}

function goMore() {
  uni.navigateTo({ url: '/pages/product/list' });
}

function navigateToLink(link: string) {
  const tabPages = ['/pages/index/index', '/pages/category/index', '/pages/cart/index', '/pages/user/index'];
  if (tabPages.includes(link.split('?')[0])) {
    uni.switchTab({ url: link.split('?')[0] });
  } else {
    uni.navigateTo({ url: link });
  }
}
</script>

<style scoped>
.page {
  padding-bottom: 24rpx;
}
.search-bar {
  padding: 16rpx 24rpx;
  background: #fff;
}
.search-input {
  display: flex;
  align-items: center;
  height: 68rpx;
  padding: 0 24rpx;
  border-radius: 34rpx;
  background: #f5f5f5;
}
.search-icon {
  font-size: 26rpx;
  margin-right: 12rpx;
}
.search-placeholder {
  font-size: 26rpx;
  color: #999;
}
.banner {
  padding: 16rpx 24rpx 0;
}
.banner-swiper {
  height: 300rpx;
  border-radius: 16rpx;
  overflow: hidden;
}
.banner-img {
  width: 100%;
  height: 100%;
}
.nav-grid {
  display: flex;
  flex-wrap: wrap;
  margin: 16rpx 16rpx 0;
  padding: 24rpx 0 8rpx;
  background: #fff;
  border-radius: 16rpx;
}
.nav-item {
  width: 25%;
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 24rpx;
}
.nav-icon {
  width: 76rpx;
  height: 76rpx;
  border-radius: 50%;
  background: #f0f5ff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 36rpx;
}
.nav-icon-img {
  width: 44rpx;
  height: 44rpx;
}
.nav-label {
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #666;
}
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 28rpx 24rpx 8rpx;
}
.section-title {
  font-size: 32rpx;
  font-weight: 600;
  color: #333;
}
.section-more {
  font-size: 24rpx;
  color: #999;
}
.product-grid {
  display: flex;
  flex-wrap: wrap;
  padding: 8rpx 16rpx 0;
}
.product-grid-item {
  width: 50%;
  box-sizing: border-box;
  padding: 8rpx;
}
.state-tip {
  padding: 40rpx 0;
  text-align: center;
  font-size: 24rpx;
  color: #999;
}
</style>
