import React, { useEffect, useRef, useState } from "react";

import { X } from "lucide-react";

import { createTask, getAttachment, removeAttachment, updateTask } from "../api/tasks";
import type { Task, TaskStatus } from "../api/tasks";
import { deviceTimeZone, minimumDeadline, toLocalDateTimeInput } from "../utils/displayTime";

interface TaskModalProps {
  mode: "create" | "edit";
  activeTask: Task | null;
  formatDateTime: (value: string) => string;
  onClose: () => void;
  onSuccess: () => void;
}

const statusOptions: Record<TaskStatus, TaskStatus[]> = {
  Pending: ["Pending", "In Progress", "Done"],
  "In Progress": ["In Progress", "Done"],
  Missed: ["Missed", "In Progress", "Done"],
  Done: ["Done"],
};

export const TaskModal: React.FC<TaskModalProps> = ({
  mode,
  activeTask,
  formatDateTime,
  onClose,
  onSuccess,
}) => {
  const [formState, setFormState] = useState<{
    taskName: string;
    description: string;
    expectedEndTime: string;
    taskStatus: TaskStatus;
    formError: string | null;
    formSubmitting: boolean;
  }>(() => {
    let initialEndTime: string;
    if (activeTask) {
      initialEndTime = toLocalDateTimeInput(new Date(activeTask.expected_end_time));
    } else {
      const tomorrow = new Date();
      tomorrow.setDate(tomorrow.getDate() + 1);
      initialEndTime = toLocalDateTimeInput(tomorrow);
    }

    return {
      taskName: activeTask?.task_name || "",
      description: activeTask?.description || "",
      expectedEndTime: initialEndTime,
      taskStatus: activeTask?.status || "Pending",
      formError: null,
      formSubmitting: false,
    };
  });

  const {
    taskName,
    description,
    expectedEndTime,
    taskStatus: selectedStatus,
    formError,
    formSubmitting,
  } = formState;

  const [now, setNow] = useState(Date.now);
  const earliestDeadline = minimumDeadline(now);
  const originalDeadline = activeTask
    ? toLocalDateTimeInput(new Date(activeTask.expected_end_time))
    : null;
  const previousStatus =
    activeTask &&
    (activeTask.status === "Pending" || activeTask.status === "In Progress") &&
    Date.parse(activeTask.expected_end_time) <= now
      ? "Missed"
      : activeTask?.status;
  const taskStatus =
    previousStatus && !statusOptions[previousStatus].includes(selectedStatus)
      ? previousStatus
      : selectedStatus;
  const canEditDeadline = taskStatus !== "Done";
  const requiresDeadline =
    mode === "create" || (previousStatus === "Missed" && taskStatus === "In Progress");
  const previousDeadlineUnavailable =
    originalDeadline !== null && originalDeadline < earliestDeadline;
  const deadlineInput =
    previousDeadlineUnavailable && expectedEndTime === originalDeadline ? "" : expectedEndTime;
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [previewUrl, setPreviewUrl] = useState<string>();
  const [previewType, setPreviewType] = useState<string>();
  const [attachmentBusy, setAttachmentBusy] = useState(false);

  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 15_000);
    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    const opener = document.activeElement;
    dialog?.showModal();
    return () => {
      dialog?.close();
      if (opener instanceof HTMLElement) opener.focus();
    };
  }, []);

  useEffect(
    () => () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    },
    [previewUrl]
  );

  const viewAttachment = async () => {
    if (!activeTask) return;
    setAttachmentBusy(true);
    try {
      const blob = await getAttachment(activeTask.id);
      setPreviewType(blob.type.split("/")[1]);
      setPreviewUrl(URL.createObjectURL(blob));
    } catch (err) {
      setFormState((prev) => ({
        ...prev,
        formError: err instanceof Error ? err.message : "Attachment unavailable.",
      }));
    } finally {
      setAttachmentBusy(false);
    }
  };

  const discardAttachment = async () => {
    if (!activeTask || !window.confirm("Remove this attachment?")) return;
    setAttachmentBusy(true);
    try {
      await removeAttachment(activeTask.id);
      onSuccess();
    } catch (err) {
      setFormState((prev) => ({
        ...prev,
        formError: err instanceof Error ? err.message : "Removal failed.",
      }));
    } finally {
      setAttachmentBusy(false);
    }
  };

  const attachmentFileRef = useRef<File | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const allowed = [".jpg", ".jpeg", ".png", ".webp"];
    const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!allowed.includes(ext)) {
      setFormState((prev) => ({
        ...prev,
        formError: "Format is invalid. Only JPG, JPEG, PNG, WEBP allowed.",
      }));
      attachmentFileRef.current = null;
      e.target.value = "";
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setFormState((prev) => ({
        ...prev,
        formError: "File size cannot exceed 5 MB.",
      }));
      attachmentFileRef.current = null;
      e.target.value = "";
      return;
    }

    setFormState((prev) => ({ ...prev, formError: null }));
    attachmentFileRef.current = file;
  };

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormState((prev) => ({ ...prev, formError: null }));

    if (!taskName.trim()) {
      setFormState((prev) => ({ ...prev, formError: "Task name is required." }));
      return;
    }
    if (requiresDeadline && !deadlineInput) {
      setFormState((prev) => ({ ...prev, formError: "Deadline is required." }));
      return;
    }

    const formData = new FormData();
    formData.append("task_name", taskName.trim());
    formData.append("description", description.trim());
    if (canEditDeadline && deadlineInput && deadlineInput !== originalDeadline) {
      const deadline = new Date(deadlineInput);
      if (!(deadline.getTime() > Date.now()) || toLocalDateTimeInput(deadline) !== deadlineInput) {
        setFormState((prev) => ({ ...prev, formError: "Choose a valid future deadline." }));
        return;
      }
      formData.append("expected_end_time", deadline.toISOString());
    }
    if (attachmentFileRef.current) {
      formData.append("attachment", attachmentFileRef.current);
    }

    setFormState((prev) => ({ ...prev, formSubmitting: true }));
    try {
      if (mode === "create") {
        await createTask(formData);
      } else if (mode === "edit" && activeTask) {
        if (taskStatus !== previousStatus) formData.append("status", taskStatus);
        formData.set("version", String(activeTask.version));
        if (!description.trim()) formData.set("clear_description", "true");
        await updateTask(activeTask.id, formData);
      }
      onSuccess();
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : "Failed to save task.";
      setFormState((prev) => ({ ...prev, formError: errorMsg }));
    } finally {
      setFormState((prev) => ({ ...prev, formSubmitting: false }));
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="card glass-card task-dialog"
      aria-labelledby="task-dialog-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!formSubmitting && !attachmentBusy) onClose();
      }}
    >
      <button
        type="button"
        onClick={onClose}
        style={{
          position: "absolute",
          top: "1rem",
          right: "1rem",
          background: "none",
          border: "none",
          cursor: "pointer",
          color: "var(--text-secondary)",
        }}
        aria-label="Close modal"
      >
        <X size={20} />
      </button>

      <h3
        id="task-dialog-title"
        style={{ fontSize: "1.5rem", marginBottom: "1.5rem", color: "var(--text-primary)" }}
      >
        {mode === "create" ? "Create New Task" : "Edit Task"}
      </h3>

      {formError && (
        <div className="form-error-alert" role="alert">
          <AlertCircle size={16} />
          <span>{formError}</span>
        </div>
      )}

      <form onSubmit={handleFormSubmit}>
        <div className="form-group">
          <label className="form-label" htmlFor="taskName">
            Task Name
          </label>
          <input
            id="taskName"
            type="text"
            className="input-field"
            value={taskName}
            onChange={(e) => setFormState((prev) => ({ ...prev, taskName: e.target.value }))}
            disabled={formSubmitting}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="description">
            Description
          </label>
          <textarea
            id="description"
            className="input-field"
            style={{ minHeight: "80px", resize: "vertical" }}
            value={description}
            onChange={(e) => setFormState((prev) => ({ ...prev, description: e.target.value }))}
            disabled={formSubmitting}
          />
        </div>

        {canEditDeadline ? (
          <div className="form-group">
            <label className="form-label" htmlFor="expectedEndTime">
              Deadline
            </label>
            <input
              id="expectedEndTime"
              type="datetime-local"
              className="input-field"
              aria-describedby="deadline-time-zone"
              min={earliestDeadline}
              value={deadlineInput}
              onChange={(e) =>
                setFormState((prev) => ({ ...prev, expectedEndTime: e.target.value }))
              }
              onFocus={() => setNow(Date.now())}
              disabled={formSubmitting}
              required={requiresDeadline}
            />
            <p className="field-hint" id="deadline-time-zone">
              Device time zone: {deviceTimeZone.replaceAll("_", " ")}.
              {activeTask && previousDeadlineUnavailable && (
                <>
                  {" "}
                  Current deadline:{" "}
                  <time dateTime={activeTask.expected_end_time}>
                    {formatDateTime(activeTask.expected_end_time)}
                  </time>
                  .
                </>
              )}
            </p>
          </div>
        ) : (
          activeTask && (
            <p className="form-group">
              <span className="form-label">Deadline</span>
              <time dateTime={activeTask.expected_end_time}>
                {formatDateTime(activeTask.expected_end_time)}
              </time>
            </p>
          )
        )}

        {mode === "edit" && activeTask && activeTask.status !== "Done" && (
          <div className="form-group">
            <label className="form-label" htmlFor="taskStatus">
              Status
            </label>
            <select
              id="taskStatus"
              className="input-field"
              value={taskStatus}
              onChange={(e) =>
                setFormState((prev) => ({
                  ...prev,
                  taskStatus: e.target.value as TaskStatus,
                }))
              }
              disabled={formSubmitting}
            >
              {statusOptions[previousStatus ?? activeTask.status].map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="form-group">
          <label className="form-label" htmlFor="attachment">
            Attachment{" "}
            <span style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
              (Max 5MB: JPG, PNG, WEBP)
            </span>
          </label>
          <input
            id="attachment"
            type="file"
            className="input-field"
            onChange={handleFileChange}
            disabled={formSubmitting}
            accept=".jpg,.jpeg,.png,.webp"
          />
        </div>

        {activeTask?.has_attachment && (
          <div className="form-group" aria-label="Current attachment">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={attachmentBusy}
              onClick={viewAttachment}
            >
              View image
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={attachmentBusy}
              onClick={discardAttachment}
            >
              Remove image
            </button>
            {previewUrl && (
              <>
                <img
                  className="attachment-preview"
                  src={previewUrl}
                  alt="Task attachment"
                  width={320}
                  height={200}
                />
                <a
                  className="btn btn-secondary"
                  href={previewUrl}
                  download={`attachment.${previewType || "img"}`}
                >
                  Download image
                </a>
              </>
            )}
          </div>
        )}

        <div
          style={{
            display: "flex",
            gap: "1rem",
            marginTop: "2rem",
            justifyContent: "flex-end",
          }}
        >
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onClose}
            disabled={formSubmitting}
          >
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={formSubmitting}>
            {formSubmitting ? "Saving..." : "Save"}
          </button>
        </div>
      </form>
    </dialog>
  );
};

const AlertCircle = ({ size }: { size: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <circle cx="12" cy="12" r="10" />
    <line x1="12" y1="8" x2="12" y2="12" />
    <line x1="12" y1="16" x2="12.01" y2="16" />
  </svg>
);

export default TaskModal;
