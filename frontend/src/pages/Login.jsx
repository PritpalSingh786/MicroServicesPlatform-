import { Link, Navigate } from "react-router-dom";
import Field from "../components/Field";
import { useForm } from "../hooks/useForm";
import { useAuth } from "../hooks/useAuth";

export default function Login() {
  const { user, login, notice } = useAuth();
  const f = useForm({ userId: "", password: "" }, (v) => login(v.userId, v.password));
  if (user) return <Navigate to="/" replace />;
  return (
    <form className="card narrow" onSubmit={f.submit}>
      <h2>Login</h2>
      {notice && <p className="info">{notice}</p>}
      <Field label="User ID" name="userId" value={f.values.userId} onChange={f.change} required />
      <Field label="Password" name="password" type="password" value={f.values.password} onChange={f.change} required />
      {f.error && <p className="err">{f.error}</p>}
      <button disabled={f.busy}>{f.busy ? "Signing in…" : "Login"}</button>
      <p><Link to="/register">Create account</Link> · <Link to="/forgot-password">Forgot password?</Link></p>
    </form>
  );
}
