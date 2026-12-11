import { useState } from "react";

// tiny form helper: values + submit state + server-side field errors
export function useForm(initial, onSubmit) {
  const [values, setValues] = useState(initial);
  const [error, setError] = useState("");
  const [fields, setFields] = useState({});
  const [busy, setBusy] = useState(false);

  const change = (e) => setValues((v) => ({ ...v, [e.target.name]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError(""); setFields({});
    try {
      await onSubmit(values);
    } catch (err) {
      setError(err.message);
      setFields(err.fields || {});
    } finally {
      setBusy(false);
    }
  };
  return { values, change, submit, error, fields, busy };
}
