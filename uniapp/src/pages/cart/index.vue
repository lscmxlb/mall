<template>
  <view class="page">
    <!-- 未登录 -->
    <view v-if="!loggedIn" class="placeholder">
      <text class="ph-icon">🛒</text>
      <text class="ph-title">{{ $t("登录后查看购物车") }}</text>
      <text class="ph-desc">{{ $t("账号购物车数据跨端同步") }}</text>
      <button class="ph-btn" size="mini" @click="goLogin">{{ $t("去登录") }}</button>
    </view>

    <!-- 空购物车 -->
    <view v-else-if="!loading && items.length === 0" class="placeholder">
      <text class="ph-icon">🛒</text>
      <text class="ph-title">{{ $t("购物车还是空的") }}</text>
      <text class="ph-desc">{{ $t("去挑选喜欢的商品吧") }}</text>
      <button class="ph-btn" size="mini" @click="goShopping">{{ $t("去逛逛") }}</button>
    </view>

    <!-- 购物车列表 -->
    <template v-else>
      <view class="toolbar">
        <text class="toolbar-count">{{ $t("共") }} {{ items.length }} {{ $t("种商品") }}</text>
        <text class="toolbar-edit" @click="editMode = !editMode">{{ editMode ? $t('完成') : $t('编辑') }}</text>
      </view>

      <view class="list">
        <view v-for="item in items" :key="item.id" class="cart-item">
          <view class="check" :class="{ checked: isSelected(item.id) }" @click="toggleSelect(item.id)">
            <text v-if="isSelected(item.id)" class="check-mark">✓</text>
          </view>

          <image
            v-if="item.product_image"
            class="thumb"
            :src="mediaUrl(item.product_image)"
            mode="aspectFill"
            @click="goProduct(item)"
          />
          <view v-else class="thumb thumb-empty" @click="goProduct(item)">
            <text>🛒</text>
          </view>

          <view class="info">
            <text class="name" @click="goProduct(item)">{{ item.product_name }}</text>
            <text v-if="specText(item)" class="spec">{{ specText(item) }}</text>
            <view class="row">
              <text class="price">¥{{ formatPrice(cartItemPrice(item)) }}</text>
              <view v-if="!editMode" class="stepper">
                <view class="step-btn" :class="{ disabled: item.quantity <= 1 }" @click="changeQty(item, -1)">−</view>
                <text class="step-num">{{ item.quantity }}</text>
                <view class="step-btn" :class="{ disabled: item.quantity >= 99 }" @click="changeQty(item, 1)">＋</view>
              </view>
              <text v-else class="qty-plain">×{{ item.quantity }}</text>
            </view>
          </view>
        </view>
      </view>

      <!-- 底部结算栏 -->
      <view class="bottom-bar">
        <view class="check-all" @click="toggleSelectAll">
          <view class="check" :class="{ checked: allSelected }">
            <text v-if="allSelected" class="check-mark">✓</text>
          </view>
          <text class="check-all-text">{{ $t("全选") }}</text>
        </view>

        <template v-if="editMode">
          <view
            class="bottom-btn danger"
            :class="{ disabled: selectedIds.length === 0 }"
            @click="removeSelected"
          >
            {{ $t("删除所选") }}({{ selectedIds.length }})
          </view>
        </template>
        <template v-else>
          <view class="bottom-total">
            {{ $t("合计：") }}<text class="amount">¥{{ totalAmount }}</text>
          </view>
          <view
            class="bottom-btn primary"
            :class="{ disabled: selectedIds.length === 0 }"
            @click="goCheckout"
          >
            {{ $t("去结算") }}({{ selectedIds.length }})
          </view>
        </template>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { authState } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';
import { cartApi, cartItemPrice, cartItemSubtotal, type CartItem } from '@/api/cart';
import { formatPrice, mediaUrl } from '@/api/product';
import { t } from '@/i18n';

const loggedIn = computed(() => !!authState.token);
const loading = ref(false);
const items = ref<CartItem[]>([]);
const selectedIds = ref<number[]>([]);
const editMode = ref(false);

onShow(() => {
  refreshCartBadge();
  load();
});

