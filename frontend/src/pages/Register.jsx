import { useState } from "react";
import { Link } from "react-router-dom";
import Field from "../components/Field";
import { useForm } from "../hooks/useForm";
import { gql } from "../services/api";
import { REGISTER } from "../graphql/operations";

export default function Register() {
  const [done, setDone] = useState("");
  const f = useForm({ userId: "", email: "", password: "" }, async (v) => {
    setDone((await gql(REGISTER, { i: v })).register.message);
  });
  if (done) return <div className="card narrow"><h2>Check your email</h2><p className="info">{done}</p><Link to="/login">Back to login</Link></div>;
  return (
    <form className="card narrow" onSubmit={f.submit}>
      <h2>Register</h2>
      <Field label="User ID" name="userId" value={f.values.userId} onChange={f.change} error={f.fields.userId} required />
      <Field label="Email" name="email" type="email" value={f.values.email} onChange={f.change} error={f.fields.email} required />
      <Field label="Password" name="password" type="password" value={f.values.password} onChange={f.change} error={f.fields.password} required />
      {f.error && !Object.keys(f.fields).length && <p className="err">{f.error}</p>}
      <button disabled={f.busy}>{f.busy ? "Creating…" : "Register"}</button>
      <p><Link to="/login">Already have an account?</Link></p>
    </form>
  );
}
