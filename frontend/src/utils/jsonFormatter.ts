export const formatJson = (data: any, indent = 2): string => {
  if (!data) return '无数据';
  
  try {
    // Handle different data types
    if (typeof data === 'string') {
      try {
        // Try to parse as JSON first
        const parsed = JSON.parse(data);
        return JSON.stringify(parsed, null, indent);
      } catch (e) {
        // If not valid JSON, return as is
        return data;
      }
    }
    
    // For objects and arrays
    return JSON.stringify(data, null, indent);
  } catch (error) {
    console.error('JSON格式化失败:', error);
    return String(data);
  }
};

export const getActionTypeLabel = (action: string): string => {
  const map: Record<string, string> = {
    'CREATE': '创建',
    'UPDATE': '更新',
    'DELETE': '删除',
    'LOGIN': '登录',
    'LOGOUT': '登出',
  };
  return map[action] || action;
};

export const getCategoryLabel = (category: string): string => {
  const map: Record<string, string> = {
    'login': '登录认证',
    'data_op': '数据操作',
    'system': '系统操作',
  };
  return map[category] || category;
};

export const getLevelLabel = (level: string): string => {
  const map: Record<string, string> = {
    'INFO': '信息',
    'WARNING': '警告',
    'AUDIT': '审计',
  };
  return map[level] || level;
};