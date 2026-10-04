# Frontend Security Framework v2

## 概述

本安全框架提供了全面的前端安全防护措施，包括XSS防护、输入验证、安全编码实践等。该框架专为Django + React + TypeScript + Ant Design技术栈设计，确保应用程序在前端层面的安全性。

## 核心安全组件

### 1. XSS防护系统

#### HTML转义工具函数
```typescript
/**
 * HTML转义函数 - 防止XSS攻击
 * @param str 要转义的字符串
 * @returns 转义后的安全字符串
 */
export const escapeHtml = (str: string): string => {
  if (typeof str !== 'string') {
    return String(str);
  }
  
  const escapeMap: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#x27;',
    '/': '&#x2F;',
    '`': '&#x60;',
    '=': '&#x3D;'
  };
  
  return str.replace(/[&<>"'`=/]/g, (s) => escapeMap[s]);
};
```

#### 深度对象转义
```typescript
/**
 * 深度HTML转义对象
 * @param obj 要转义的对象
 * @returns 转义后的对象
 */
export const escapeHtmlObject = (obj: any): any => {
  if (obj === null || obj === undefined) {
    return obj;
  }
  
  if (typeof obj === 'string') {
    return escapeHtml(obj);
  }
  
  if (Array.isArray(obj)) {
    return obj.map(item => escapeHtmlObject(item));
  }
  
  if (typeof obj === 'object') {
    const result: Record<string, any> = {};
    for (const [key, value] of Object.entries(obj)) {
      result[escapeHtml(key)] = escapeHtmlObject(value);
    }
    return result;
  }
  
  return obj;
};
```

#### 安全的React组件
```tsx
// SafeText组件 - 自动转义文本内容
import React from 'react';
import { escapeHtml } from '@/utils/securityUtils';

interface SafeTextProps {
  children: string | number | null | undefined;
  className?: string;
}

export const SafeText: React.FC<SafeTextProps> = ({ children, className }) => {
  const safeContent = escapeHtml(String(children ?? ''));
  return <span className={className} dangerouslySetInnerHTML={{ __html: safeContent }} />;
};

// SafeLink组件 - 安全的链接处理
interface SafeLinkProps {
  href: string;
  children: React.ReactNode;
  className?: string;
  target?: string;
}

export const SafeLink: React.FC<SafeLinkProps> = ({ href, children, className, target = '_blank' }) => {
  // 验证URL安全性
  const isSafeUrl = (url: string): boolean => {
    try {
      const parsedUrl = new URL(url, window.location.href);
      return ['http:', 'https:'].includes(parsedUrl.protocol);
    } catch {
      return false;
    }
  };

  if (!isSafeUrl(href)) {
    return <span className={className}>{children}</span>;
  }

  return (
    <a 
      href={href} 
      className={className}
      target={target}
      rel="noopener noreferrer"
    >
      {children}
    </a>
  );
};
```

### 2. 输入验证系统

#### 综合输入验证器
```typescript
/**
 * 输入验证函数 - 验证字符串是否包含危险字符
 * @param input 输入字符串
 * @param options 验证选项
 * @returns 验证结果
 */
export const validateInput = (
  input: string, 
  options: {
    maxLength?: number;
    allowHtml?: boolean;
    allowedTags?: string[];
    pattern?: RegExp;
    required?: boolean;
  } = {}
): { isValid: boolean; sanitized: string; errors: string[] } => {
  const errors: string[] = [];
  let sanitized = input;

  // 必填验证
  if (options.required && (!input || input.trim() === '')) {
    errors.push('此字段为必填项');
  }

  // 长度限制
  if (options.maxLength && input.length > options.maxLength) {
    errors.push(`输入长度超过限制 ${options.maxLength} 字符`);
  }

  // HTML内容检查
  if (!options.allowHtml && /<[a-z][\s\S]*>/i.test(input)) {
    errors.push('输入包含不允许的HTML标签');
    sanitized = escapeHtml(input);
  }

  // 正则表达式模式验证
  if (options.pattern && !options.pattern.test(input)) {
    errors.push('输入格式不符合要求');
  }

  // 白名单HTML标签过滤
  if (options.allowHtml && options.allowedTags && options.allowedTags.length > 0) {
    const allowedTagsPattern = new RegExp(
      `<\/?(${options.allowedTags.join('|')})[^>]*>`,
      'gi'
    );
    sanitized = input.replace(/<\/?[^>]+>/g, (match) => {
      if (allowedTagsPattern.test(match)) {
        return match;
      }
      return escapeHtml(match);
    });
  }

  return {
    isValid: errors.length === 0,
    sanitized,
    errors
  };
};
```

#### 特定类型验证器
```typescript
// 邮箱验证
export const isValidEmail = (email: string): boolean => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return emailRegex.test(email);
};

