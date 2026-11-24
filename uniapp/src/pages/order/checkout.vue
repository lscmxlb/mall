<template>
  <view class="page">
    <template v-if="ready">
      <!-- 履约方式 -->
      <view v-if="water && water.is_water" class="section">
        <view class="section-title">{{ $t("履约方式") }}</view>
        <view class="delivery-switch">
          <view
            class="delivery-option"
            :class="{ active: deliveryType === 2 }"
            @click="changeDeliveryType(2)"
          >
            {{ $t("配送上门") }}
          </view>
          <view
            class="delivery-option"
            :class="{ active: deliveryType === 1, disabled: !water.allow_pickup }"
            @click="water.allow_pickup && changeDeliveryType(1)"
          >
            {{ $t("网点自提") }}
          </view>
        </view>
      </view>

      <!-- 收货地址 / 自提网点 -->
      <view v-if="!water || !water.is_water || deliveryType === 2" class="section" @click="chooseAddress">
        <view class="section-title">{{ $t("收货地址") }}</view>
        <template v-if="selectedAddress">
          <view class="addr-line">
            <text class="addr-name">{{ selectedAddress.name }}</text>
            <text class="addr-phone">{{ selectedAddress.phone }}</text>
          </view>
          <view class="addr-detail">{{ fullAddress(selectedAddress) }}</view>
        </template>
        <view v-else class="addr-empty">{{ $t("+ 选择收货地址") }}</view>
      </view>
      <view v-else class="section">
        <view class="section-title">{{ $t("自提网点") }}</view>
        <view v-if="pickupStores.length">
          <view
            v-for="store in pickupStores"
            :key="store.id"
            class="store-option"
            :class="{ active: pickupStoreId === store.id }"
            @click="pickupStoreId = store.id"
          >
            <text class="store-name">{{ store.name }}</text>
            <text class="store-addr">{{ storeAddress(store) }}</text>
          </view>
        </view>
        <view v-else class="addr-empty">{{ $t("暂无可用自提网点") }}</view>
      </view>

      <!-- 商品清单 -->
      <view class="section">
        <view class="section-title">{{ $t("商品清单") }}</view>
        <view v-for="item in items" :key="item.id" class="goods">
          <image
            v-if="item.product_image"
            class="goods-img"
            :src="mediaUrl(item.product_image)"
            mode="aspectFill"
          />
          <view v-else class="goods-img goods-img-empty"><text>🛒</text></view>
          <view class="goods-info">
            <text class="goods-name">{{ item.product_name }}</text>
            <text v-if="specText(item)" class="goods-spec">{{ specText(item) }}</text>
            <view class="goods-row">
              <text class="goods-price">¥{{ formatPrice(cartItemPrice(item)) }}</text>
              <text class="goods-qty">×{{ item.quantity }}</text>
            </view>
          </view>
        </view>
      </view>

      <!-- 循环桶押金 -->
      <view
        v-if="water && water.is_water && deliveryType === 2 && water.needed_deposit_buckets > 0"
        class="section"
      >
        <view class="section-title">{{ $t("循环桶押金") }}</view>
        <view class="deposit-desc">
          {{ $t("本单共") }} {{ water.total_buckets }} {{ $t("桶，已有押金") }}
          {{ water.paid_deposit_buckets }} {{ $t("桶，需补") }}
          {{ water.needed_deposit_buckets }} {{ $t("桶") }}
        </view>
        <view class="deposit-row">
          <view>
            <view class="deposit-label">{{ $t("缴纳数量") }}</view>
            <view class="deposit-hint">
              ¥{{ formatPrice(water.deposit_price) }}/{{ $t("桶，可少缴或暂不缴") }}
            </view>
          </view>
          <view class="stepper">
            <view
              class="stepper-btn"
              :class="{ disabled: depositCount <= 0 }"
              @click="changeDepositCount(depositCount - 1)"
            >−</view>
            <text class="stepper-value">{{ depositCount }}</text>
            <view
              class="stepper-btn"
              :class="{ disabled: depositCount >= water.needed_deposit_buckets }"
              @click="changeDepositCount(depositCount + 1)"
            >＋</view>
          </view>
        </view>
      </view>

      <!-- 买家留言 -->
      <view class="section">
        <view class="section-title">{{ $t("买家留言") }}</view>
        <textarea
          v-model="notes"
          class="notes"
          :placeholder="$t('选填：给卖家留言')"
          maxlength="200"
        />
      </view>

      <!-- 优惠券 -->
      <view class="section coupon-section" @click="chooseCoupon">
        <view class="coupon-line">
          <text class="section-title coupon-title">{{ $t("优惠券") }}</text>
          <view class="coupon-value-wrap">
            <text v-if="selectedCandidate" class="coupon-selected">
              {{ selectedCandidate.name }} -¥{{ selectedCandidate.discount.toFixed(2) }}
            </text>
            <text v-else-if="candidates.length" class="coupon-available">
              {{ candidates.length }} {{ $t("张可用") }}
            </text>
            <text v-else class="coupon-none">{{ $t("暂无可用") }}</text>
            <text class="coupon-arrow">›</text>
          </view>
        </view>
      </view>

      <!-- 支付方式 -->
      <view class="section">
        <view class="section-title">{{ $t("支付方式") }}</view>
        <view class="pay-row">
          <text class="pay-name">{{ $t("微信支付") }}</text>
          <text class="pay-check">✓</text>
        </view>
      </view>

      <!-- 金额明细 -->
      <view class="section" v-if="preview">
        <view class="sum-row">
          <text>{{ $t("商品总额") }}</text>
          <text>¥{{ preview.total_amount.toFixed(2) }}</text>
        </view>
        <view v-if="preview.discount_amount > 0" class="sum-row">
          <text>{{ $t("优惠金额") }}</text>
          <text class="discount">-¥{{ preview.discount_amount.toFixed(2) }}</text>
        </view>
        <view v-if="Number(preview.delivery_fee || 0) > 0" class="sum-row">
          <text>{{ $t("配送费") }}</text>
          <text>¥{{ Number(preview.delivery_fee).toFixed(2) }}</text>
        </view>
        <view v-if="Number(preview.deposit_amount || 0) > 0" class="sum-row">
          <text>{{ $t("桶押金") }}</text>
          <text>¥{{ Number(preview.deposit_amount).toFixed(2) }}</text>
        </view>
        <view class="sum-row sum-total">
          <text>{{ $t("应付总额") }}</text>
          <text class="amount">¥{{ payableAmount.toFixed(2) }}</text>
        </view>
      </view>
      <view v-else class="section sum-error">{{ $t("订单金额计算失败，请返回购物车重试") }}</view>

      <!-- 底部提交栏 -->
      <view class="bottom-bar">
        <view class="bottom-total">
          {{ $t("应付：") }}<text class="amount">¥{{ preview ? payableAmount.toFixed(2) : '0.00' }}</text>
        </view>
        <view class="bottom-btn" :class="{ disabled: submitDisabled }" @click="submit">
          {{ submitting ? $t('提交中…') : $t('提交订单') }}
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { refreshCartBadge } from '@/store/cart';
import { pickedAddress } from '@/store/address';
import { cartApi, cartItemPrice, type CartItem } from '@/api/cart';
import { addressApi, fullAddress, type UserAddress } from '@/api/address';
import { orderApi, type CouponCandidate, type OrderPreview, type WaterQuote } from '@/api/order';
import { formatPrice, mediaUrl } from '@/api/product';
import { storeApi, type StoreInfo } from '@/api/store';
import { t } from '@/i18n';

