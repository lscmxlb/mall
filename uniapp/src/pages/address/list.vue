<template>
  <view class="page">
    <view v-if="items.length > 0" class="list">
      <view v-for="addr in items" :key="addr.id" class="addr-card" @click="onPick(addr)">
        <view class="row1">
          <text class="name">{{ addr.name }}</text>
          <text class="phone">{{ addr.phone }}</text>
          <text v-if="addr.is_default" class="tag">{{ $t("默认") }}</text>
        </view>
        <view class="detail">{{ fullAddress(addr) }}</view>
        <view v-if="!isSelect" class="actions">
          <text class="action" @click.stop="edit(addr)">{{ $t("编辑") }}</text>
          <text class="action danger" @click.stop="remove(addr)">{{ $t("删除") }}</text>
        </view>
      </view>
    </view>

    <view v-else-if="!loading" class="placeholder">
      <text class="ph-icon">📍</text>
      <text class="ph-title">{{ $t("暂无收货地址") }}</text>
    </view>

    <view class="bottom-bar">
      <view class="bottom-btn" @click="add">{{ $t("+ 新增收货地址") }}</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { pickedAddress } from '@/store/address';
import { addressApi, fullAddress, type UserAddress } from '@/api/address';
import { t } from '@/i18n';

const items = ref<UserAddress[]>([]);
const loading = ref(false);
const isSelect = ref(false);

onLoad((options?: Record<string, string>) => {
  isSelect.value = options?.select === '1';
});

onShow(() => {
  if (!requireLogin()) return;
  load();
});

async function load() {
  loading.value = true;
  try {
    const res = await addressApi.getList();
    items.value = res.results || [];
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function onPick(addr: UserAddress) {
  if (isSelect.value) {
    pickedAddress.value = addr;
    uni.navigateBack();
    return;
  }
  edit(addr);
}

function add() {
  uni.navigateTo({ url: '/pages/address/edit' });
}

function edit(addr: UserAddress) {
  uni.navigateTo({ url: `/pages/address/edit?id=${addr.id}` });
}

function remove(addr: UserAddress) {
  uni.showModal({
    title: t('删除地址'),
    content: `${t('确定删除')}「${addr.name}」${t('的收货地址吗？')}`,
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await addressApi.remove(addr.id);
        uni.showToast({ title: t('已删除'), icon: 'success' });
        load();
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      }
    },
  });
}
</script>

<style scoped>
.page {
  padding: 20rpx 20rpx 200rpx;
}
.addr-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx;
  margin-bottom: 20rpx;
}
.row1 {
  display: flex;
  align-items: center;
}
.name {
  font-size: 32rpx;
  font-weight: 600;
  color: #333;
}
.phone {
  margin-left: 20rpx;
  font-size: 26rpx;
  color: #666;
}
.tag {
  margin-left: 16rpx;
  font-size: 20rpx;
  color: #ff5000;
  border: 2rpx solid #ff5000;
  border-radius: 6rpx;
  padding: 2rpx 10rpx;
}
.detail {
  margin-top: 14rpx;
  font-size: 26rpx;
  color: #666;
  line-height: 1.5;
}
.actions {
  margin-top: 20rpx;
  padding-top: 20rpx;
  border-top: 1rpx solid #f5f5f5;
  display: flex;
  justify-content: flex-end;
}
.action {
  margin-left: 40rpx;
  font-size: 26rpx;
  color: #666;
}
.action.danger {
  color: #e64340;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 200rpx;
}
.ph-icon {
  font-size: 80rpx;
}
.ph-title {
  margin-top: 24rpx;
  font-size: 30rpx;
  color: #999;
}
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: var(--window-bottom, 0);
  padding: 16rpx 24rpx;
  background: #fff;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
  z-index: 10;
}
.bottom-btn {
  height: 84rpx;
  line-height: 84rpx;
  text-align: center;
  border-radius: 42rpx;
  background: #ff5000;
  color: #fff;
  font-size: 30rpx;
}
</style>
