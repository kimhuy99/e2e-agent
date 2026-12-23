import { useState, type FormEvent } from "react";
import { errorParts } from "../api";
import type { Issue, Priority, Task, TaskInput } from "../types";
import { FieldError } from "../ui";

type Props = {
  task: Task | null;
  onSave: (input: TaskInput) => Promise<void>;
  onCancel: () => void;
};

// Form dùng chung cho thêm mới (task = null) và sửa (task có sẵn).
export function TaskEditor({ task, onSave, onCancel }: Props) {
  const [issues, setIssues] = useState<Issue[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const heading = task ? "Sửa công việc" : "Thêm công việc mới";

  const onSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const input: TaskInput = {
      title: String(data.get("title") ?? ""),
      description: String(data.get("description") ?? ""),
      dueDate: String(data.get("dueDate") ?? "") || null,
      priority: String(data.get("priority") ?? "medium") as Priority,
    };
    setBusy(true);
    setIssues([]);
    setError("");
    try {
      await onSave(input);
    } catch (err) {
      const parts = errorParts(err);
      setIssues(parts.issues);
      setError(parts.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="editor" aria-label={heading} onSubmit={(event) => void onSubmit(event)} noValidate>
      <h2>{heading}</h2>
      <label htmlFor="task-title">Tiêu đề</label>
      <input id="task-title" name="title" type="text" defaultValue={task?.title ?? ""} />
      <FieldError issues={issues} field="title" />

      <label htmlFor="task-description">Mô tả</label>
      <textarea id="task-description" name="description" rows={2} defaultValue={task?.description ?? ""} />
      <FieldError issues={issues} field="description" />

      <label htmlFor="task-due-date">Hạn chót</label>
      <input id="task-due-date" name="dueDate" type="date" defaultValue={task?.dueDate ?? ""} />
      <FieldError issues={issues} field="dueDate" />

      <label htmlFor="task-priority">Độ ưu tiên</label>
      <select id="task-priority" name="priority" defaultValue={task?.priority ?? "medium"}>
        <option value="low">Thấp</option>
        <option value="medium">Vừa</option>
        <option value="high">Cao</option>
      </select>
      <FieldError issues={issues} field="priority" />

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}

      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>
          Lưu
        </button>
        <button type="button" onClick={onCancel}>
          Huỷ
        </button>
      </div>
    </form>
  );
}