const items = ref<CartItem[]>([]);
const addresses = ref<UserAddress[]>([]);
const selectedAddress = ref<UserAddress | null>(null);
const preview = ref<OrderPreview | null>(null);
const notes = ref('');
const submitting = ref(false);
const ready = ref(false);
const candidates = ref<CouponCandidate[]>([]);
const selectedCouponId = ref<number | null>(null);
const selectedCandidate = ref<CouponCandidate | null>(null);
const autoApplied = ref(false);
const deliveryType = ref(2);
const pickupStores = ref<StoreInfo[]>([]);
const pickupStoreId = ref<number | null>(null);
const depositCount = ref(0);
const water = ref<WaterQuote | null>(null);
let userTouchedCoupon = false;

const payableAmount = computed(
  () => Number(preview.value?.pay_amount ?? preview.value?.final_amount ?? 0),
);
const submitDisabled = computed(() => {
  if (submitting.value || !preview.value) return true;
  const isPickup = !!water.value?.is_water && deliveryType.value === 1;
  return isPickup ? !pickupStoreId.value : !selectedAddress.value;
});

let selectedIds: number[] = [];
let loadedOnce = false;

onLoad((options?: Record<string, string>) => {
  if (!requireLogin()) return;
  selectedIds = String(options?.ids || '')
    .split(',')
    .map((s) => Number(s))
    .filter((n) => Number.isFinite(n) && n > 0);
  loadData();
});

