import type { Priority, SortKey, StatusFilter } from "./types";

export const PRIORITY_LABEL: Record<Priority, string> = { low: "Thấp", medium: "Vừa", high: "Cao" };

export const STATUS_LABEL: Record<StatusFilter, string> = {
  all: "Tất cả",
  active: "Chưa hoàn thành",
  done: "Đã hoàn thành",
};

export const SORT_LABEL: Record<SortKey, string> = {
  newest: "Mới nhất",
  oldest: "Cũ nhất",
  due: "Hạn chót",
  priority: "Ưu tiên",
};

const pad = (value: number): string => String(value).padStart(2, "0");

// 'YYYY-MM-DD' -> 'DD/MM/YYYY'
export const formatDate = (iso: string): string => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;

// Hôm nay theo múi giờ của trình duyệt, dạng 'YYYY-MM-DD'
export const todayIso = (): string => {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
};
