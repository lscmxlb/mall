<template>
  <view class="page">
    <view class="form">
      <view class="field">
        <text class="label">{{ $t("收货人") }}</text>
        <input v-model="form.name" class="input" :placeholder="$t('请输入收货人姓名')" maxlength="30" />
      </view>
      <view class="field">
        <text class="label">{{ $t("手机号") }}</text>
        <input v-model="form.phone" class="input" type="number" :placeholder="$t('请输入手机号')" maxlength="11" />
      </view>
      <!-- #ifdef MP-WEIXIN -->
      <view class="field">
        <text class="label">{{ $t("所在地区") }}</text>
        <picker mode="region" :value="regionValue" @change="onRegionChange">
          <view class="picker" :class="{ 'picker-empty': !form.province }">
            {{ form.province ? `${form.province} ${form.city} ${form.district}` : $t('请选择省/市/区') }}
          </view>
        </picker>
      </view>
      <!-- #endif -->
      <!-- #ifndef MP-WEIXIN -->
      <!-- H5 端 uni-app 不支持 region 选择器（暂不支持城市选择），降级为文本输入 -->
      <view class="field">
        <text class="label">{{ $t("省份") }}</text>
        <input v-model="form.province" class="input" :placeholder="$t('如：广东省')" maxlength="50" />
      </view>
      <view class="field">
        <text class="label">{{ $t("城市") }}</text>
        <input v-model="form.city" class="input" :placeholder="$t('如：深圳市')" maxlength="50" />
      </view>
      <view class="field">
        <text class="label">{{ $t("区县") }}</text>
        <input v-model="form.district" class="input" :placeholder="$t('如：南山区')" maxlength="50" />
      </view>
      <!-- #endif -->
      <view class="field">
        <text class="label">{{ $t("详细地址") }}</text>
        <input v-model="form.detail" class="input" :placeholder="$t('街道、楼牌号等')" maxlength="120" />
      </view>
      <view class="field">
        <text class="label">{{ $t("邮编") }}</text>
        <input v-model="form.postal_code" class="input" :placeholder="$t('选填')" maxlength="10" />
      </view>
      <view class="field field-switch">
        <text class="label">{{ $t("设为默认地址") }}</text>
        <switch :checked="form.is_default" color="#ff5000" @change="onDefaultChange" />
      </view>
    </view>

    <view class="save-bar">
      <view class="save-btn" :class="{ disabled: saving }" @click="save">
        {{ saving ? $t('保存中…') : $t('保存') }}
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import { addressApi, type AddressInput } from '@/api/address';
import { t } from '@/i18n';

const form = reactive<AddressInput>({
  name: '',
  phone: '',
  province: '',
  city: '',
  district: '',
  detail: '',
  postal_code: '',
  is_default: false,
});

const editId = ref(0);
const saving = ref(false);

const regionValue = computed(() => {
  return form.province ? [form.province, form.city, form.district] : [];
});

onLoad((options?: Record<string, string>) => {
  if (!requireLogin()) return;
  const id = Number(options?.id || 0);
  if (id) {
    editId.value = id;
    uni.setNavigationBarTitle({ title: t('编辑收货地址') });
    loadAddress(id);
  } else {
    uni.setNavigationBarTitle({ title: t('新增收货地址') });
  }
});

async function loadAddress(id: number) {
  try {
    const res = await addressApi.getList();
    const addr = (res.results || []).find((a) => a.id === id);
    if (!addr) {
      uni.showToast({ title: t('地址不存在'), icon: 'none' });
      return;
    }
    form.name = addr.name;
    form.phone = addr.phone;
    form.province = addr.province;
    form.city = addr.city;
    form.district = addr.district;
    form.detail = addr.detail;
    form.postal_code = addr.postal_code || '';
    form.is_default = addr.is_default;
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  }
}

function onRegionChange(e: any) {
  const value: string[] = e.detail.value || [];
  form.province = value[0] || '';
  form.city = value[1] || '';
  form.district = value[2] || '';
}

function onDefaultChange(e: any) {
  form.is_default = !!e.detail.value;
}

async function save() {
  if (saving.value) return;
  if (!form.name.trim()) {
    uni.showToast({ title: t('请输入收货人姓名'), icon: 'none' });
    return;
  }
  if (!/^1\d{10}$/.test(form.phone)) {
    uni.showToast({ title: t('请输入正确的手机号'), icon: 'none' });
    return;
  }
  if (!form.province.trim() || !form.city.trim() || !form.district.trim()) {
    // #ifdef MP-WEIXIN
    uni.showToast({ title: t('请选择所在地区'), icon: 'none' });
    // #endif
    // #ifndef MP-WEIXIN
    uni.showToast({ title: t('请输入省份/城市/区县'), icon: 'none' });
    // #endif
    return;
  }
  if (!form.detail.trim()) {
    uni.showToast({ title: t('请输入详细地址'), icon: 'none' });
    return;
  }
  saving.value = true;
  try {
    if (editId.value) {
      await addressApi.update(editId.value, { ...form });
    } else {
      await addressApi.create({ ...form });
    }
    uni.showToast({ title: t('已保存'), icon: 'success' });
    setTimeout(() => uni.navigateBack(), 500);
  } catch (e) {
    uni.showToast({ title: (e as Error).message, icon: 'none' });
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.page {
  padding: 20rpx 20rpx 200rpx;
}
.form {
  background: #fff;
  border-radius: 16rpx;
  padding: 8rpx 28rpx;
}
.field {
  display: flex;
  align-items: center;
  min-height: 100rpx;
  border-bottom: 1rpx solid #f5f5f5;
}
.field:last-child {
  border-bottom: none;
}
.label {
  width: 180rpx;
  font-size: 28rpx;
  color: #333;
  flex-shrink: 0;
}
.input {
  flex: 1;
  font-size: 28rpx;
}
.picker {
  flex: 1;
  font-size: 28rpx;
  color: #333;
}
.picker-empty {
  color: #999;
}
.field-switch {
  justify-content: space-between;
}
.save-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: var(--window-bottom, 0);
  padding: 16rpx 24rpx;
  background: #fff;
  box-shadow: 0 -2rpx 12rpx rgba(0, 0, 0, 0.05);
  z-index: 10;
}
.save-btn {
  height: 84rpx;
  line-height: 84rpx;
  text-align: center;
  border-radius: 42rpx;
  background: #ff5000;
  color: #fff;
  font-size: 30rpx;
}
.save-btn.disabled {
  opacity: 0.5;
}
</style>