onShow(() => {
  const picked = pickedAddress.value;
  if (picked) {
    selectedAddress.value = picked;
    pickedAddress.value = null;
  }
  // 从地址页返回时静默重拉，覆盖「新增首个地址/删除当前地址」等列表变化
  if (loadedOnce) refreshAddresses(picked?.id ?? selectedAddress.value?.id ?? 0);
});

async function refreshAddresses(preferId: number) {
  try {
    const res = await addressApi.getList();
    addresses.value = res.results || [];
    selectedAddress.value =
      addresses.value.find((a) => a.id === preferId) ||
      addresses.value.find((a) => a.is_default) ||
      addresses.value[0] ||
      null;
  } catch {
    // 网络异常保持现状，不阻塞结算
  }
}

async function loadData() {
  try {
    const [cartRes, addrRes] = await Promise.all([
      cartApi.getList({ page: 1, page_size: 100 }),
      addressApi.getList(),
    ]);
    items.value = (cartRes.results || []).filter((i) => selectedIds.indexOf(i.id) >= 0);
    addresses.value = addrRes.results || [];
    if (items.value.length === 0) {
      uni.showToast({ title: t('商品已失效，请重新选择'), icon: 'none' });
      setTimeout(() => uni.navigateBack(), 800);
      return;
    }
    selectedAddress.value =
      addresses.value.find((a) => a.is_default) || addresses.value[0] || null;
    ready.value = true;
    loadedOnce = true;
    loadPreview();
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

async function runPreview(
  couponUserId: number | null = selectedCouponId.value,
  opts: { nextDeliveryType?: number; nextDepositCount?: number } = {},
) {
  const payload: {
    items: { product_id: number; sku_id?: number | null; quantity: number }[];
    coupon_user_id?: number;
    delivery_type: number;
    deposit_count?: number;
  } = {
    items: items.value.map((i) => ({
      product_id: i.product_id,
      sku_id: i.sku_id,
      quantity: i.quantity,
    })),
    delivery_type: opts.nextDeliveryType ?? deliveryType.value,
  };
  if (opts.nextDepositCount !== undefined) payload.deposit_count = opts.nextDepositCount;
  if (couponUserId) payload.coupon_user_id = couponUserId;
  const result = await orderApi.preview(payload);
  preview.value = result;
  water.value = result.water || null;
  if (result.water) depositCount.value = result.water.deposit_count;
  candidates.value = result.coupon_candidates || [];
  selectedCandidate.value =
    candidates.value.find((item) => item.id === couponUserId) || null;
  return result;
}

async function loadPreview(couponUserId: number | null = selectedCouponId.value) {
  try {
    const result = await runPreview(couponUserId);

    // 首次预览：自动匹配最优券并二次试算（用户手动改选后不再覆盖）
    if (
      !autoApplied.value &&
      !userTouchedCoupon &&
      !couponUserId &&
      result.auto_coupon_id
    ) {
      autoApplied.value = true;
      selectedCouponId.value = result.auto_coupon_id;
      await runPreview(result.auto_coupon_id, {
        nextDepositCount: result.water?.deposit_count,
      });
    }
    if (water.value?.allow_pickup) {
      void loadPickupStores(selectedAddress.value?.city);
    }
  } catch (e) {
    preview.value = null;
    water.value = null;
    candidates.value = [];
    selectedCandidate.value = null;
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

async function loadPickupStores(city?: string) {
  try {
    const res = await storeApi.list(city ? { city, pickup: true } : { pickup: true });
    pickupStores.value = res.results || [];
    if (!pickupStoreId.value) {
      pickupStoreId.value = pickupStores.value[0]?.id ?? null;
    }
  } catch {
    pickupStores.value = [];
  }
}

async function changeDeliveryType(next: number) {
  if (next === deliveryType.value) return;
  if (next === 1 && !water.value?.allow_pickup) return;
  deliveryType.value = next;
  try {
    await runPreview(undefined, {
      nextDeliveryType: next,
      nextDepositCount: next === 1 ? 0 : undefined,
    });
    if (next === 1 && pickupStores.value.length === 0) {
      await loadPickupStores(selectedAddress.value?.city);
    }
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

async function changeDepositCount(next: number) {
  if (!water.value) return;
  const bounded = Math.max(0, Math.min(next, water.value.needed_deposit_buckets));
  depositCount.value = bounded;
  try {
    await runPreview(undefined, {
      nextDeliveryType: deliveryType.value,
      nextDepositCount: bounded,
    });
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

function storeAddress(store: StoreInfo): string {
  return (
    store.full_address ||
    [store.province, store.city, store.district, store.address].filter(Boolean).join(' ')
  );
}

function chooseCoupon() {
  if (!candidates.value.length) {
    uni.showToast({ title: t('暂无可用优惠券'), icon: 'none' });
    return;
  }
  const options = candidates.value.map(
    (item) => `${item.name}（-¥${item.discount.toFixed(2)}）`,
  );
  uni.showActionSheet({
    itemList: ['不使用优惠券', ...options],
    success: (res) => {
      userTouchedCoupon = true;
      const nextDepositCount = deliveryType.value === 2 ? depositCount.value : 0;
      if (res.tapIndex === 0) {
        selectedCouponId.value = null;
        selectedCandidate.value = null;
        runPreview(null, { nextDepositCount }).catch((e) => {
          uni.showToast({ title: (e as Error).message, icon: 'none' });
        });
        return;
      }
      const target = candidates.value[res.tapIndex - 1];
      if (!target) return;
      selectedCouponId.value = target.id;
      runPreview(target.id, { nextDepositCount }).catch((e) => {
        uni.showToast({ title: (e as Error).message, icon: 'none' });
      });
    },
  });
}

function specText(item: CartItem): string {
  return (item.sku_specs || []).join(' / ');
}

function chooseAddress() {
  if (addresses.value.length === 0) {
    uni.navigateTo({ url: '/pages/address/edit' });
    return;
  }
  uni.navigateTo({ url: '/pages/address/list?select=1' });
}

async function submit() {
  if (submitting.value) return;
  const isWater = !!water.value?.is_water;
  const isPickup = isWater && deliveryType.value === 1;
  if (!isPickup && !selectedAddress.value) {
    uni.showToast({ title: t('请选择收货地址'), icon: 'none' });
    return;
  }
  if (isPickup && !pickupStoreId.value) {
    uni.showToast({ title: t('请选择自提网点'), icon: 'none' });
    return;
  }
  if (!preview.value) {
    uni.showToast({ title: t('订单金额计算失败'), icon: 'none' });
    return;
  }
  const addr = selectedAddress.value;
  submitting.value = true;
  try {
    const order = await orderApi.create({
      order_type: 'product',
      payment_method: 'wechat',
      notes: notes.value || undefined,
      coupon_user_id: selectedCouponId.value || undefined,
      delivery_type: deliveryType.value,
      deposit_count: isWater ? depositCount.value : 0,
      pickup_store_id: isPickup ? pickupStoreId.value : null,
      receiver:
        isPickup || !addr
          ? undefined
          : {
              name: addr.name,
              phone: addr.phone,
              province: addr.province,
              city: addr.city,
              district: addr.district,
              detail: addr.detail,
              postal_code: addr.postal_code || '',
            },
      items: items.value.map((i) => ({
        product_id: i.product_id,
        sku_id: i.sku_id,
        quantity: i.quantity,
      })),
    });
    // 下单成功后移除已购商品，避免重复下单
    const ids = items.value.map((i) => i.id);
    if (ids.length) {
      await cartApi.removeBatch(ids).catch(() => {});
    }
    refreshCartBadge();
    uni.showToast({ title: t('订单创建成功'), icon: 'success' });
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
  padding: 20rpx 20rpx 200rpx;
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
  margin-bottom: 16rpx;
}
.delivery-switch {
  display: flex;
  gap: 20rpx;
}
.delivery-option {
  flex: 1;
  text-align: center;
  padding: 16rpx 0;
  font-size: 26rpx;
  color: #333;
  border: 1rpx solid #ddd;
  border-radius: 10rpx;
}
.delivery-option.active {
  color: #ff5000;
  border-color: #ff5000;
  background: #fff2ee;
}
.delivery-option.disabled {
  color: #bbb;
}
.store-option {
  padding: 16rpx 0;
  border-bottom: 1rpx solid #f5f5f5;
}
.store-option:last-child {
  border-bottom: none;
}
.store-option.active .store-name {
  color: #ff5000;
}
.store-name {
  display: block;
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}
.store-addr {
  display: block;
  margin-top: 6rpx;
  font-size: 24rpx;
  color: #999;
}
.deposit-desc {
  font-size: 24rpx;
  color: #666;
  line-height: 1.5;
  margin-bottom: 16rpx;
}
.deposit-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.deposit-label {
  font-size: 26rpx;
  color: #333;
}
.deposit-hint {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #999;
}
.addr-line {
  display: flex;
  align-items: baseline;
}
.addr-name {
  font-size: 32rpx;
  font-weight: 600;
  color: #333;
}
.addr-phone {
  margin-left: 20rpx;
  font-size: 26rpx;
  color: #666;
}
.addr-detail {
  margin-top: 12rpx;
  font-size: 26rpx;
  color: #666;
  line-height: 1.5;
}
.addr-empty {
  font-size: 28rpx;
  color: #ff5000;
  padding: 12rpx 0;
}
.goods {
  display: flex;
  padding: 16rpx 0;
  border-bottom: 1rpx solid #f5f5f5;
}
.goods:last-child {
  border-bottom: none;
}
.goods-img {
  width: 140rpx;
  height: 140rpx;
  border-radius: 12rpx;
  background: #f5f5f5;
  flex-shrink: 0;
}
.goods-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 44rpx;
}
.goods-info {
  flex: 1;
  margin-left: 20rpx;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.goods-name {
  font-size: 28rpx;
  color: #333;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}
.goods-spec {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #999;
}
.goods-row {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.goods-price {
  color: #ff5000;
  font-size: 28rpx;
  font-weight: 600;
}
.goods-qty {
  font-size: 26rpx;
  color: #999;
}
.notes {
  width: 100%;
  min-height: 120rpx;
  font-size: 26rpx;
  line-height: 1.5;
}
.coupon-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.coupon-title {
  margin-bottom: 0;
}
.coupon-value-wrap {
  display: flex;
  align-items: center;
}
.coupon-selected {
  font-size: 26rpx;
  color: #ff5000;
  margin-right: 8rpx;
}
.coupon-available {
  font-size: 26rpx;
  color: #ff5000;
  margin-right: 8rpx;
}
.coupon-none {
  font-size: 26rpx;
  color: #999;
  margin-right: 8rpx;
}
.coupon-arrow {
  font-size: 30rpx;
  color: #bbb;
}
.pay-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.pay-name {
  font-size: 28rpx;
  color: #333;
}
.pay-check {
  color: #07c160;
  font-size: 32rpx;
  font-weight: 700;
}
.stepper {
  display: flex;
  align-items: center;
}
.stepper-btn {
  width: 56rpx;
  height: 56rpx;
  line-height: 52rpx;
  text-align: center;
  border: 1rpx solid #ddd;
  border-radius: 8rpx;
  font-size: 32rpx;
  color: #333;
}
.stepper-btn.disabled {
  color: #ccc;
  border-color: #eee;
}
.stepper-value {
  min-width: 72rpx;
  text-align: center;
  font-size: 28rpx;
}
.sum-row {
  display: flex;
  justify-content: space-between;
  font-size: 26rpx;
  color: #666;
  padding: 10rpx 0;
}
.discount {
  color: #ff5000;
}
.sum-total {
  font-size: 28rpx;
  color: #333;
}
.amount {
  color: #ff5000;
  font-size: 32rpx;
  font-weight: 600;
}
.sum-error {
  font-size: 26rpx;
  color: #e64340;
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
.bottom-total {
  flex: 1;
  font-size: 26rpx;
  color: #333;
}
.bottom-btn {
  padding: 0 48rpx;
  height: 72rpx;
  line-height: 72rpx;
  border-radius: 36rpx;
  background: #ff5000;
  color: #fff;
  font-size: 28rpx;
}
.bottom-btn.disabled {
  opacity: 0.5;
}
</style>