// 手机号验证（中国）
export const isValidPhone = (phone: string): boolean => {
  const phoneRegex = /^1[3-9]\d{9}$/;
  return phoneRegex.test(phone);
};

// 用户名验证
export const isValidUsername = (username: string): boolean => {
  const usernameRegex = /^[\w\u4e00-\u9fa5]{2,20}$/;
  return usernameRegex.test(username);
};

// 密码强度验证
export const validatePasswordStrength = (password: string): { 
  valid: boolean; 
  score: number; 
  message: string 
} => {
  let score = 0;
  let messages: string[] = [];
  
  if (password.length >= 8) score += 1;
  else messages.push('密码长度至少8位');
  
  if (/[a-z]/.test(password)) score += 1;
  else messages.push('包含小写字母');
  
  if (/[A-Z]/.test(password)) score += 1;
  else messages.push('包含大写字母');
  
  if (/[0-9]/.test(password)) score += 1;
  else messages.push('包含数字');
  
  if (/[^a-zA-Z0-9]/.test(password)) score += 1;
  else messages.push('包含特殊字符');
  
  const valid = score >= 3;
  const message = valid ? '密码强度良好' : `密码强度不足，请包含：${messages.join('、')}`;
  
  return { valid, score, message };
};
```

### 3. CSV安全导出

```typescript
/**
 * CSV安全导出 - 防止CSV注入攻击
 * @param data 要导出的数据
 * @returns 安全的CSV内容
 */
export const sanitizeCsvData = (data: any[]): any[] => {
  return data.map(row => {
    if (Array.isArray(row)) {
      return row.map(cell => {
        if (typeof cell === 'string') {
          // 防止CSV公式注入
          if (/^[-@=+]/.test(cell)) {
            return `'${cell}`;
          }
          // 转义引号
          return cell.replace(/"/g, '""');
        }
        return cell;
      });
    }
    return row;
  });
};
```

### 4. 安全的API调用

#### 安全的fetch封装
```typescript
import { escapeHtmlObject } from '@/utils/securityUtils';

interface ApiOptions {
  method?: string;
  headers?: Record<string, string>;
  body?: any;
  sanitizeResponse?: boolean;
}

export const secureFetch = async (
  url: string,
  options: ApiOptions = {}
): Promise<any> => {
  const defaultHeaders: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Requested-With': 'XMLHttpRequest',
  };

  // 合并headers
  const headers = { ...defaultHeaders, ...options.headers };

  // 处理请求体
  let body = options.body;
  if (body && typeof body === 'object') {
    // 转义请求体中的敏感内容
    body = escapeHtmlObject(body);
  }

  const fetchOptions: RequestInit = {
    method: options.method || 'GET',
    headers,
    credentials: 'include', // 包含cookies
  };

  if (body) {
    fetchOptions.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(url, fetchOptions);
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    
    // 可选：对响应数据进行转义
    if (options.sanitizeResponse) {
      return escapeHtmlObject(data);
    }
    
    return data;
  } catch (error) {
    console.error('Secure fetch error:', error);
    throw error;
  }
};
```

### 5. Ant Design集成安全组件

#### 安全的表单组件
```tsx
import { Form, Input, Button, message } from 'antd';
import { validateInput } from '@/utils/securityUtils';

interface SecureFormProps {
  onSubmit: (values: any) => void;
}

