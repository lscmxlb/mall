<template>
  <view class="page">
    <view v-if="items.length" class="list">
      <view v-for="item in items" :key="item.id" class="fav-card" @click="openProduct(item.product_id)">
        <view class="fav-img">
          <image v-if="item.product_image" class="fav-img-el" :src="imageUrl(item.product_image)" mode="aspectFill" />
          <text v-else class="fav-img-ph">📦</text>
        </view>
        <view class="fav-info">
          <text class="fav-name">{{ item.product_name }}</text>
          <text class="fav-price">¥{{ formatPrice(item.product_price) }}</text>
          <text class="fav-time">{{ $t("收藏于") }} {{ formatDateTime(item.created_at) }}</text>
        </view>
        <view class="fav-remove" @click.stop="remove(item)">
          <text>{{ $t("取消收藏") }}</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">💛</text>
      <text class="ph-title">{{ $t("还没有收藏的商品") }}</text>
      <view class="ph-btn" @click="goMall">{{ $t("去逛逛") }}</view>
    </view>

    <view v-if="loading" class="loading-tip">{{ $t("加载中...") }}</view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { favoriteApi, type FavoriteItem } from '@/api/favorite';
import { formatPrice, mediaUrl } from '@/api/product';
import { t } from '@/i18n';

const items = ref<FavoriteItem[]>([]);
const loading = ref(false);

onShow(() => {
  if (!requireLogin()) return;
  load();
});

onPullDownRefresh(async () => {
  await load();
  uni.stopPullDownRefresh();
});

async function load() {
  loading.value = true;
  try {
    const res = await favoriteApi.list();
    items.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function imageUrl(url: string): string {
  return mediaUrl(url);
}

function formatDateTime(value?: string | null): string {
  if (!value) return '';
  return value.replace('T', ' ').slice(0, 16);
}

function openProduct(id: number) {
  uni.navigateTo({ url: `/pages/product/detail?id=${id}` });
}

function remove(item: FavoriteItem) {
  uni.showModal({
    title: t('取消收藏'),
    content: `${t('确定要取消收藏')}「${item.product_name}」${t('吗？')}`,
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await favoriteApi.toggle(item.product_id);
        items.value = items.value.filter((row) => row.id !== item.id);
        uni.showToast({ title: t('已取消收藏'), icon: 'none' });
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      }
    },
  });
}

function goMall() {
  uni.switchTab({ url: '/pages/index/index' });
}
</script>

<style scoped>
.page {
  padding: 20rpx;
}
.list {
  display: flex;
  flex-direction: column;
}
.fav-card {
  display: flex;
  align-items: center;
  background: #fff;
  border-radius: 16rpx;
  padding: 20rpx;
  margin-bottom: 20rpx;
}
.fav-img {
  width: 168rpx;
  height: 168rpx;
  border-radius: 12rpx;
  background: #f5f5f5;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
}
.fav-img-el {
  width: 100%;
  height: 100%;
}
.fav-img-ph {
  font-size: 56rpx;
}
.fav-info {
  flex: 1;
  min-width: 0;
  margin-left: 20rpx;
  display: flex;
  flex-direction: column;
}
.fav-name {
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
  line-height: 40rpx;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.fav-price {
  margin-top: 10rpx;
  font-size: 32rpx;
  font-weight: 700;
  color: #ff5000;
}
.fav-time {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #bbb;
}
.fav-remove {
  flex-shrink: 0;
  margin-left: 16rpx;
  padding: 10rpx 20rpx;
  border-radius: 28rpx;
  border: 1rpx solid #ddd;
  font-size: 22rpx;
  color: #666;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 120rpx 40rpx;
  background: #fff;
  border-radius: 16rpx;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 20rpx;
  font-size: 28rpx;
  color: #999;
}
.ph-btn {
  margin-top: 32rpx;
  padding: 14rpx 40rpx;
  border-radius: 32rpx;
  border: 1rpx solid #ff5000;
  color: #ff5000;
  font-size: 26rpx;
}
.loading-tip {
  text-align: center;
  padding: 40rpx;
  font-size: 26rpx;
  color: #999;
}
</style>
