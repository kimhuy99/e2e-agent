import type { Task } from "../types";

type Props = {
  task: Task;
  busy: boolean;
  onConfirm: () => void;
  onCancel: () => void;
};

export function ConfirmDialog({ task, busy, onConfirm, onCancel }: Props) {
  return (
    <div className="dialog-backdrop">
      <div className="dialog" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
        <h2 id="confirm-title">Xoá công việc</h2>
        <p>Bạn có chắc muốn xoá công việc này?</p>
        <p className="dialog-subject">{task.title}</p>
        <div className="actions">
          <button className="danger" onClick={onConfirm} disabled={busy}>
            Xoá
          </button>
          <button onClick={onCancel} disabled={busy}>
            Huỷ
          </button>
        </div>
      </div>
    </div>
  );
}
