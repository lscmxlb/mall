/**
 * 安全配置
 */
export const SECURITY_CONFIG = {
  // 会话超时时间（分钟）
  SESSION_TIMEOUT: 30,
  
  // 警告时间（分钟），在超时前显示警告
  SESSION_WARNING_TIME: 5,
  
  // API重试次数
  API_RETRY_COUNT: 3,
  
  // API重试延迟（毫秒）
  API_RETRY_DELAY: 1000,
  
  // 是否启用XSS防护
  ENABLE_XSS_PROTECTION: true,
  
  // 是否启用CSRF保护
  ENABLE_CSRF_PROTECTION: true,
  
  // 允许的域名列表（用于URL验证）
  ALLOWED_ORIGINS: [
    window.location.origin,
    // 可以添加其他可信域名
  ],
};