import { useState } from "react";
import { Link } from "react-router-dom";
import Field from "../components/Field";
import { useForm } from "../hooks/useForm";
import { gql } from "../services/api";
import { FORGOT } from "../graphql/operations";

export default function ForgotPassword() {
  const [msg, setMsg] = useState("");
  const f = useForm({ userId: "" }, async (v) => setMsg((await gql(FORGOT, { i: v })).forgotPassword.message));
  return (
    <form className="card narrow" onSubmit={f.submit}>
      <h2>Forgot password</h2>
      <Field label="User ID" name="userId" value={f.values.userId} onChange={f.change} required />
      {msg && <p className="info">{msg}</p>}
      {f.error && <p className="err">{f.error}</p>}
      <button disabled={f.busy}>Send reset link</button>
      <p><Link to="/login">Back to login</Link></p>
    </form>
  );
}
