import { api } from './api';

export interface ApprovalProcess {
  id: string;
  name: string;
  description: string;
  type: string;
  steps: number;
  is_active: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ApprovalRecord {
  id: string;
  flow_id: string;
  content_type: string;
  object_id: string;
  status: 'pending' | 'approved' | 'rejected' | 'cancelled' | 'expired';
  current_node: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
  approved_at: string | null;
  rejected_at: string | null;
  cancelled_at: string | null;
  expired_at: string | null;
}

export interface ApprovalLog {
  id: string;
  record_id: string;
  user_id: string;
  action: 'approve' | 'reject' | 'comment' | 'assign' | 'reassign' | 'timeout';
  comment: string;
  changes: Record<string, any> | null;
  created_at: string;
}

export interface ApprovalAssignment {
  id: string;
  record_id: string;
  node_id: string;
  assigned_to: string;
  assigned_at: string;
  completed_at: string | null;
  status: 'pending' | 'completed' | 'rejected';
}

export interface ApprovalNode {
  id: string;
  flow_id: string;
  name: string;
  order: number;
  node_type: 'user' | 'role' | 'auto' | 'conditional';
  user_id: string | null;
  role_id: string | null;
  required: boolean;
  timeout_days: number;
  comments_required: boolean;
  created_at: string;
  updated_at: string;
}

// 审批流程相关API
export const getApprovalProcesses = async (): Promise<ApprovalProcess[]> => {
  const response = await api.get('/api/workflow/processes/');
  return response.data;
};

export const createApprovalProcess = async (data: Partial<ApprovalProcess>): Promise<ApprovalProcess> => {
  const response = await api.post('/api/workflow/processes/', data);
  return response.data;
};

export const updateApprovalProcess = async (id: string, data: Partial<ApprovalProcess>): Promise<ApprovalProcess> => {
  const response = await api.put(`/api/workflow/processes/${id}/`, data);
  return response.data;
};

export const deleteApprovalProcess = async (id: string): Promise<void> => {
  await api.delete(`/api/workflow/processes/${id}/`);
};

// 审批节点相关API
export const getApprovalNodes = async (flowId: string): Promise<ApprovalNode[]> => {
  const response = await api.get(`/api/workflow/processes/${flowId}/nodes/`);
  return response.data;
};

export const createApprovalNode = async (flowId: string, data: Partial<ApprovalNode>): Promise<ApprovalNode> => {
  const response = await api.post(`/api/workflow/processes/${flowId}/nodes/`, data);
  return response.data;
};

export const updateApprovalNode = async (id: string, data: Partial<ApprovalNode>): Promise<ApprovalNode> => {
  const response = await api.put(`/api/workflow/nodes/${id}/`, data);
  return response.data;
};

export const deleteApprovalNode = async (id: string): Promise<void> => {
  await api.delete(`/api/workflow/nodes/${id}/`);
};

// 审批记录相关API
export const getApprovalRecords = async (params?: Record<string, any>): Promise<ApprovalRecord[]> => {
  const response = await api.get('/api/workflow/records/', { params });
  return response.data;
};

export const submitForApproval = async (content_type_id: number, object_id: number): Promise<ApprovalRecord> => {
  const response = await api.post(`/api/workflow/submit/${content_type_id}/${object_id}/`);
  return response.data;
};

export const approveRequest = async (record_id: string, comment?: string): Promise<ApprovalRecord> => {
  const response = await api.post(`/api/workflow/approve/${record_id}/`, { comment });
  return response.data;
};

export const rejectRequest = async (record_id: string, comment?: string): Promise<ApprovalRecord> => {
  const response = await api.post(`/api/workflow/reject/${record_id}/`, { comment });
  return response.data;
};

// 审批日志相关API
export const getApprovalLogs = async (record_id: string): Promise<ApprovalLog[]> => {
  const response = await api.get(`/api/workflow/records/${record_id}/logs/`);
  return response.data;
};

// 审批任务分配相关API
export const getApprovalAssignments = async (record_id: string): Promise<ApprovalAssignment[]> => {
  const response = await api.get(`/api/workflow/records/${record_id}/assignments/`);
  return response.data;
};

export const createApprovalAssignment = async (recordId: string, data: Partial<ApprovalAssignment>): Promise<ApprovalAssignment> => {
  const response = await api.post(`/api/workflow/records/${recordId}/assignments/`, data);
  return response.data;
};

export const deleteApprovalAssignment = async (id: string): Promise<void> => {
  await api.delete(`/api/workflow/assignments/${id}/`);
};