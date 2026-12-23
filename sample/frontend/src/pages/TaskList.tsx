import { PRIORITY_LABEL, formatDate, todayIso } from "../labels";
import type { Task, TaskPage } from "../types";

type Props = {
  data: TaskPage;
  hasFilters: boolean;
  onToggle: (task: Task) => void;
  onEdit: (task: Task) => void;
  onDelete: (task: Task) => void;
};

const isOverdue = (task: Task): boolean => !task.completed && task.dueDate !== null && task.dueDate < todayIso();

export function TaskList({ data, hasFilters, onToggle, onEdit, onDelete }: Props) {
  if (data.items.length === 0) {
    return (
      <p className="empty">{hasFilters ? "Không có công việc nào khớp với bộ lọc" : "Chưa có công việc nào"}</p>
    );
  }

  return (
    <ul className="task-list">
      {data.items.map((task) => (
        <li key={task.id} className="task" data-completed={task.completed ? "true" : "false"}>
          <input
            type="checkbox"
            checked={task.completed}
            onChange={() => onToggle(task)}
            aria-label={`Hoàn thành ${task.title}`}
          />
          <div className="task-body">
            <span className="task-title">{task.title}</span>
            <span className="badge">{PRIORITY_LABEL[task.priority]}</span>
            {isOverdue(task) && <span className="badge overdue">Quá hạn</span>}
            {task.dueDate && <span className="task-due">Hạn: {formatDate(task.dueDate)}</span>}
            {task.description && <span className="task-desc">{task.description}</span>}
          </div>
          <button onClick={() => onEdit(task)} aria-label={`Sửa ${task.title}`}>
            Sửa
          </button>
          <button className="danger" onClick={() => onDelete(task)} aria-label={`Xoá ${task.title}`}>
            Xoá
          </button>
        </li>
      ))}
    </ul>
  );
}
