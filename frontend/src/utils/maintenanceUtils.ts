import { MaintenanceTask, MaintenanceSchedule, MaintenanceStatus } from '../types/maintenance';
import dayjs from 'dayjs';
import duration from 'dayjs/plugin/duration';
import relativeTime from 'dayjs/plugin/relativeTime';

dayjs.extend(duration);
dayjs.extend(relativeTime);

/**
 * 格式化维护任务状态
 */
export const formatMaintenanceStatus = (status: MaintenanceStatus): string => {
  const statusMap: Record<MaintenanceStatus, string> = {
    pending: '待处理',
    approved: '已批准',
    in_progress: '进行中',
    completed: '已完成',
    cancelled: '已取消',
    failed: '失败'
  };
  return statusMap[status] || status;
};

/**
 * 计算维护任务的预计完成时间
 */
export const calculateEstimatedCompletion = (task: MaintenanceTask): string | null => {
  if (!task.scheduled_time) return null;
  
  const scheduledTime = dayjs(task.scheduled_time);
  const durationMinutes = task.estimated_duration || 60; // 默认60分钟
  
  return scheduledTime.add(durationMinutes, 'minute').format('YYYY-MM-DD HH:mm');
};

/**
 * 检查维护任务是否即将开始
 */
export const isMaintenanceUpcoming = (task: MaintenanceTask, minutesThreshold = 30): boolean => {
  if (!task.scheduled_time || task.status !== 'approved') return false;
  
  const now = dayjs();
  const scheduledTime = dayjs(task.scheduled_time);
  const diffMinutes = scheduledTime.diff(now, 'minute');
  
  return diffMinutes > 0 && diffMinutes <= minutesThreshold;
};

/**
 * 检查维护任务是否正在进行
 */
export const isMaintenanceInProgress = (task: MaintenanceTask): boolean => {
  if (task.status !== 'in_progress') return false;
  
  const now = dayjs();
  const startTime = dayjs(task.start_time || task.scheduled_time);
  const durationMinutes = task.estimated_duration || 60;
  const endTime = startTime.add(durationMinutes, 'minute');
  
  return now.isAfter(startTime) && now.isBefore(endTime);
};

/**
 * 获取维护任务的进度百分比
 */
export const getMaintenanceProgress = (task: MaintenanceTask): number => {
  if (task.status === 'completed') return 100;
  if (task.status === 'pending' || task.status === 'approved') return 0;
  if (task.status === 'cancelled' || task.status === 'failed') return 0;
  
  if (!task.start_time) return 0;
  
  const now = dayjs();
  const startTime = dayjs(task.start_time);
  const durationMinutes = task.estimated_duration || 60;
  const endTime = startTime.add(durationMinutes, 'minute');
  
  if (now.isBefore(startTime)) return 0;
  if (now.isAfter(endTime)) return 100;
  
  const elapsedMinutes = now.diff(startTime, 'minute');
  return Math.min(100, Math.max(0, (elapsedMinutes / durationMinutes) * 100));
};

/**
 * 生成维护计划的描述
 */
export const generateScheduleDescription = (schedule: MaintenanceSchedule): string => {
  if (schedule.type === 'one_time') {
    return `一次性任务: ${dayjs(schedule.execution_time).format('YYYY-MM-DD HH:mm')}`;
  }
  
  if (schedule.type === 'daily') {
    return `每日任务: ${schedule.time} 执行`;
  }
  
  if (schedule.type === 'weekly') {
    const days = Array.isArray(schedule.days) ? schedule.days.join(', ') : '';
    return `每周任务: ${days} ${schedule.time} 执行`;
  }
  
  if (schedule.type === 'monthly') {
    return `每月任务: 每月${schedule.day}日 ${schedule.time} 执行`;
  }
  
  if (schedule.type === 'cron') {
    return `Cron任务: ${schedule.cron_expression}`;
  }
  
  return '未知计划类型';
};

/**
 * 验证维护计划配置
 */
