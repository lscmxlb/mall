import { COMPONENT_META, type DiyComponent } from './types';

export const H5_BASE_URL = `${window.location.protocol}//${window.location.hostname}:3301`;

export function diyPreviewUrl(pageCode: string): string {
  return `${H5_BASE_URL}/diy/${pageCode}`;
}

export function assetUrl(url?: string): string {
  if (!url) return '';
  if (url.startsWith('http') || url.startsWith('data:')) return url;
  return `${window.location.origin}${url}`;
}

export function formatCountdown(ms: number): string {
  if (ms <= 0) return '00:00:00';
  const total = Math.floor(ms / 1000);
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const clock = [hours, minutes, seconds].map((n) => String(n).padStart(2, '0')).join(':');
  return days > 0 ? `${days}天 ${clock}` : clock;
}

export function moveItem<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length || from === to) return list;
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

/** 保存前的前端最小校验，完整规则仍以服务端为准 */
export function validateComponents(components: DiyComponent[]): string | null {
  if (components.length === 0) return '请至少添加一个区块';
  for (let i = 0; i < components.length; i += 1) {
    const { type, props } = components[i];
    const label = COMPONENT_META[type]?.label || type;
    const prefix = `第 ${i + 1} 个区块（${label}）：`;
    if (type === 'banner') {
      const items = props.items || [];
      if (!items.length) return `${prefix}至少添加一张轮播图`;
      if (items.some((item: any) => !item.image)) return `${prefix}请上传轮播图片`;
    }
    if (type === 'image' && !props.image) return `${prefix}请上传图片`;
    if (type === 'text' && !String(props.content || '').trim()) return `${prefix}文本内容不能为空`;
    if (type === 'nav') {
      const items = props.items || [];
      if (!items.length) return `${prefix}至少添加一个导航项`;
      if (items.some((item: any) => !String(item.title || '').trim()))
        return `${prefix}导航标题不能为空`;
    }
    if (type === 'menu_products') {
      const groups = props.groups || [];
      if (!groups.length) return `${prefix}至少添加一个分类分组`;
      if (groups.some((group: any) => !String(group.title || '').trim()))
        return `${prefix}分组名称不能为空`;
    }
    if (type === 'notice' && !String(props.text || '').trim()) return `${prefix}公告内容不能为空`;
    if (type === 'countdown' && !props.end_time) return `${prefix}请选择结束时间`;
    if (type === 'video' && !String(props.url || '').trim()) return `${prefix}请填写视频地址`;
    if (type === 'rich_text' && !String(props.html || '').trim()) return `${prefix}富文本内容不能为空`;
  }
  return null;
}
