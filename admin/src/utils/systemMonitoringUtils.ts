import { SystemHealthData, MetricThresholds, AlertConfig } from '../types/systemMonitoring';

/**
 * 系统监控工具函数
 */

// 格式化系统健康数据
export const formatSystemHealthData = (data: SystemHealthData) => {
  return {
    ...data,
    cpuUsage: parseFloat(data.cpuUsage.toFixed(2)),
    memoryUsage: parseFloat(data.memoryUsage.toFixed(2)),
    diskUsage: parseFloat(data.diskUsage.toFixed(2)),
    responseTime: parseFloat(data.responseTime.toFixed(2)),
    uptime: formatUptime(data.uptime),
    lastChecked: new Date(data.lastChecked).toLocaleString(),
  };
};

// 格式化运行时间
export const formatUptime = (seconds: number): string => {
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  
  if (days > 0) {
    return `${days}天 ${hours}小时 ${minutes}分钟`;
  } else if (hours > 0) {
    return `${hours}小时 ${minutes}分钟`;
  } else {
    return `${minutes}分钟`;
  }
};

// 检查指标是否超出阈值
export const checkMetricThreshold = (
  value: number, 
  metric: keyof MetricThresholds, 
  thresholds: MetricThresholds
): { status: 'normal' | 'warning' | 'critical'; message: string } => {
  const threshold = thresholds[metric];
  
  if (value >= threshold.critical) {
    return { 
      status: 'critical', 
      message: `严重: ${metric} 使用率 ${value}% 超过临界阈值 ${threshold.critical}%` 
    };
  } else if (value >= threshold.warning) {
    return { 
      status: 'warning', 
      message: `警告: ${metric} 使用率 ${value}% 超过警告阈值 ${threshold.warning}%` 
    };
  } else {
    return { 
      status: 'normal', 
      message: `${metric} 使用率正常 (${value}%)` 
    };
  }
};

// 生成系统健康状态摘要
export const generateHealthSummary = (data: SystemHealthData, thresholds: MetricThresholds) => {
  const cpuStatus = checkMetricThreshold(data.cpuUsage, 'cpu', thresholds);
  const memoryStatus = checkMetricThreshold(data.memoryUsage, 'memory', thresholds);
  const diskStatus = checkMetricThreshold(data.diskUsage, 'disk', thresholds);
  const responseStatus = checkMetricThreshold(data.responseTime, 'responseTime', thresholds);
  
  const statuses = [cpuStatus, memoryStatus, diskStatus, responseStatus];
  const criticalCount = statuses.filter(s => s.status === 'critical').length;
  const warningCount = statuses.filter(s => s.status === 'warning').length;
  
  let overallStatus: 'healthy' | 'degraded' | 'critical' = 'healthy';
  let summaryMessage = '系统运行正常';
  
  if (criticalCount > 0) {
    overallStatus = 'critical';
    summaryMessage = `系统状态严重: ${criticalCount} 个关键指标异常`;
  } else if (warningCount > 0) {
    overallStatus = 'degraded';
    summaryMessage = `系统状态降级: ${warningCount} 个指标需要关注`;
  }
  
  return {
    overallStatus,
    summaryMessage,
    details: statuses
  };
};

// 计算趋势数据
export const calculateTrend = (current: number, previous: number): { trend: 'up' | 'down' | 'stable'; change: number } => {
  const change = current - previous;
  const percentageChange = Math.abs(change / previous) * 100;
  
  if (percentageChange < 1) {
    return { trend: 'stable', change };
  } else if (change > 0) {
    return { trend: 'up', change };
  } else {
    return { trend: 'down', change };
  }
};

// 生成告警消息
export const generateAlertMessage = (config: AlertConfig, metric: string, value: number, threshold: number) => {
  return config.messageTemplate
    .replace('{metric}', metric)
    .replace('{value}', value.toString())
    .replace('{threshold}', threshold.toString())
    .replace('{severity}', config.severity);
};

// 过滤历史数据点
export const filterHistoricalData = (data: any[], timeRange: '1h' | '6h' | '24h' | '7d') => {
  const now = Date.now();
  let cutoffTime: number;
  
  switch (timeRange) {
    case '1h':
      cutoffTime = now - (60 * 60 * 1000);
      break;
    case '6h':
      cutoffTime = now - (6 * 60 * 60 * 1000);
      break;
    case '24h':
      cutoffTime = now - (24 * 60 * 60 * 1000);
      break;
    case '7d':
      cutoffTime = now - (7 * 24 * 60 * 60 * 1000);
      break;
    default:
      cutoffTime = now - (24 * 60 * 60 * 1000);
  }
  
  return data.filter(point => new Date(point.timestamp).getTime() >= cutoffTime);
};

// 聚合数据点以减少图表复杂度
export const aggregateDataPoints = (data: any[], maxPoints: number = 100) => {
  if (data.length <= maxPoints) {
    return data;
  }
  
  const interval = Math.ceil(data.length / maxPoints);
  const aggregated: any[] = [];
  
  for (let i = 0; i < data.length; i += interval) {
    const slice = data.slice(i, i + interval);
    const avgValue = slice.reduce((sum, point) => sum + point.value, 0) / slice.length;
    aggregated.push({
      timestamp: slice[Math.floor(slice.length / 2)].timestamp,
      value: avgValue
    });
  }
  
  return aggregated;
};

// 验证告警配置
export const validateAlertConfig = (config: AlertConfig): { valid: boolean; errors: string[] } => {
  const errors: string[] = [];
  
  if (!config.metric || config.metric.trim() === '') {
    errors.push('指标名称不能为空');
  }
  
  if (config.threshold <= 0) {
    errors.push('阈值必须大于0');
  }
  
  if (!['low', 'medium', 'high', 'critical'].includes(config.severity)) {
    errors.push('严重程度必须是 low, medium, high 或 critical');
  }
  
  if (!config.messageTemplate || config.messageTemplate.trim() === '') {
    errors.push('消息模板不能为空');
  }
  
  if (config.channels.length === 0) {
    errors.push('至少需要选择一个通知渠道');
  }
  
  return {
    valid: errors.length === 0,
    errors
  };
};

// 格式化通知渠道
export const formatNotificationChannels = (channels: string[]) => {
  const channelMap: Record<string, string> = {
    'email': '电子邮件',
    'sms': '短信',
    'webhook': 'Webhook',
    'slack': 'Slack',
    'dingtalk': '钉钉',
    'system': '系统通知'
  };
  
  return channels.map(channel => channelMap[channel] || channel).join(', ');
};

// 导出所有工具函数
export default {
  formatSystemHealthData,
  formatUptime,
  checkMetricThreshold,
  generateHealthSummary,
  calculateTrend,
  generateAlertMessage,
  filterHistoricalData,
  aggregateDataPoints,
  validateAlertConfig,
  formatNotificationChannels
};