import React, { ReactNode } from 'react';
import { escapeHtml, validateInput } from './securityUtils';

/**
 * 安全增强的文本显示组件
 * 自动对传入的文本进行HTML转义
 */
interface SafeTextProps {
  children: string | number | null | undefined;
  maxLength?: number;
  className?: string;
  style?: React.CSSProperties;
}

export const SafeText: React.FC<SafeTextProps> = ({ 
  children, 
  maxLength,
  className,
  style
}) => {
  if (children === null || children === undefined) {
    return <span className={className} style={style}>-</span>;
  }
  
  let text = String(children);
  
  // 应用长度限制
  if (maxLength && text.length > maxLength) {
    text = text.substring(0, maxLength) + '...';
  }
  
  // 验证并转义输入
  const validation = validateInput(text, { maxLength });
  const safeText = validation.isValid ? escapeHtml(text) : escapeHtml(validation.sanitized);
  
  return <span 
    className={className}
    style={style}
    dangerouslySetInnerHTML={{ __html: safeText }}
  />;
};

/**
 * 安全增强的标题组件
 */
interface SafeTitleProps {
  children: string | number | null | undefined;
  level?: 1 | 2 | 3 | 4 | 5 | 6;
  className?: string;
  style?: React.CSSProperties;
}

export const SafeTitle: React.FC<SafeTitleProps> = ({ 
  children, 
  level = 1,
  className,
  style
}) => {
  if (children === null || children === undefined) {
    return null;
  }
  
  const text = String(children);
  const validation = validateInput(text);
  const safeText = validation.isValid ? escapeHtml(text) : escapeHtml(validation.sanitized);
  
  const TitleTag = `h${level}` as keyof JSX.IntrinsicElements;
  
  return <TitleTag 
    className={className}
    style={style}
    dangerouslySetInnerHTML={{ __html: safeText }}
  />;
};

/**
 * 安全增强的描述组件
 */
interface SafeDescriptionProps {
  children: string | number | null | undefined;
  className?: string;
  style?: React.CSSProperties;
}

export const SafeDescription: React.FC<SafeDescriptionProps> = ({ 
  children,
  className,
  style
}) => {
  if (children === null || children === undefined) {
    return null;
  }
  
  const text = String(children);
  const validation = validateInput(text, { maxLength: 1000 });
  const safeText = validation.isValid ? escapeHtml(text) : escapeHtml(validation.sanitized);
  
  return <p 
    className={className}
    style={style}
    dangerouslySetInnerHTML={{ __html: safeText }}
  />;
};

/**
 * 安全属性验证钩子
 * 用于在组件内部验证props的安全性
 */
export const useSafeProps = <T extends Record<string, any>>(
  props: T,
  validationRules: Record<keyof T, (value: any) => boolean>
): T => {
  const validatedProps = {} as T;
  
  for (const [key, value] of Object.entries(props)) {
    const rule = validationRules[key as keyof T];
    if (rule && !rule(value)) {
      console.warn(`Invalid prop value for ${String(key)}:`, value);
      validatedProps[key as keyof T] = undefined;
    } else {
      validatedProps[key as keyof T] = value;
    }
  }
  
  return validatedProps;
};