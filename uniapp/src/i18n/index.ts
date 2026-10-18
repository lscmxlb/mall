import { reactive } from 'vue';
import { createI18n } from 'vue-i18n';
import { http } from '@/api/client';

const STORAGE_KEY = 'mall_locale';

export interface I18nLanguage {
  id: number;
  code: string;
  name: string;
  is_default: boolean;
  is_active: boolean;
  sort_order: number;
}

export const i18nState = reactive({
  locale: 'zh-CN',
  languages: [] as I18nLanguage[],
});

export const i18n = createI18n({
  legacy: false,
  locale: 'zh-CN',
  fallbackLocale: 'zh-CN',
  messages: {},
  missingWarn: false,
  fallbackWarn: false,
});

function setComposerLocale(code: string) {
  i18nState.locale = code;
  (i18n.global.locale as unknown as { value: string }).value = code;
}

export function t(source: string): string {
  const translate = i18n.global.t as (key: string) => string;
  return translate(source);
}

export async function setLocale(code: string): Promise<void> {
  setComposerLocale(code);
  uni.setStorageSync(STORAGE_KEY, code);
  if (!code) return;
  try {
    const data = await http.get<{ messages: Record<string, string> }>(
      `/api/i18n/messages/${encodeURIComponent(code)}/`,
      { auth: false },
    );
    i18n.global.setLocaleMessage(code, data.messages || {});
  } catch {
    i18n.global.setLocaleMessage(code, {});
  }
}

export async function initI18n(): Promise<void> {
  try {
    const data = await http.get<{ results: I18nLanguage[] }>(
      '/api/i18n/languages/',
      { auth: false },
    );
    const list = data.results || [];
    i18nState.languages = list;
    const stored = uni.getStorageSync(STORAGE_KEY);
    const target = list.find((item) => item.code === stored)
      || list.find((item) => item.is_default)
      || list[0];
    if (target) await setLocale(target.code);
  } catch {
    // 词典加载失败时保留中文源文案
  }
}
