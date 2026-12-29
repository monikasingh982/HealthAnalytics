import { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import { request } from "./api";
import { Access } from "./Workspace";
import "./Workbench.css";

export default function PrivateEntry({ children }) {
  const [workspace, setWorkspace] = useState(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const ctrl = new AbortController();
    request("workspace", undefined, "GET", false, ctrl.signal)
      .then(setWorkspace)
      .catch(error => {
        if (!ctrl.signal.aborted) setNotice(error.message);
      });
    const restore = event => { if (event.persisted) location.reload(); };
    window.addEventListener("pageshow", restore);
    return () => {
      ctrl.abort();
      window.removeEventListener("pageshow", restore);
    };
  }, []);

  if (workspace?.user) return children;

  async function run(fn, done) {
    if (busy) return;
    setBusy(true);
    setNotice("");
    try {
      await fn();
      setNotice(done);
    } catch (error) {
      setNotice(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="ra private-entry" aria-busy={busy}>
      <header><Activity size={30} />HealthAnalytics</header>
      <h1>Research workspace</h1>
      {notice && <p className="ra-notice" role="alert">{notice}</p>}
      {workspace?.invitation_only ?
        <Access ctx={{ workspace, run }} /> :
        notice ? <button onClick={() => location.reload()}>Retry</button> :
        <p role="status">Opening secure sign-in…</p>}
    </main>
  );
}
