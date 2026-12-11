import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import UploadCard from "../components/UploadCard";
import UploadForm from "../components/UploadForm";
import { fetchUploads, setTab } from "../store/uploadsSlice";

export default function Dashboard() {
  const dispatch = useDispatch();
  const { tab, items, error } = useSelector((s) => s.uploads);

  useEffect(() => { dispatch(fetchUploads(tab)); }, [dispatch, tab]);

  return (
    <main>
      <UploadForm onCreated={() => dispatch(fetchUploads(tab))} />
      <nav className="tabs">
        <button className={tab === "all" ? "active" : ""} onClick={() => dispatch(setTab("all"))}>All posts</button>
        <button className={tab === "mine" ? "active" : ""} onClick={() => dispatch(setTab("mine"))}>My posts</button>
      </nav>
      {error && <p className="err">{error}</p>}
      {!items.length && !error && <p className="center">Nothing here yet.</p>}
      {items.map((u) => <UploadCard key={u.id} upload={u} mine={tab === "mine"} />)}
    </main>
  );
}
