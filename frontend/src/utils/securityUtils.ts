/**
 * 安全工具函数 - 提供XSS防护、输入验证等安全功能
 */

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

// 特定类型验证器
export const isValidEmail = (email: string): boolean => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return emailRegex.test(email);
};

export const isValidPhone = (phone: string): boolean => {
  const phoneRegex = /^1[3-9]\d{9}$/;
  return phoneRegex.test(phone);
};

export const isValidUsername = (username: string): boolean => {
  const usernameRegex = /^[\w\u4e00-\u9fa5]{2,20}$/;
  return usernameRegex.test(username);
};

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

/**
 * URL安全性验证
 * @param url 要验证的URL
 * @returns 是否安全
 */
export const isSafeUrl = (url: string): boolean => {
  try {
    const parsedUrl = new URL(url, window.location.href);
    return ['http:', 'https:'].includes(parsedUrl.protocol);
  } catch {
    return false;
  }
};