export const validateMaintenanceSchedule = (schedule: MaintenanceSchedule): { valid: boolean; errors: string[] } => {
  const errors: string[] = [];
  
  if (!schedule.type) {
    errors.push('必须指定计划类型');
  }
  
  switch (schedule.type) {
    case 'one_time':
      if (!schedule.execution_time) {
        errors.push('一次性任务必须指定执行时间');
      }
      break;
    case 'daily':
      if (!schedule.time) {
        errors.push('每日任务必须指定执行时间');
      }
      break;
    case 'weekly':
      if (!schedule.days || schedule.days.length === 0) {
        errors.push('每周任务必须指定执行的星期几');
      }
      if (!schedule.time) {
        errors.push('每周任务必须指定执行时间');
      }
      break;
    case 'monthly':
      if (!schedule.day || schedule.day < 1 || schedule.day > 31) {
        errors.push('每月任务必须指定有效的日期(1-31)');
      }
      if (!schedule.time) {
        errors.push('每月任务必须指定执行时间');
      }
      break;
    case 'cron':
      if (!schedule.cron_expression) {
        errors.push('Cron任务必须指定Cron表达式');
      }
      break;
    default:
      errors.push('未知的计划类型');
  }
  
  return { valid: errors.length === 0, errors };
};

/**
 * 将维护任务转换为显示格式
 */
export const formatMaintenanceTaskForDisplay = (task: MaintenanceTask) => {
  return {
    ...task,
    status_display: formatMaintenanceStatus(task.status),
    estimated_completion: calculateEstimatedCompletion(task),
    is_upcoming: isMaintenanceUpcoming(task),
    is_in_progress: isMaintenanceInProgress(task),
    progress: getMaintenanceProgress(task)
  };
};

/**
 * 过滤维护任务
 */
export const filterMaintenanceTasks = (
  tasks: MaintenanceTask[],
  filters: {
    status?: MaintenanceStatus[];
    priority?: string[];
    category?: string[];
    dateRange?: { start: string; end: string };
  }
) => {
  return tasks.filter(task => {
    // 状态过滤
    if (filters.status && filters.status.length > 0 && !filters.status.includes(task.status)) {
      return false;
    }
    
    // 优先级过滤
    if (filters.priority && filters.priority.length > 0 && !filters.priority.includes(task.priority)) {
      return false;
    }
    
    // 类别过滤
    if (filters.category && filters.category.length > 0 && !filters.category.includes(task.category)) {
      return false;
    }
    
    // 日期范围过滤
    if (filters.dateRange && task.scheduled_time) {
      const taskDate = dayjs(task.scheduled_time);
      const startDate = dayjs(filters.dateRange.start);
      const endDate = dayjs(filters.dateRange.end);
      
      if (taskDate.isBefore(startDate) || taskDate.isAfter(endDate)) {
        return false;
      }
    }
    
    return true;
  });
};

/**
 * 排序维护任务
 */
export const sortMaintenanceTasks = (
  tasks: MaintenanceTask[],
  sortBy: 'scheduled_time' | 'priority' | 'status' | 'created_at',
  sortOrder: 'asc' | 'desc' = 'desc'
) => {
  return [...tasks].sort((a, b) => {
    let comparison = 0;
    
    switch (sortBy) {
      case 'scheduled_time':
        comparison = dayjs(a.scheduled_time).diff(dayjs(b.scheduled_time));
        break;
      case 'priority':
        const priorityOrder: Record<string, number> = { high: 3, medium: 2, low: 1 };
        comparison = (priorityOrder[a.priority] || 0) - (priorityOrder[b.priority] || 0);
        break;
      case 'status':
        comparison = a.status.localeCompare(b.status);
        break;
      case 'created_at':
        comparison = dayjs(a.created_at).diff(dayjs(b.created_at));
        break;
      default:
        comparison = 0;
    }
    
    return sortOrder === 'desc' ? -comparison : comparison;
  });
};

export default {
  formatMaintenanceStatus,
  calculateEstimatedCompletion,
  isMaintenanceUpcoming,
  isMaintenanceInProgress,
  getMaintenanceProgress,
  generateScheduleDescription,
  validateMaintenanceSchedule,
  formatMaintenanceTaskForDisplay,
  filterMaintenanceTasks,
  sortMaintenanceTasks
};