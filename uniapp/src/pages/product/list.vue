<template>
  <view class="page">
    <!-- 搜索栏 -->
    <view class="search-bar">
      <view class="search-input">
        <text class="search-icon">🔍</text>
        <input
          v-model="keyword"
          class="search-field"
          type="text"
          :placeholder="$t('搜索商品')"
          placeholder-class="search-placeholder"
          confirm-type="search"
          @confirm="handleSearch"
        />
        <text v-if="keyword" class="search-clear" @click="clearKeyword">✕</text>
      </view>
      <text class="search-action" @click="handleSearch">{{ $t("搜索") }}</text>
    </view>

    <!-- 排序 -->
    <view class="order-tabs">
      <view
        v-for="tab in orderingTabs"
        :key="tab.key"
        class="order-tab"
        :class="{ active: ordering === tab.key }"
        @click="changeOrdering(tab.key)"
      >
        <text>{{ $t(tab.title) }}</text>
      </view>
    </view>

    <!-- 结果 -->
    <view v-if="loading && !products.length" class="state-tip">
      <text>{{ $t("加载中...") }}</text>
    </view>
    <view v-else-if="!products.length" class="state-tip">
      <text>{{ $t("没有找到相关商品") }}</text>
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
import { onLoad, onPullDownRefresh, onReachBottom } from '@dcloudio/uni-app';
import ProductCard from '@/components/ProductCard.vue';
import { productApi, type Product, type ProductListParams } from '@/api/product';
import { t } from '@/i18n';

const PAGE_SIZE = 20;

const orderingTabs = [
  { key: '-created_at', title: '综合' },
  { key: 'price', title: '价格' },
  { key: '-sales', title: '销量' },
  { key: '-id', title: '新品' },
];

const keyword = ref('');
const categoryId = ref<number | null>(null);
const ordering = ref('-created_at');
const products = ref<Product[]>([]);
const page = ref(1);
const hasMore = ref(true);
const loading = ref(false);

onLoad((options) => {
  if (options?.q) keyword.value = safeDecode(options.q);
  if (options?.category_id) categoryId.value = Number(options.category_id);
  if (options?.ordering) ordering.value = safeDecode(options.ordering);
  updateTitle();
  loadProducts(1);
});

/** H5 端 query 已自动解码，小程序端为原始串；兼容两种情况 */
function safeDecode(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

onPullDownRefresh(async () => {
  await loadProducts(1);
  uni.stopPullDownRefresh();
});

onReachBottom(() => {
  if (hasMore.value && !loading.value) {
    loadProducts(page.value + 1);
  }
});

function updateTitle() {
  let title = t('商品列表');
  if (keyword.value) title = `${t('搜索')}：${keyword.value}`;
  else if (categoryId.value) title = t('分类商品');
  uni.setNavigationBarTitle({ title });
}

async function loadProducts(p: number) {
  loading.value = true;
  try {
    const params: ProductListParams = { page: p, page_size: PAGE_SIZE, ordering: ordering.value };
    if (keyword.value) params.q = keyword.value;
    if (categoryId.value) params.category_id = categoryId.value;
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

function handleSearch() {
  updateTitle();
  loadProducts(1);
}

function clearKeyword() {
  keyword.value = '';
  handleSearch();
}

function changeOrdering(key: string) {
  if (ordering.value === key) return;
  ordering.value = key;
  loadProducts(1);
}
</script>

<style scoped>
.page {
  padding-bottom: 24rpx;
}
.search-bar {
  display: flex;
  align-items: center;
  padding: 16rpx 24rpx;
  background: #fff;
}
.search-input {
  flex: 1;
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
.search-field {
  flex: 1;
  font-size: 26rpx;
  color: #333;
}
.search-placeholder {
  color: #999;
}
.search-clear {
  padding: 0 8rpx;
  font-size: 24rpx;
  color: #999;
}
.search-action {
  margin-left: 20rpx;
  font-size: 28rpx;
  color: #ff5000;
}
.order-tabs {
  display: flex;
  align-items: center;
  padding: 16rpx 24rpx;
  background: #fff;
  margin-top: 2rpx;
}
.order-tab {
  margin-right: 48rpx;
  font-size: 28rpx;
  color: #666;
}
.order-tab.active {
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