async function load() {
  if (!loggedIn.value) {
    items.value = [];
    selectedIds.value = [];
    return;
  }
  loading.value = true;
  try {
    const res = await cartApi.getList({ page: 1, page_size: 100 });
    items.value = res.results || [];
    const validIds = items.value.map((i) => i.id);
    const kept = selectedIds.value.filter((id) => validIds.indexOf(id) >= 0);
    selectedIds.value = kept.length ? kept : validIds;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function specText(item: CartItem): string {
  return (item.sku_specs || []).join(' / ');
}

function isSelected(id: number): boolean {
  return selectedIds.value.indexOf(id) >= 0;
}

function toggleSelect(id: number) {
  if (isSelected(id)) {
    selectedIds.value = selectedIds.value.filter((x) => x !== id);
  } else {
    selectedIds.value = [...selectedIds.value, id];
  }
}

const allSelected = computed(() => items.value.length > 0 && selectedIds.value.length === items.value.length);

function toggleSelectAll() {
  selectedIds.value = allSelected.value ? [] : items.value.map((i) => i.id);
}

const totalAmount = computed(() => {
  const total = items.value
    .filter((i) => isSelected(i.id))
    .reduce((sum, i) => sum + cartItemSubtotal(i), 0);
  return total.toFixed(2);
});

async function changeQty(item: CartItem, delta: number) {
  const next = item.quantity + delta;
  if (next < 1 || next > 99) return;
  const prev = item.quantity;
  item.quantity = next;
  try {
    await cartApi.update(item.id, next);
    refreshCartBadge();
  } catch (e) {
    item.quantity = prev;
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

function removeSelected() {
  if (selectedIds.value.length === 0) return;
  uni.showModal({
    title: t('删除商品'),
    content: `${t('确定删除所选')} ${selectedIds.value.length} ${t('件商品吗？')}`,
    success: async (res) => {
      if (!res.confirm) return;
      try {
        await cartApi.removeBatch(selectedIds.value);
      } catch (e) {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      }
      selectedIds.value = [];
      editMode.value = false;
      await load();
      refreshCartBadge();
    },
  });
}

function goCheckout() {
  if (selectedIds.value.length === 0) {
    uni.showToast({ title: t('请先选择商品'), icon: 'none' });
    return;
  }
  uni.navigateTo({ url: `/pages/order/checkout?ids=${selectedIds.value.join(',')}` });
}

function goProduct(item: CartItem) {
  uni.navigateTo({ url: `/pages/product/detail?id=${item.product_id}` });
}

function goShopping() {
  uni.switchTab({ url: '/pages/index/index' });
}

function goLogin() {
  uni.navigateTo({ url: '/pages/auth/login' });
}
</script>

<style scoped>
.page {
  padding: 20rpx 20rpx 200rpx;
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
  font-size: 32rpx;
  font-weight: 600;
}
.ph-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
.ph-btn {
  margin-top: 24rpx;
  background: #ff5000;
  color: #fff;
  font-size: 26rpx;
}
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16rpx 12rpx;
}
.toolbar-count {
  font-size: 26rpx;
  color: #666;
}
.toolbar-edit {
  font-size: 26rpx;
  color: #ff5000;
  padding: 8rpx 16rpx;
}
.list {
  display: flex;
  flex-direction: column;
}
.cart-item {
  display: flex;
  align-items: center;
  padding: 24rpx;
  margin-bottom: 20rpx;
  background: #fff;
  border-radius: 16rpx;
}
.check {
  width: 40rpx;
  height: 40rpx;
  border-radius: 50%;
  border: 2rpx solid #ccc;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.check.checked {
  background: #ff5000;
  border-color: #ff5000;
}
.check-mark {
  color: #fff;
  font-size: 24rpx;
  line-height: 1;
}
.thumb {
  width: 160rpx;
  height: 160rpx;
  border-radius: 12rpx;
  margin: 0 20rpx;
  background: #f5f5f5;
  flex-shrink: 0;
}
.thumb-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 48rpx;
}
.info {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.name {
  font-size: 28rpx;
  color: #333;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}
.spec {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
  background: #f6f6f6;
  align-self: flex-start;
  padding: 4rpx 12rpx;
  border-radius: 6rpx;
}
.row {
  margin-top: 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.price {
  color: #ff5000;
  font-size: 30rpx;
  font-weight: 600;
}
.qty-plain {
  font-size: 26rpx;
  color: #999;
}
.stepper {
  display: flex;
  align-items: center;
}
.step-btn {
  width: 52rpx;
  height: 52rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2rpx solid #e5e5e5;
  border-radius: 8rpx;
  font-size: 30rpx;
  color: #333;
}
.step-btn.disabled {
  color: #ccc;
}
.step-num {
  min-width: 64rpx;
  text-align: center;
  font-size: 28rpx;
}
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: var(--window-bottom, 0);
  height: 104rpx;
  background: #fff;
  display: flex;
  align-items: center;
  padding: 0 24rpx;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
  z-index: 10;
}
.check-all {
  display: flex;
  align-items: center;
}
.check-all-text {
  margin-left: 12rpx;
  font-size: 26rpx;
  color: #333;
}
.bottom-total {
  flex: 1;
  text-align: right;
  margin-right: 20rpx;
  font-size: 26rpx;
  color: #333;
}
.amount {
  color: #ff5000;
  font-size: 32rpx;
  font-weight: 600;
}
.bottom-btn {
  padding: 0 40rpx;
  height: 72rpx;
  line-height: 72rpx;
  border-radius: 36rpx;
  font-size: 28rpx;
  color: #fff;
}
.bottom-btn.primary {
  background: #ff5000;
}
.bottom-btn.danger {
  background: #e64340;
  margin-left: auto;
  flex: none;
}
.bottom-btn.disabled {
  opacity: 0.5;
}
</style>
