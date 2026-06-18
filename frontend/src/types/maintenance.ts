export interface MaintenanceTask {
  id: string;
  title: string;
  description: string;
  status: 'pending' | 'in_progress' | 'completed' | 'cancelled';
  priority: 'low' | 'medium' | 'high' | 'critical';
  scheduledTime: string;
  startTime?: string;
  endTime?: string;
  duration?: number;
  assignedTo?: string[];
  category: 'system' | 'database' | 'security' | 'performance' | 'other';
  recurrence?: {
    frequency: 'daily' | 'weekly' | 'monthly' | 'yearly';
    interval: number;
    endDate?: string;
  };
  dependencies?: string[];
  approvalStatus?: 'pending' | 'approved' | 'rejected';
  approvalComments?: string;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

export interface MaintenanceSchedule {
  id: string;
  name: string;
  description: string;
  tasks: MaintenanceTask[];
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
  createdBy: string;
}

export interface MaintenanceLog {
  id: string;
  taskId: string;
  action: 'created' | 'started' | 'completed' | 'cancelled' | 'updated';
  timestamp: string;
  performedBy: string;
  details: string;
  statusBefore?: string;
  statusAfter?: string;
}

export interface MaintenanceNotification {
  id: string;
  taskId: string;
  type: 'scheduled' | 'started' | 'completed' | 'failed' | 'reminder';
  recipients: string[];
  message: string;
  sentAt: string;
  readBy: string[];
  priority: 'low' | 'medium' | 'high';
}

export interface MaintenanceMetrics {
  totalTasks: number;
  completedTasks: number;
  pendingTasks: number;
  averageCompletionTime: number;
  tasksByCategory: Record<string, number>;
  tasksByPriority: Record<string, number>;
  tasksByStatus: Record<string, number>;
  scheduledTasks: number;
  recurringTasks: number;
}