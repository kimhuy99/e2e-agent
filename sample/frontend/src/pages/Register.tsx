import { useState, type FormEvent } from "react";
import { api, errorParts } from "../api";
import { useAuth } from "../auth";
import { Link, useNavigate } from "../router";
import type { Issue } from "../types";
import { FieldError } from "../ui";

export function RegisterPage() {
  const { refresh } = useAuth();
  const navigate = useNavigate();
  const [issues, setIssues] = useState<Issue[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setIssues([]);
    setError("");
    try {
      await api.register(
        String(data.get("name") ?? ""),
        String(data.get("email") ?? ""),
        String(data.get("password") ?? ""),
      );
      await refresh();
      navigate("/tasks");
    } catch (err) {
      const parts = errorParts(err);
      setIssues(parts.issues);
      setError(parts.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="auth">
      <h1>Đăng ký</h1>
      <form onSubmit={(event) => void onSubmit(event)} noValidate>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <label htmlFor="name">Tên</label>
        <input id="name" name="name" type="text" autoComplete="name" />
        <FieldError issues={issues} field="name" />
        <label htmlFor="email">Email</label>
        <input id="email" name="email" type="email" autoComplete="email" />
        <FieldError issues={issues} field="email" />
        <label htmlFor="password">Mật khẩu</label>
        <input id="password" name="password" type="password" autoComplete="new-password" />
        <FieldError issues={issues} field="password" />
        <button type="submit" className="primary" disabled={busy}>
          Đăng ký
        </button>
      </form>
      <p>
        Đã có tài khoản? <Link to="/login">Đăng nhập</Link>
      </p>
    </main>
  );
}
