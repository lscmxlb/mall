<template>
  <view class="page">
    <view class="placeholder">
      <text class="icon">☰</text>
      <text class="title">商品分类</text>
      <text class="desc">分类浏览与搜索即将上线</text>
    </view>
  </view>
</template>

<script setup lang="ts"></script>

<style scoped>
.page {
  display: flex;
  justify-content: center;
  padding-top: 200rpx;
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.icon {
  font-size: 80rpx;
}
.title {
  margin-top: 24rpx;
  font-size: 32rpx;
  font-weight: 600;
}
.desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}
</style>