export const SecureForm: React.FC<SecureFormProps> = ({ onSubmit }) => {
  const [form] = Form.useForm();

  const handleFinish = (values: any) => {
    // 对表单值进行安全验证
    const validatedValues: Record<string, any> = {};
    let hasErrors = false;

    Object.entries(values).forEach(([key, value]) => {
      if (typeof value === 'string') {
        const validation = validateInput(value, {
          maxLength: 500,
          allowHtml: false,
          required: true
        });
        
        if (!validation.isValid) {
          hasErrors = true;
          message.error(`字段 ${key} 验证失败: ${validation.errors.join(', ')}`);
          return;
        }
        
        validatedValues[key] = validation.sanitized;
      } else {
        validatedValues[key] = value;
      }
    });

    if (!hasErrors) {
      onSubmit(validatedValues);
    }
  };

  return (
    <Form form={form} onFinish={handleFinish}>
      <Form.Item
        name="title"
        rules={[{ required: true, message: '请输入标题' }]}
      >
        <Input placeholder="标题" />
      </Form.Item>
      
      <Form.Item
        name="description"
        rules={[{ required: true, message: '请输入描述' }]}
      >
        <Input.TextArea placeholder="描述" rows={4} />
      </Form.Item>
      
      <Form.Item>
        <Button type="primary" htmlType="submit">
          提交
        </Button>
      </Form.Item>
    </Form>
  );
};
```

### 6. 安全配置

#### 安全策略配置
```typescript
// security.config.ts
export const SECURITY_CONFIG = {
  // XSS防护
  xssProtection: {
    enabled: true,
    autoEscape: true,
    allowedTags: ['b', 'i', 'em', 'strong'], // 仅允许这些HTML标签
  },
  
  // 输入验证
  inputValidation: {
    maxLength: 1000,
    disallowHtml: true,
    disallowScripts: true,
    disallowUrls: false,
  },
  
  // CSRF保护
  csrfProtection: {
    enabled: true,
    headerName: 'X-CSRFToken',
  },
  
  // 内容安全策略
  csp: {
    enabled: true,
    directives: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'", "'unsafe-inline'"], // 注意：生产环境应移除unsafe-inline
      styleSrc: ["'self'", "'unsafe-inline'"],
      imgSrc: ["'self'", 'data:', 'https:'],
      connectSrc: ["'self'"],
      frameSrc: ["'none'"],
      objectSrc: ["'none'"],
    }
  }
};
```

## 实施指南

### 1. 全局集成

在应用入口文件中集成安全框架：

```typescript
// main.tsx 或 App.tsx
import { SecurityProvider } from '@/contexts/SecurityContext';
import { applySecurityPolicies } from '@/utils/securityUtils';

// 应用安全策略
applySecurityPolicies();

function App() {
  return (
    <SecurityProvider>
      {/* 应用其他组件 */}
    </SecurityProvider>
  );
}
```

### 2. 组件使用规范

- **所有用户输入**必须通过`validateInput`函数验证
- **所有动态内容显示**必须使用`SafeText`或`escapeHtml`函数
- **所有外部链接**必须使用`SafeLink`组件
- **所有API调用**必须使用`secureFetch`函数
- **所有表单提交**必须使用安全表单组件

### 3. 安全测试

#### 单元测试示例
```typescript
// securityUtils.test.ts
import { escapeHtml, validateInput } from '@/utils/securityUtils';

describe('Security Utils', () => {
  test('escapeHtml should escape dangerous characters', () => {
    expect(escapeHtml('<script>alert("xss")</script>'))
      .toBe('&lt;script&gt;alert(&quot;xss&quot;)&lt;&#x2F;script&gt;');
  });

  test('validateInput should reject HTML when not allowed', () => {
    const result = validateInput('<div>test</div>', { allowHtml: false });
    expect(result.isValid).toBe(false);
    expect(result.errors).toContain('输入包含不允许的HTML标签');
  });

  test('validateInput should allow whitelisted HTML tags', () => {
    const result = validateInput('<b>bold</b>', { 
      allowHtml: true, 
      allowedTags: ['b'] 
    });
    expect(result.isValid).toBe(true);
    expect(result.sanitized).toBe('<b>bold</b>');
  });
});
```

## 安全最佳实践

1. **永远不要信任用户输入** - 所有输入都必须验证和转义
2. **最小权限原则** - 前端只请求必要的数据和权限
3. **安全默认值** - 安全功能默认开启，需要显式关闭
4. **定期安全审计** - 定期检查和更新安全措施
5. **错误处理** - 不要在错误信息中泄露敏感信息
6. **依赖管理** - 定期更新依赖包，修复已知漏洞

## 版本变更

### v2.0 新增特性

1. **深度对象转义** - 支持嵌套对象的递归转义
2. **增强的输入验证** - 支持更多验证选项和自定义规则
3. **Ant Design集成** - 提供安全的UI组件封装
4. **CSP支持** - 内容安全策略配置
5. **CSV安全导出** - 防止CSV注入攻击
6. **安全上下文** - 提供全局安全状态管理

## 维护说明

- 本框架应与后端安全措施配合使用
- 定期更新以应对新的安全威胁
- 在生产环境中禁用调试信息
- 监控安全事件并及时响应

---
**最后更新**: 2026-03-11  
**版本**: 2.0  
**作者**: OpenClaw Security Team