import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { useNavigate } from "../router";
import type { Task, TaskInput, TaskPatch, User } from "../types";
import { ConfirmDialog } from "./ConfirmDialog";
import { TaskEditor } from "./TaskEditor";
import { TaskList } from "./TaskList";
import { Toolbar } from "./Toolbar";
import { useTasks, type FilterPatch, type TaskQuery } from "./useTasks";

type Editor = { mode: "create" } | { mode: "edit"; task: Task };

const initialQuery: TaskQuery = { status: "all", priority: "all", q: "", sort: "newest", page: 1 };

export function TasksPage({ user }: { user: User }) {
  const { refresh } = useAuth();
  const navigate = useNavigate();

  const [query, setQuery] = useState<TaskQuery>(initialQuery);
  const [search, setSearch] = useState("");
  const [editor, setEditor] = useState<Editor | null>(null);
  const [confirming, setConfirming] = useState<Task | null>(null);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const pendingToggles = useRef(new Set<number>());

  const onUnauthorized = useCallback((): void => {
    void refresh();
  }, [refresh]);
  const { data, loading, error, reload, patchLocal } = useTasks(query, onUnauthorized);

  // Tìm kiếm áp dụng sau khi người dùng ngừng gõ 0,3 giây.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const keyword = search.trim();
      setQuery((prev) => (prev.q === keyword ? prev : { ...prev, q: keyword, page: 1 }));
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  const setFilter = (patch: FilterPatch): void => setQuery((prev) => ({ ...prev, ...patch, page: 1 }));
  const setPage = (page: number): void => setQuery((prev) => ({ ...prev, page }));

  const report = (err: unknown): void => {
    if (err instanceof ApiError && err.status === 401) {
      void refresh();
      return;
    }
    setActionError(errorMessage(err));
  };

  const resetFeedback = (): void => {
    setNotice("");
    setActionError("");
  };

  const onLogout = async (): Promise<void> => {
    try {
      await api.logout();
    } finally {
      await refresh();
    }
    navigate("/login");
  };

  // Đánh dấu ngay trên giao diện để ô tick phản hồi tức thì; nếu lưu thất bại thì trả lại như cũ.
  // Nhấp liên tiếp vào cùng một dòng khi lần trước chưa lưu xong sẽ bị bỏ qua.
  const onToggle = (task: Task): void => {
    if (pendingToggles.current.has(task.id)) return;
    const completed = !task.completed;
    patchLocal(task.id, { completed });
    pendingToggles.current.add(task.id);
    api
      .updateTask(task.id, { completed })
      .then(() => {
        // Đang lọc theo trạng thái thì tải lại để dòng không còn khớp biến khỏi danh sách.
        if (query.status !== "all") reload();
      })
      .catch((err) => {
        patchLocal(task.id, { completed: task.completed });
        report(err);
      })
      .finally(() => {
        pendingToggles.current.delete(task.id);
      });
  };

  const onCreate = async (input: TaskInput): Promise<void> => {
    await api.createTask(input);
    setEditor(null);
    setNotice("Đã thêm công việc");
    if (query.page !== 1) setPage(1);
    else reload();
  };

  const onUpdate = async (task: Task, patch: TaskPatch): Promise<void> => {
    await api.updateTask(task.id, patch);
    setEditor(null);
    setNotice("Đã cập nhật công việc");
    reload();
  };

  const onDelete = async (): Promise<void> => {
    if (!confirming) return;
    setDeleting(true);
    try {
      await api.deleteTask(confirming.id);
      setConfirming(null);
      setNotice("Đã xoá công việc");
      // Xoá dòng cuối của trang cuối thì lùi về trang trước.
      if (data && data.items.length === 1 && data.page > 1) setPage(data.page - 1);
      else reload();
    } catch (err) {
      report(err);
    } finally {
      setDeleting(false);
    }
  };

  const editing = editor?.mode === "edit" ? editor.task : null;
  const hasFilters = query.status !== "all" || query.priority !== "all" || query.q !== "";

  return (
    <main className="app">
      <header className="app-header">
        <div>
          <h1>Việc cần làm</h1>
          <p>
            Xin chào, {user.name} ({user.email})
          </p>
        </div>
        <button onClick={() => void onLogout()}>Đăng xuất</button>
      </header>

      <Toolbar
        query={query}
        search={search}
        onSearch={setSearch}
        onFilter={setFilter}
        onCreate={() => {
          resetFeedback();
          setConfirming(null);
          setEditor({ mode: "create" });
        }}
      />

      {notice && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}
      {(actionError || error) && (
        <p className="form-error" role="alert">
          {actionError || error}
        </p>
      )}

      {editor && (
        <TaskEditor
          key={editing ? editing.id : "new"}
          task={editing}
          onCancel={() => setEditor(null)}
          onSave={(input) => (editing ? onUpdate(editing, input) : onCreate(input))}
        />
      )}

      <section className="results" aria-busy={loading}>
        {loading && !data && <p className="message">Đang tải…</p>}
        {data && (
          <TaskList
            data={data}
            hasFilters={hasFilters}
            onToggle={onToggle}
            onEdit={(task) => {
              resetFeedback();
              setConfirming(null);
              setEditor({ mode: "edit", task });
            }}
            onDelete={(task) => {
              resetFeedback();
              setEditor(null);
              setConfirming(task);
            }}
          />
        )}
        {data && (
          <p className="count">
            {data.total} công việc
          </p>
        )}
        {data && data.totalPages > 1 && (
          <nav className="pagination" aria-label="Phân trang">
            <button onClick={() => setPage(data.page - 1)} disabled={data.page <= 1}>
              Trang trước
            </button>
            <span>
              Trang {data.page} / {data.totalPages}
            </span>
            <button onClick={() => setPage(data.page + 1)} disabled={data.page >= data.totalPages}>
              Trang sau
            </button>
          </nav>
        )}
      </section>

      {confirming && (
        <ConfirmDialog
          task={confirming}
          busy={deleting}
          onConfirm={() => void onDelete()}
          onCancel={() => setConfirming(null)}
        />
      )}
    </main>
  );
}
