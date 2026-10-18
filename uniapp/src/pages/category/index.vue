<template>
  <view class="page">
    <!-- 搜索入口 -->
    <view class="search-bar">
      <view class="search-input" @click="goSearch">
        <text class="search-icon">🔍</text>
        <text class="search-placeholder">{{ $t("搜索商品") }}</text>
      </view>
    </view>

    <!-- 分类 chips -->
    <scroll-view class="cat-scroll" scroll-x :show-scrollbar="false">
      <view class="cat-list">
        <view
          class="cat-chip"
          :class="{ active: activeCategoryId === null }"
          @click="selectCategory(null)"
        >
          <text>{{ $t("全部") }}</text>
        </view>
        <view
          v-for="cat in flatCategories"
          :key="cat.id"
          class="cat-chip"
          :class="{ active: activeCategoryId === cat.id }"
          @click="selectCategory(cat.id)"
        >
          <text>{{ cat.name }}</text>
        </view>
      </view>
    </scroll-view>

    <!-- 商品网格 -->
    <view v-if="loading && !products.length" class="state-tip">
      <text>{{ $t("加载中...") }}</text>
    </view>
    <view v-else-if="!products.length" class="state-tip">
      <text>{{ $t("该分类下暂无商品") }}</text>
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
import { productApi, type Category, type Product, type ProductListParams } from '@/api/product';
import { refreshCartBadge } from '@/store/cart';

const PAGE_SIZE = 20;

const flatCategories = ref<{ id: number; name: string }[]>([]);
const activeCategoryId = ref<number | null>(null);
const products = ref<Product[]>([]);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);

onLoad(() => {
  loadCategories();
  loadProducts(1);
});

onShow(() => {
  refreshCartBadge();
});

onPullDownRefresh(async () => {
  await loadProducts(1);
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) {
    loadProducts(page.value + 1);
  }
});

async function loadCategories() {
  try {
    const data = await productApi.getCategories();
    const arr = Array.isArray(data) ? data : (data as any).results || [];
    const flat: { id: number; name: string }[] = [];
    for (const cat of arr as Category[]) {
      flat.push({ id: cat.id, name: cat.name });
      for (const child of cat.children || []) {
        flat.push({ id: child.id, name: child.name });
      }
    }
    flatCategories.value = flat;
  } catch {
    // 分类加载失败时仅展示全部
  }
}

async function loadProducts(p: number) {
  loading.value = true;
  try {
    const params: ProductListParams = { page: p, page_size: PAGE_SIZE };
    if (activeCategoryId.value) params.category_id = activeCategoryId.value;
    const res = await productApi.getList(params);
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

function selectCategory(id: number | null) {
  if (activeCategoryId.value === id) return;
  activeCategoryId.value = id;
  loadProducts(1);
}

function goSearch() {
  uni.navigateTo({ url: '/pages/product/list' });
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
.cat-scroll {
  background: #fff;
  white-space: nowrap;
  width: 100%;
}
.cat-list {
  display: inline-flex;
  padding: 8rpx 24rpx 20rpx;
}
.cat-chip {
  flex-shrink: 0;
  padding: 10rpx 30rpx;
  margin-right: 16rpx;
  border-radius: 30rpx;
  background: #f5f5f5;
  font-size: 26rpx;
  color: #666;
}
.cat-chip.active {
  background: #fff2ec;
  color: #ff5000;
  font-weight: 600;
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
