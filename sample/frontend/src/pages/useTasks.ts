import { useCallback, useEffect, useState } from "react";
import { ApiError, api, errorMessage } from "../api";
import type { Priority, SortKey, StatusFilter, Task, TaskPage } from "../types";

export type TaskQuery = {
  status: StatusFilter;
  priority: Priority | "all";
  q: string;
  sort: SortKey;
  page: number;
};

export type FilterPatch = Partial<Omit<TaskQuery, "page">>;

type State = { data: TaskPage | null; loading: boolean; error: string };

export function useTasks(query: TaskQuery, onUnauthorized: () => void) {
  const [state, setState] = useState<State>({ data: null, loading: true, error: "" });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    // Bỏ kết quả của các request cũ khi query đã đổi, tránh hiển thị dữ liệu lỗi thời.
    let stale = false;
    setState((prev) => ({ ...prev, loading: true, error: "" }));
    api
      .listTasks(query)
      .then((data) => {
        if (!stale) setState({ data, loading: false, error: "" });
      })
      .catch((err) => {
        if (stale) return;
        if (err instanceof ApiError && err.status === 401) onUnauthorized();
        setState({ data: null, loading: false, error: errorMessage(err) });
      });
    return () => {
      stale = true;
    };
  }, [query, tick, onUnauthorized]);

  const reload = useCallback((): void => setTick((value) => value + 1), []);

  // Cập nhật một dòng ngay trên giao diện mà không tải lại danh sách.
  const patchLocal = useCallback((id: number, changes: Partial<Task>): void => {
    setState((prev) =>
      prev.data
        ? {
            ...prev,
            data: {
              ...prev.data,
              items: prev.data.items.map((task) => (task.id === id ? { ...task, ...changes } : task)),
            },
          }
        : prev,
    );
  }, []);

  return { ...state, reload, patchLocal };
}
