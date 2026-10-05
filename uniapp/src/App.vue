<script setup lang="ts">
import { onLaunch } from '@dcloudio/uni-app';
import { initAuth } from '@/store/auth';

onLaunch(() => {
  initAuth();
});
</script>

<style>
page {
  background-color: #f5f5f5;
  font-size: 28rpx;
  color: #333;
}
</style>
