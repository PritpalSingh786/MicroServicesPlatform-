import { useRef, useState } from "react";
import { useDispatch } from "react-redux";
import { createUpload } from "../store/uploadsSlice";

export default function UploadForm({ onCreated }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();
  const dispatch = useDispatch();

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const files = [...fileRef.current.files];
      const upload = await dispatch(createUpload({ title, description, files })).unwrap();
      onCreated(upload);
      setTitle(""); setDescription(""); fileRef.current.value = "";
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card" onSubmit={submit}>
      <h3>New post</h3>
      <input placeholder="Title" value={title} onChange={(e) => setTitle(e.target.value)} required />
      <textarea placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} />
      <input ref={fileRef} type="file" accept="image/*" multiple />
      {error && <p className="err">{error}</p>}
      <button disabled={busy}>{busy ? "Uploading…" : "Publish"}</button>
    </form>
  );
}
