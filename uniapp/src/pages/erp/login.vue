<template>
  <view class="page">
    <view class="brand">
      <view class="brand-mark">ERP</view>
      <text class="brand-name">{{ $t("移动商家工作台") }}</text>
      <text class="brand-slogan">{{ $t("审批 · 库存 · 报表 · 工单") }}</text>
    </view>

    <view class="form">
      <input
        v-model="username"
        class="input"
        :placeholder="$t('ERP 账号')"
        :disabled="loading"
      />
      <input
        v-model="password"
        class="input"
        type="password"
        :placeholder="$t('密码')"
        :disabled="loading"
        @confirm="onLogin"
      />
      <button class="btn-primary" :disabled="loading" @click="onLogin">
        {{ loading ? $t("登录中...") : $t("登录工作台") }}
      </button>
    </view>

    <text class="tip">{{ $t("使用商家/员工账号登录，与商城买家会话相互独立") }}</text>
    <view class="back" @click="backToMall">{{ $t("返回商城") }} ›</view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { erpApi } from '@/api/erp';
import { getErpToken, saveErpSession } from '@/api/erp/client';
import { t } from '@/i18n';

const username = ref('');
const password = ref('');
const loading = ref(false);

onShow(() => {
  if (getErpToken()) {
    uni.redirectTo({ url: '/pages/erp/index' });
  }
});

async function onLogin() {
  if (loading.value) return;
  if (!username.value.trim() || !password.value) {
    uni.showToast({ title: t('请输入账号和密码'), icon: 'none' });
    return;
  }
  loading.value = true;
  try {
    const res = await erpApi.login(username.value.trim(), password.value);
    saveErpSession(res.token, res);
    uni.showToast({ title: t('登录成功'), icon: 'success' });
    setTimeout(() => {
      uni.redirectTo({ url: '/pages/erp/index' });
    }, 300);
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('登录失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function backToMall() {
  uni.switchTab({ url: '/pages/user/index' });
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding: 96rpx 48rpx 60rpx;
  background: linear-gradient(180deg, #eef3ff 0%, #f5f6f8 40%);
}
.brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 72rpx;
}
.brand-mark {
  width: 128rpx;
  height: 128rpx;
  border-radius: 32rpx;
  background: linear-gradient(135deg, #2f54eb, #5b7cfa);
  color: #fff;
  font-size: 40rpx;
  font-weight: 700;
  letter-spacing: 2rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12rpx 28rpx rgba(47, 84, 235, 0.28);
}
.brand-name {
  margin-top: 28rpx;
  font-size: 40rpx;
  font-weight: 700;
  color: #1f2a44;
}
.brand-slogan {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #8a94a6;
}
.form {
  display: flex;
  flex-direction: column;
}
.input {
  height: 92rpx;
  padding: 0 28rpx;
  margin-bottom: 24rpx;
  background: #fff;
  border-radius: 14rpx;
  font-size: 28rpx;
  box-shadow: 0 4rpx 16rpx rgba(31, 42, 68, 0.04);
}
.btn-primary {
  margin-top: 12rpx;
  background: #2f54eb;
  color: #fff;
  font-size: 30rpx;
}
.tip {
  display: block;
  margin-top: 40rpx;
  font-size: 22rpx;
  color: #9aa4b5;
  text-align: center;
  line-height: 1.6;
}
.back {
  margin-top: 24rpx;
  text-align: center;
  font-size: 26rpx;
  color: #2f54eb;
}
</style>