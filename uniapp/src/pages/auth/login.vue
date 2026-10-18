<template>
  <view class="page">
    <view class="brand">
      <text class="brand-name">{{ $t("mall商城") }}</text>
      <text class="brand-slogan">{{ $t("小程序版 · 微信小程序优先") }}</text>
    </view>

    <!-- #ifdef MP-WEIXIN -->
    <button class="btn-wechat" :disabled="loading" @click="onWechatLogin">
      {{ $t("微信一键登录") }}
    </button>
    <view class="divider">
      <text class="divider-text">{{ $t("或使用账号密码") }}</text>
    </view>
    <!-- #endif -->

    <view class="form">
      <input v-model="username" class="input" :placeholder="$t('用户名')" :disabled="loading" />
      <input
        v-model="password"
        class="input"
        type="password"
        :placeholder="$t('密码')"
        :disabled="loading"
        @confirm="onPasswordLogin"
      />
      <button class="btn-primary" :disabled="loading" @click="onPasswordLogin">
        {{ loading ? $t('登录中...') : $t('登录') }}
      </button>
    </view>

    <text class="tip">
      <!-- #ifdef MP-WEIXIN -->
      {{ $t("微信登录将绑定当前小程序的 openid；账号密码可登录已有商城账号") }}
      <!-- #endif -->
      <!-- #ifndef MP-WEIXIN -->
      {{ $t("当前端使用账号密码登录（微信一键登录仅在小程序中可用）") }}
      <!-- #endif -->
    </text>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { authApi, type UserInfo } from '@/api/auth';
import { setAuth } from '@/store/auth';
import { t } from '@/i18n';

const username = ref('');
const password = ref('');
const loading = ref(false);

function afterLogin(token: string, user: UserInfo) {
  setAuth(token, user);
  uni.showToast({ title: t('登录成功'), icon: 'success' });
  setTimeout(() => {
    const pages = getCurrentPages();
    if (pages.length > 1) {
      uni.navigateBack();
    } else {
      uni.switchTab({ url: '/pages/user/index' });
    }
  }, 400);
}

async function onPasswordLogin() {
  if (loading.value) return;
  if (!username.value.trim() || !password.value) {
    uni.showToast({ title: t('请输入用户名和密码'), icon: 'none' });
    return;
  }
  loading.value = true;
  try {
    const res = await authApi.login(username.value.trim(), password.value);
    afterLogin(res.token, res);
  } catch (err) {
    uni.showToast({ title: (err as Error).message || t('登录失败'), icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function onWechatLogin() {
  if (loading.value) return;
  loading.value = true;
  // #ifdef MP-WEIXIN
  uni.login({
    provider: 'weixin',
    success: async (loginRes) => {
      try {
        const res = await authApi.wechatLogin(loginRes.code);
        afterLogin(res.token, res.user);
      } catch (err) {
        uni.showToast({ title: (err as Error).message || t('微信登录失败'), icon: 'none' });
      } finally {
        loading.value = false;
      }
    },
    fail: () => {
      loading.value = false;
      uni.showToast({ title: t('获取微信授权失败'), icon: 'none' });
    },
  });
  // #endif
  // #ifndef MP-WEIXIN
  loading.value = false;
  // #endif
}
</script>

<style scoped>
.page {
  padding: 80rpx 48rpx;
}
.brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 80rpx;
}
.brand-name {
  font-size: 56rpx;
  font-weight: 700;
  color: #ff5000;
}
.brand-slogan {
  margin-top: 16rpx;
  font-size: 24rpx;
  color: #999;
}
.btn-wechat {
  background: #07c160;
  color: #fff;
  font-size: 30rpx;
}
.divider {
  display: flex;
  justify-content: center;
  margin: 40rpx 0 24rpx;
}
.divider-text {
  font-size: 24rpx;
  color: #bbb;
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
  border-radius: 12rpx;
  font-size: 28rpx;
}
.btn-primary {
  margin-top: 16rpx;
  background: #ff5000;
  color: #fff;
  font-size: 30rpx;
}
.tip {
  display: block;
  margin-top: 40rpx;
  font-size: 22rpx;
  color: #bbb;
  text-align: center;
  line-height: 1.6;
}
</style>
