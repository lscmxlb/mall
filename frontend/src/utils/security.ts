/**
 * 前端安全工具函数
 * 包含XSS防护、输入验证等功能
 */

// XSS防护 - 转义HTML特殊字符
export const escapeHtml = (str: string): string => {
  if (typeof str !== 'string') {
    return String(str);
  }
  
  const map: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#x27;',
    '/': '&#x2F;',
  };
  
  return str.replace(/[&<>"'\/]/g, (s) => map[s]);
};

// 安全的DOM操作 - 使用textContent而不是innerHTML
export const safeSetTextContent = (element: HTMLElement, text: string): void => {
  element.textContent = escapeHtml(text);
};

// 验证URL是否安全（防止开放重定向）
export const isValidUrl = (url: string): boolean => {
  try {
    const urlObj = new URL(url, window.location.origin);
    // 只允许同源或特定可信域名
    const allowedOrigins = [
      window.location.origin,
      // 可以添加其他可信域名
    ];
    return allowedOrigins.includes(urlObj.origin);
  } catch {
    return false;
  }
};

// 验证邮箱格式
export const isValidEmail = (email: string): boolean => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return emailRegex.test(email);
};

// 验证手机号格式（中国）
export const isValidPhone = (phone: string): boolean => {
  const phoneRegex = /^1[3-9]\d{9}$/;
  return phoneRegex.test(phone);
};

// 防止SQL注入的简单验证（前端辅助）
export const sanitizeInput = (input: string): string => {
  if (typeof input !== 'string') {
    return String(input);
  }
  
  // 移除或转义危险字符
  return input
    .replace(/'/g, "''") // SQL单引号转义
    .replace(/\\/g, '\\\\') // 反斜杠转义
    .trim();
};

// 验证用户名（只允许字母、数字、下划线、中文）
export const isValidUsername = (username: string): boolean => {
  const usernameRegex = /^[\w\u4e00-\u9fa5]{2,20}$/;
  return usernameRegex.test(username);
};

// 验证密码强度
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