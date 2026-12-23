const DAY_MS = 86_400_000;

// Server của stack tính "hôm nay" theo ngày UTC, và runner cho trình duyệt chạy ở múi giờ UTC,
// nên mọi ngày của test tính theo UTC để hai bên luôn cùng một "hôm nay".

function parts(days: number): { year: string; month: string; day: string } {
  const [year, month, day] = new Date(Date.now() + days * DAY_MS).toISOString().slice(0, 10).split('-');
  return { year, month, day };
}

/** Ngày cách hôm nay `days` ngày, dạng API và ô Hạn chót nhận (YYYY-MM-DD). */
export function isoDate(days: number): string {
  const { year, month, day } = parts(days);
  return `${year}-${month}-${day}`;
}

/** Cùng ngày đó, dạng giao diện hiện (DD/MM/YYYY). */
export function displayDate(days: number): string {
  const { year, month, day } = parts(days);
  return `${day}/${month}/${year}`;
}
