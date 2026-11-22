<template>
  <view class="page">
    <view class="hero">
      <view class="hero-title">{{ $t("到店自提") }}</view>
      <view class="hero-desc">{{ $t("线上下单，就近门店提货，免运费") }}</view>
    </view>

    <view class="search">
      <input
        v-model="city"
        class="search-input"
        :placeholder="$t('按城市筛选门店，如：深圳')"
        confirm-type="search"
        @confirm="load"
      />
      <view class="search-btn" @click="load">{{ $t("筛选") }}</view>
    </view>

    <view v-if="stores.length" class="list">
      <view v-for="item in stores" :key="item.id" class="store-card" @click="openStore(item)">
        <view class="store-head">
          <text class="store-name">{{ item.name }}</text>
          <text class="store-tag">{{ $t("支持自提") }}</text>
        </view>
        <text class="store-line">📍 {{ item.full_address || item.address }}</text>
        <text class="store-line">🕘 {{ item.business_hours }}</text>
        <view class="store-foot">
          <text class="store-phone">{{ item.phone }}</text>
          <text class="store-link">{{ $t("进店选购") }} ›</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">🏬</text>
      <text class="ph-title">{{ $t("附近暂无营业中的门店") }}</text>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { storeApi, type StoreInfo } from '@/api/store';

const stores = ref<StoreInfo[]>([]);
const city = ref('');
const loading = ref(false);

onShow(() => {
  load();
});

onPullDownRefresh(async () => {
  await load();
  uni.stopPullDownRefresh();
});

async function load() {
  loading.value = true;
  try {
    const res = await storeApi.list({ city: city.value.trim() || undefined, pickup: true });
    stores.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function openStore(item: StoreInfo) {
  uni.navigateTo({ url: `/pages/store/detail?id=${item.id}` });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 40rpx;
}
.hero {
  padding: 32rpx 28rpx;
  border-radius: 20rpx;
  background: linear-gradient(135deg, #ff7a45, #ff5000);
  color: #fff;
}
.hero-title {
  font-size: 36rpx;
  font-weight: 700;
}
.hero-desc {
  margin-top: 10rpx;
  font-size: 24rpx;
  opacity: 0.9;
}
.search {
  display: flex;
  align-items: center;
  margin-top: 20rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 8rpx 8rpx 8rpx 24rpx;
}
.search-input {
  flex: 1;
  font-size: 26rpx;
  height: 64rpx;
}
.search-btn {
  padding: 14rpx 30rpx;
  border-radius: 12rpx;
  background: #ff5000;
  color: #fff;
  font-size: 24rpx;
}
.list {
  margin-top: 20rpx;
}
.store-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 26rpx 24rpx;
  margin-bottom: 20rpx;
}
.store-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.store-name {
  font-size: 32rpx;
  font-weight: 600;
  color: #333;
}
.store-tag {
  font-size: 20rpx;
  color: #ff5000;
  background: #fff2ec;
  padding: 4rpx 14rpx;
  border-radius: 16rpx;
}
.store-line {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #666;
  line-height: 34rpx;
}
.store-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 18rpx;
}
.store-phone {
  font-size: 24rpx;
  color: #999;
}
.store-link {
  font-size: 24rpx;
  color: #ff5000;
}
.placeholder {
  margin-top: 40rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 120rpx 40rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 20rpx;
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
