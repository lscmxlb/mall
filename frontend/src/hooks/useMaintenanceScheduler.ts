import { useState, useEffect, useCallback } from 'react';
import { 
  MaintenanceTask, 
  MaintenanceSchedule, 
  MaintenanceStatus,
  MaintenancePriority,
  MaintenanceCategory,
  MaintenanceNotificationConfig
} from '../types/maintenance';
import { 
  fetchMaintenanceTasks,
  createMaintenanceTask,
  updateMaintenanceTask,
  deleteMaintenanceTask,
  scheduleMaintenanceTask,
  approveMaintenanceTask,
  executeMaintenanceTask,
  cancelMaintenanceTask,
  getMaintenanceHistory,
  getMaintenanceStatistics,
  configureMaintenanceNotifications
} from '../services/maintenanceService';
import { MAINTENANCE_STATUSES, MAINTENANCE_PRIORITIES, MAINTENANCE_CATEGORIES } from '../constants/maintenanceConstants';

/**
 * Custom hook for managing maintenance tasks and scheduling
 * Provides all CRUD operations and workflow management for maintenance tasks
 */
export const useMaintenanceScheduler = () => {
  // State for maintenance tasks
  const [tasks, setTasks] = useState<MaintenanceTask[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  
  // State for schedules
  const [schedules, setSchedules] = useState<MaintenanceSchedule[]>([]);
  
  // State for notifications
  const [notificationConfig, setNotificationConfig] = useState<MaintenanceNotificationConfig>({
    enabled: true,
    channels: ['email', 'system'],
    thresholds: {
      highPriority: true,
      mediumPriority: true,
      lowPriority: false,
      approachingDeadline: true,
      taskCompleted: true,
      taskFailed: true
    }
  });
  
  // State for statistics
  const [statistics, setStatistics] = useState<any>(null);
  
  // Fetch all maintenance tasks
  const loadMaintenanceTasks = useCallback(async () => {
    try {
      setLoading(true);
      const fetchedTasks = await fetchMaintenanceTasks();
      setTasks(fetchedTasks);
      setError(null);
    } catch (err) {
      setError('Failed to load maintenance tasks');
      console.error('Error loading maintenance tasks:', err);
    } finally {
      setLoading(false);
    }
  }, []);
  
  // Fetch maintenance schedules
  const loadMaintenanceSchedules = useCallback(async () => {
    try {
      const fetchedSchedules = await getMaintenanceHistory();
      setSchedules(Array.isArray(fetchedSchedules) ? fetchedSchedules : []);
    } catch (err) {
      console.error('Error loading maintenance schedules:', err);
    }
  }, []);
  
  // Load maintenance statistics
  const loadMaintenanceStatistics = useCallback(async () => {
    try {
      const stats = await getMaintenanceStatistics();
      setStatistics(stats);
    } catch (err) {
      console.error('Error loading maintenance statistics:', err);
    }
  }, []);
  
  // Initialize the hook
  useEffect(() => {
    loadMaintenanceTasks();
    loadMaintenanceSchedules();
    loadMaintenanceStatistics();
    
    // Set up polling for real-time updates (every 30 seconds)
    const interval = setInterval(() => {
      loadMaintenanceTasks();
      loadMaintenanceSchedules();
    }, 30000);
    
    return () => clearInterval(interval);
  }, [loadMaintenanceTasks, loadMaintenanceSchedules]);
  
  // Create a new maintenance task
  const handleCreateTask = async (taskData: Omit<MaintenanceTask, 'id' | 'createdAt' | 'updatedAt'>) => {
    try {
      const newTask = await createMaintenanceTask(taskData);
      setTasks(prev => [...prev, newTask]);
      return newTask;
    } catch (err) {
      setError('Failed to create maintenance task');
      console.error('Error creating maintenance task:', err);
      throw err;
    }
  };
  
  // Update an existing maintenance task
  const handleUpdateTask = async (taskId: string, updates: Partial<MaintenanceTask>) => {
    try {
      const updatedTask = await updateMaintenanceTask(taskId, updates);
      setTasks(prev => prev.map(task => task.id === taskId ? updatedTask : task));
      return updatedTask;
    } catch (err) {
      setError('Failed to update maintenance task');
      console.error('Error updating maintenance task:', err);
      throw err;
    }
  };
  
  // Delete a maintenance task
  const handleDeleteTask = async (taskId: string) => {
    try {
      await deleteMaintenanceTask(taskId);
      setTasks(prev => prev.filter(task => task.id !== taskId));
    } catch (err) {
      setError('Failed to delete maintenance task');
      console.error('Error deleting maintenance task:', err);
      throw err;
    }
  };
  
  // Schedule a maintenance task
  const handleScheduleTask = async (taskId: string, scheduleData: Partial<MaintenanceSchedule>) => {
    try {
      const scheduledTask = await scheduleMaintenanceTask(taskId, scheduleData);
      // Update the task with the new schedule
      setTasks(prev => prev.map(task => 
        task.id === taskId ? { ...task, scheduledAt: scheduledTask.scheduledAt, status: 'scheduled' as MaintenanceStatus } : task
      ));
      return scheduledTask;
    } catch (err) {
      setError('Failed to schedule maintenance task');
      console.error('Error scheduling maintenance task:', err);
      throw err;
    }
  };
  
  // Approve a maintenance task (for approval workflow integration)
  const handleApproveTask = async (taskId: string, approverId: string, comments?: string) => {
    try {
      const approvedTask = await approveMaintenanceTask(taskId, approverId, comments);
      setTasks(prev => prev.map(task => task.id === taskId ? approvedTask : task));
      return approvedTask;
    } catch (err) {
      setError('Failed to approve maintenance task');
      console.error('Error approving maintenance task:', err);
      throw err;
    }
  };
  
  // Execute a maintenance task
  const handleExecuteTask = async (taskId: string, executorId: string) => {
    try {
      const executedTask = await executeMaintenanceTask(taskId, executorId);
      setTasks(prev => prev.map(task => task.id === taskId ? executedTask : task));
      return executedTask;
    } catch (err) {
      setError('Failed to execute maintenance task');
      console.error('Error executing maintenance task:', err);
      throw err;
    }
  };
  
  // Cancel a maintenance task
  const handleCancelTask = async (taskId: string, reason: string) => {
    try {
      const cancelledTask = await cancelMaintenanceTask(taskId, reason);
      setTasks(prev => prev.map(task => task.id === taskId ? cancelledTask : task));
      return cancelledTask;
    } catch (err) {
      setError('Failed to cancel maintenance task');
      console.error('Error cancelling maintenance task:', err);
      throw err;
    }
  };
  
  // Configure notification settings
  const handleConfigureNotifications = async (config: MaintenanceNotificationConfig) => {
    try {
      const updatedConfig = await configureMaintenanceNotifications(config);
      setNotificationConfig(updatedConfig);
      return updatedConfig;
    } catch (err) {
      setError('Failed to configure maintenance notifications');
      console.error('Error configuring maintenance notifications:', err);
      throw err;
    }
  };
  
  // Get tasks by status
  const getTasksByStatus = (status: MaintenanceStatus) => {
    return tasks.filter(task => task.status === status);
  };
  
  // Get tasks by priority
  const getTasksByPriority = (priority: MaintenancePriority) => {
    return tasks.filter(task => task.priority === priority);
  };
  
  // Get tasks by category
  const getTasksByCategory = (category: MaintenanceCategory) => {
    return tasks.filter(task => task.category === category);
  };
  
  // Get upcoming tasks (scheduled within next 7 days)
  const getUpcomingTasks = () => {
    const now = new Date();
    const sevenDaysFromNow = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000);
    return tasks.filter(task => 
      task.scheduledAt && 
      new Date(task.scheduledAt) >= now && 
      new Date(task.scheduledAt) <= sevenDaysFromNow
    );
  };
  
  // Get overdue tasks
  const getOverdueTasks = () => {
    const now = new Date();
    return tasks.filter(task => 
      task.scheduledAt && 
      new Date(task.scheduledAt) < now && 
      task.status !== 'completed' && 
      task.status !== 'cancelled'
    );
  };
  
  // Reset error state
  const clearError = () => {
    setError(null);
  };
  
  return {
    // State
    tasks,
    schedules,
    loading,
    error,
    notificationConfig,
    statistics,
    
    // Constants
    MAINTENANCE_STATUSES,
    MAINTENANCE_PRIORITIES,
    MAINTENANCE_CATEGORIES,
    
    // Actions
    loadMaintenanceTasks,
    loadMaintenanceSchedules,
    loadMaintenanceStatistics,
    handleCreateTask,
    handleUpdateTask,
    handleDeleteTask,
    handleScheduleTask,
    handleApproveTask,
    handleExecuteTask,
    handleCancelTask,
    handleConfigureNotifications,
    clearError,
    
    // Selectors
    getTasksByStatus,
    getTasksByPriority,
    getTasksByCategory,
    getUpcomingTasks,
    getOverdueTasks
  };
};