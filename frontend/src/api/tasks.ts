import type { DisplaySettings } from "../utils/displayTime";
import client, { BASE_URL } from "./client";

export type TaskStatus = "Pending" | "In Progress" | "Done" | "Missed";

export interface Task {
  id: string;
  task_name: string;
  description?: string;
  status: TaskStatus;
  start_time: string | null;
  original_deadline: string | null;
  completed_late: boolean | null;
  version: number;
  expected_end_time: string;
  actual_end_time?: string;
  has_attachment: boolean;
  total_time_taken_seconds?: number;
  created_at: string;
  updated_at: string;
}

export interface PaginatedTasks {
  tasks: Task[];
  total_count: number;
  page: number;
  limit: number;
}

export interface DashboardStats {
  counts: Record<TaskStatus, number>;
  total: number;
}

export const getTasks = (
  status?: TaskStatus,
  search?: string,
  page = 1,
  limit = 10,
  sortBy = "created_at",
  sortOrder = "desc"
): Promise<PaginatedTasks> => {
  const params = new URLSearchParams();
  if (status) params.append("status", status);
  if (search) params.append("search", search);
  params.append("page", String(page));
  params.append("limit", String(limit));
  params.append("sort_by", sortBy);
  params.append("sort_order", sortOrder);

  return client.get<PaginatedTasks>(`/tasks/?${params.toString()}`);
};

export const createTask = (formData: FormData): Promise<Task> => {
  return client.post<Task>("/tasks/", formData);
};

export const updateTask = (taskId: string, formData: FormData): Promise<Task> => {
  return client.put<Task>(`/tasks/${taskId}`, formData);
};

export const deleteTask = (taskId: string): Promise<{ message: string }> => {
  return client.delete<{ message: string }>(`/tasks/${taskId}`);
};

export const getStats = (): Promise<DashboardStats> => {
  return client.get<DashboardStats>("/tasks/stats");
};

export const downloadExport = async (
  type: "pdf" | "excel",
  display: DisplaySettings
): Promise<void> => {
  const params = new URLSearchParams({
    time_zone: display.timeZone,
    date_format: display.dateFormat,
    time_format: display.timeFormat,
  });
  const blob = await client.download(`/tasks/export/${type}?${params}`);
  const downloadUrl = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = downloadUrl;
  a.download = `todosphere_tasks_${new Date().toISOString().slice(0, 10)}.${type === "excel" ? "xlsx" : "pdf"}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(downloadUrl);
};

export const getAttachment = (taskId: string) => client.download(`/tasks/${taskId}/attachment`);

export const inlineAttachmentUrl = (taskId: string) =>
  `${BASE_URL}/tasks/${encodeURIComponent(taskId)}/attachment?inline=true`;

export const removeAttachment = (taskId: string) =>
  client.delete<void>(`/tasks/${taskId}/attachment`);
