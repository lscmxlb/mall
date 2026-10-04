/**
 * 认证调试工具
 * 用于诊断和调试前端-后端认证问题
 */

// 启用详细日志
const DEBUG_AUTH = true;

// 认证调试日志函数
export const authDebugLog = (message: string, data?: any): void => {
  if (DEBUG_AUTH) {
    console.log(`[AUTH DEBUG] ${message}`, data ? data : '');
  }
};

// 检查认证状态
export const checkAuthStatus = async (): Promise<void> => {
  authDebugLog('检查认证状态开始');
  
  // 检查sessionid cookie
  const sessionId = document.cookie.split(';').find(cookie => 
    cookie.trim().startsWith('sessionid=')
  );
  authDebugLog('Session ID Cookie:', sessionId ? '存在' : '不存在');
  
  // 检查CSRF token
  const csrfToken = document.querySelector('meta[name=csrf-token]');
  authDebugLog('CSRF Token Meta:', csrfToken ? '存在' : '不存在');
  
  if (csrfToken) {
    authDebugLog('CSRF Token Value:', (csrfToken as HTMLMetaElement).content);
  }
  
  // 检查用户信息
  const userInfo = localStorage.getItem('user_info');
  authDebugLog('User Info in localStorage:', userInfo ? '存在' : '不存在');
  
  // 尝试获取当前用户信息（测试API连接）
  try {
    const response = await fetch('/api/users/current/', {
      method: 'GET',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(() => {
          const csrfMeta = document.querySelector('meta[name=csrf-token]');
          if (csrfMeta) {
            return { 'X-CSRFToken': (csrfMeta as HTMLMetaElement).content };
          }
          return {};
        })()
      }
    });
    
    authDebugLog('Current User API Response Status:', response.status);
    
    if (response.ok) {
      const userData = await response.json();
      authDebugLog('Current User Data:', userData);
    } else {
      authDebugLog('Current User API Error:', await response.text());
    }
  } catch (error) {
    authDebugLog('Current User API Exception:', error);
  }
  
  authDebugLog('认证状态检查完成');
};

// 监控认证相关事件
export const monitorAuthEvents = (): void => {
  // 监控cookie变化（简化版本）
  let lastCookieCheck = document.cookie;
  
  setInterval(() => {
    if (document.cookie !== lastCookieCheck) {
      authDebugLog('Cookie发生变化，重新检查认证状态');
      checkAuthStatus();
      lastCookieCheck = document.cookie;
    }
  }, 1000);
  
  // 监控localStorage变化
  window.addEventListener('storage', (event) => {
    if (event.key === 'user_info' || event.key === 'user_role' || event.key === 'user_permissions') {
      authDebugLog('LocalStorage认证数据发生变化:', event);
    }
  });
  
  authDebugLog('认证事件监控已启动');
};