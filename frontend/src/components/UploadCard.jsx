import { useMemo, useRef, useState } from "react";
import { useDispatch } from "react-redux";
import { deleteUpload, updateUpload } from "../store/uploadsSlice";

export default function UploadCard({ upload, mine }) {
  const dispatch = useDispatch();
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(upload.title);
  const [description, setDescription] = useState(upload.description || "");
  const [files, setFiles] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fileRef = useRef();

  const previews = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);

  const startEdit = () => {
    setTitle(upload.title); setDescription(upload.description || ""); setFiles([]); setError("");
    setEditing(true);
  };

  const save = async () => {
    setBusy(true); setError("");
    try {
      // title + description (+ new images, which replace the old ones) in one request
      await dispatch(updateUpload({ id: upload.id, title, description, files })).unwrap();
      setEditing(false);
      setFiles([]);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const remove = async () => {
    if (!window.confirm("Delete this post?")) return;
    try { await dispatch(deleteUpload(upload.id)).unwrap(); } catch (e) { setError(e.message); }
  };

  return (
    <article className="card">
      {editing ? (
        <>
          <input value={title} onChange={(e) => setTitle(e.target.value)} required />
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} />
          <input ref={fileRef} type="file" accept="image/*" multiple
            onChange={(e) => setFiles([...e.target.files])} />
          <small>{files.length ? "These new images will replace the current ones." : "Leave empty to keep the current images."}</small>
          {files.length > 0 && (
            <>
              <div className="grid">{previews.map((u) => <img key={u} src={u} alt="new" />)}</div>
              <button type="button" className="link"
                onClick={() => { setFiles([]); fileRef.current.value = ""; }}>Remove new selection</button>
            </>
          )}
          <div>
            <button onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button>{" "}
            <button className="link" onClick={() => setEditing(false)} disabled={busy}>Cancel</button>
          </div>
        </>
      ) : (
        <>
          <h3>{upload.title}</h3>
          <p>{upload.description}</p>
        </>
      )}
      {!files.length && (
        <div className="grid">{upload.imageUrls.map((u) => <img key={u} src={u} alt={upload.title} loading="lazy" />)}</div>
      )}
      {error && <p className="err">{error}</p>}
      {mine && !editing && (
        <p><button className="link" onClick={startEdit}>Edit</button> <button className="link danger" onClick={remove}>Delete</button></p>
      )}
    </article>
  );
}
