import { ref } from 'vue';
import type { UserAddress } from '@/api/address';

/** 地址列表「选择模式」回传：选中的地址放这里，结算页 onShow 时取用（跨端一致，不依赖 eventChannel） */
export const pickedAddress = ref<UserAddress | null>(null);
