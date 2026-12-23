import { AuthProvider, useAuth } from "./auth";
import { LoginPage } from "./pages/Login";
import { RegisterPage } from "./pages/Register";
import { TasksPage } from "./pages/TasksPage";
import { Link, Redirect, RouterProvider, usePathname } from "./router";

function CurrentPage() {
  const path = usePathname();
  const { state } = useAuth();

  if (state.status === "loading") return <p className="message">Đang tải…</p>;

  const signedIn = state.status === "signed-in";

  if (path === "/") return <Redirect to="/tasks" />;
  if (path === "/login") return signedIn ? <Redirect to="/tasks" /> : <LoginPage />;
  if (path === "/register") return signedIn ? <Redirect to="/tasks" /> : <RegisterPage />;
  if (path === "/tasks") {
    return signedIn ? <TasksPage user={state.user} /> : <Redirect to="/login" />;
  }
  return <NotFoundPage />;
}

function NotFoundPage() {
  return (
    <main className="auth">
      <h1>Trang không tìm thấy</h1>
      <p>
        <Link to="/tasks">Về trang chủ</Link>
      </p>
    </main>
  );
}

export default function App() {
  return (
    <RouterProvider>
      <AuthProvider>
        <CurrentPage />
      </AuthProvider>
    </RouterProvider>
  );
}
