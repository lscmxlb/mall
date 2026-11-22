<template>
  <view class="uploader">
    <view v-for="(item, index) in modelValue" :key="item.id || item.url" class="uploader-item">
      <image class="uploader-img" :src="mediaUrl(item.url)" mode="aspectFill" @click="preview(index)" />
      <view class="uploader-remove" @click.stop="remove(index)">×</view>
    </view>
    <view
      v-if="modelValue.length < max"
      class="uploader-add"
      :class="{ disabled: uploading || disabled }"
      @click="choose"
    >
      <text class="uploader-add-icon">{{ uploading ? '…' : '+' }}</text>
      <text class="uploader-add-text">{{ uploading ? $t("上传中") : $t("上传图片") }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { uploadMedia, type UploadedMedia } from '@/api/client';
import { mediaUrl } from '@/api/product';
import { t } from '@/i18n';

const props = withDefaults(
  defineProps<{
    modelValue: UploadedMedia[];
    max?: number;
    disabled?: boolean;
  }>(),
  { max: 9, disabled: false },
);

const emit = defineEmits<{
  (e: 'update:modelValue', value: UploadedMedia[]): void;
  (e: 'change', value: UploadedMedia[]): void;
}>();

const uploading = ref(false);

function update(list: UploadedMedia[]) {
  emit('update:modelValue', list);
  emit('change', list);
}

function preview(index: number) {
  const urls = props.modelValue.map((item) => mediaUrl(item.url)).filter(Boolean);
  if (!urls.length) return;
  uni.previewImage({ urls, current: urls[index] });
}

function remove(index: number) {
  const list = props.modelValue.slice();
  list.splice(index, 1);
  update(list);
}

function choose() {
  if (uploading.value || props.disabled) return;
  const remain = props.max - props.modelValue.length;
  if (remain <= 0) return;
  uni.chooseImage({
    count: remain,
    sizeType: ['compressed'],
    sourceType: ['album', 'camera'],
    success: async (res) => {
      const raw = res.tempFilePaths;
      const paths = (Array.isArray(raw) ? raw : [raw]).filter(Boolean);
      if (!paths.length) return;
      uploading.value = true;
      const added: UploadedMedia[] = [];
      try {
        for (const path of paths) {
          const media = await uploadMedia(path);
          if (media && media.id) added.push(media);
        }
        if (added.length) update([...props.modelValue, ...added]);
      } catch (err) {
        uni.showToast({ title: (err as Error).message || t('图片上传失败'), icon: 'none' });
      } finally {
        uploading.value = false;
      }
    },
  });
}
</script>

<style scoped>
.uploader {
  display: flex;
  flex-wrap: wrap;
}
.uploader-item {
  position: relative;
  width: 160rpx;
  height: 160rpx;
  margin: 0 16rpx 16rpx 0;
  border-radius: 12rpx;
  overflow: hidden;
  background: #f5f5f5;
}
.uploader-img {
  width: 100%;
  height: 100%;
}
.uploader-remove {
  position: absolute;
  right: 0;
  top: 0;
  width: 40rpx;
  height: 40rpx;
  line-height: 36rpx;
  text-align: center;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-size: 30rpx;
  border-bottom-left-radius: 12rpx;
}
.uploader-add {
  width: 160rpx;
  height: 160rpx;
  margin: 0 16rpx 16rpx 0;
  border-radius: 12rpx;
  border: 2rpx dashed #ddd;
  background: #fafafa;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
.uploader-add.disabled {
  opacity: 0.5;
}
.uploader-add-icon {
  font-size: 44rpx;
  color: #bbb;
  line-height: 1;
}
.uploader-add-text {
  margin-top: 10rpx;
  font-size: 20rpx;
  color: #999;
}
</style>