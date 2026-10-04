import { apiClient } from './apiClient';

export interface ScheduledTask {
  id: string;
  name: string;
  description: string;
  status: 'active' | 'inactive' | 'failed' | 'completed';
  cron_expression: string;
  last_run: string | null;
  next_run: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface TaskExecutionLog {
  id: string;
  task_id: string;
  task_name: string;
  status: 'started' | 'success' | 'failed' | 'timeout';
  start_time: string;
  end_time: string | null;
  duration_seconds: number | null;
  output: string;
  error_message: string;
}

export interface WorkerStatus {
  id: string;
  hostname: string;
  status: 'online' | 'offline' | 'busy' | 'idle';
  active_tasks: number;
  total_tasks: number;
  last_heartbeat: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

// 定时任务相关API
export const getScheduledTasks = async (
  page: number = 1,
  pageSize: number = 10,
  search?: string,
  status?: string
): Promise<PaginatedResponse<ScheduledTask>> => {
  const params: Record<string, string> = {
    page: page.toString(),
    page_size: pageSize.toString(),
  };

  if (search) params.search = search;
  if (status) params.status = status;

  const response = await apiClient.get('/tools/tasks/', params);
  return response.data;
};

export const createScheduledTask = async (data: Partial<ScheduledTask>): Promise<ScheduledTask> => {
  const response = await apiClient.post('/tools/tasks/create/', data);
  return response.data;
};

export const updateScheduledTask = async (id: string, data: Partial<ScheduledTask>): Promise<ScheduledTask> => {
  const response = await apiClient.put(`/tools/tasks/${id}/`, data);
  return response.data;
};

export const deleteScheduledTask = async (id: string): Promise<void> => {
  await apiClient.delete(`/tools/tasks/${id}/`);
};

export const runScheduledTask = async (id: string): Promise<void> => {
  await apiClient.post(`/tools/tasks/${id}/run/`);
};

export const toggleTaskStatus = async (id: string): Promise<void> => {
  await apiClient.post(`/tools/tasks/${id}/toggle/`);
};

// 任务执行日志相关API
export const getTaskExecutionLogs = async (
  page: number = 1,
  pageSize: number = 10,
  taskId?: string,
  status?: string,
  startDate?: string,
  endDate?: string
): Promise<PaginatedResponse<TaskExecutionLog>> => {
  const params: Record<string, string> = {
    page: page.toString(),
    page_size: pageSize.toString(),
  };

  if (taskId) params.task_id = taskId;
  if (status) params.status = status;
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;

  const response = await apiClient.get('/tools/task-logs/', params);
  return response.data;
};

export const getTaskExecutionLogDetail = async (id: string): Promise<TaskExecutionLog> => {
  const response = await apiClient.get(`/tools/task-logs/${id}/`);
  return response.data;
};

// Worker状态相关API
export const getWorkerStatus = async (): Promise<WorkerStatus[]> => {
  const response = await apiClient.get('/tools/workers/');
  return response.data?.results ?? response.data ?? [];
};

// 获取任务执行历史记录（按任务分组）
export const getTaskExecutionHistory = async (
  taskId: string,
  page: number = 1,
  pageSize: number = 10
): Promise<PaginatedResponse<TaskExecutionLog>> => {
  const params = {
    page: page.toString(),
    page_size: pageSize.toString(),
  };

  const response = await apiClient.get(`/tools/tasks/${taskId}/execution-history/`, params);
  return response.data;
};
