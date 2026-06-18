import { MaintenanceTask, MaintenanceSchedule, SystemAlert } from '../types/apiManagement';

/**
 * Service for handling maintenance tasks and scheduling
 */
class MaintenanceService {
  private static readonly API_BASE = '/api/v1';
  
  /**
   * Get all maintenance tasks
   */
  static async getMaintenanceTasks(): Promise<MaintenanceTask[]> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/tasks/`);
      if (!response.ok) {
        throw new Error(`Failed to fetch maintenance tasks: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching maintenance tasks:', error);
      throw error;
    }
  }
  
  /**
   * Create a new maintenance task
   */
  static async createMaintenanceTask(task: Omit<MaintenanceTask, 'id' | 'created_at' | 'updated_at'>): Promise<MaintenanceTask> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/tasks/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(task),
      });
      
      if (!response.ok) {
        throw new Error(`Failed to create maintenance task: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error creating maintenance task:', error);
      throw error;
    }
  }
  
  /**
   * Update an existing maintenance task
   */
  static async updateMaintenanceTask(id: string, task: Partial<MaintenanceTask>): Promise<MaintenanceTask> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/tasks/${id}/`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(task),
      });
      
      if (!response.ok) {
        throw new Error(`Failed to update maintenance task: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error updating maintenance task:', error);
      throw error;
    }
  }
  
  /**
   * Delete a maintenance task
   */
  static async deleteMaintenanceTask(id: string): Promise<void> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/tasks/${id}/`, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        throw new Error(`Failed to delete maintenance task: ${response.status}`);
      }
    } catch (error) {
      console.error('Error deleting maintenance task:', error);
      throw error;
    }
  }
  
  /**
   * Get maintenance schedules
   */
  static async getMaintenanceSchedules(): Promise<MaintenanceSchedule[]> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/schedules/`);
      if (!response.ok) {
        throw new Error(`Failed to fetch maintenance schedules: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching maintenance schedules:', error);
      throw error;
    }
  }
  
  /**
   * Create a new maintenance schedule
   */
  static async createMaintenanceSchedule(schedule: Omit<MaintenanceSchedule, 'id' | 'created_at' | 'updated_at'>): Promise<MaintenanceSchedule> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/schedules/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(schedule),
      });
      
      if (!response.ok) {
        throw new Error(`Failed to create maintenance schedule: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error creating maintenance schedule:', error);
      throw error;
    }
  }
  
  /**
   * Update an existing maintenance schedule
   */
  static async updateMaintenanceSchedule(id: string, schedule: Partial<MaintenanceSchedule>): Promise<MaintenanceSchedule> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/schedules/${id}/`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(schedule),
      });
      
      if (!response.ok) {
        throw new Error(`Failed to update maintenance schedule: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error updating maintenance schedule:', error);
      throw error;
    }
  }
  
  /**
   * Execute a maintenance task immediately
   */
  static async executeMaintenanceTask(id: string): Promise<{ success: boolean; message: string }> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/tasks/${id}/execute/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      if (!response.ok) {
        throw new Error(`Failed to execute maintenance task: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error executing maintenance task:', error);
      throw error;
    }
  }
  
  /**
   * Get system alerts
   */
  static async getSystemAlerts(): Promise<SystemAlert[]> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/alerts/`);
      if (!response.ok) {
        throw new Error(`Failed to fetch system alerts: ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      console.error('Error fetching system alerts:', error);
      throw error;
    }
  }
  
  /**
   * Acknowledge a system alert
   */
  static async acknowledgeAlert(id: string): Promise<SystemAlert> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/alerts/${id}/acknowledge/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      if (!response.ok) {
        throw new Error(`Failed to acknowledge alert: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error acknowledging alert:', error);
      throw error;
    }
  }
  
  /**
   * Configure alert settings
   */
  static async configureAlertSettings(settings: any): Promise<any> {
    try {
      const response = await fetch(`${this.API_BASE}/maintenance/alerts/settings/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(settings),
      });
      
      if (!response.ok) {
        throw new Error(`Failed to configure alert settings: ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('Error configuring alert settings:', error);
      throw error;
    }
  }
}

export default MaintenanceService;