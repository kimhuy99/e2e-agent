import type { Issue } from "./types";

// Hiện các thông báo lỗi thuộc một trường ngay dưới trường đó.
export function FieldError({ issues, field }: { issues: Issue[]; field: string }) {
  const messages = issues.filter((issue) => issue.field === field).map((issue) => issue.message);
  if (messages.length === 0) return null;
  return (
    <p className="field-error" role="alert">
      {messages.join(" ")}
    </p>
  );
}
