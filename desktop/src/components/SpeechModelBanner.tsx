import { useEffect, useState } from "react";
import { onEngineReady, onSpeechModel, speechModel, type SpeechModelState } from "../lib/api";
import { Formatting } from "./Formatting";

const mb = (bytes: number) => Math.round(bytes / 1_000_000) + " MB";

export function SpeechModelBanner({ home, settings, blocked }: {
  home: boolean; settings: boolean; blocked: boolean;
}) {
  const [state, setState] = useState<SpeechModelState | null>(null);
  const [ready, setReady] = useState(false);
  const [setup, setSetup] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    let heard = false;
    function receive(s: SpeechModelState) {
      if (!live) return;
      setState(s);
      if (s.kind !== "ready") setSetup(true);
    }
    const off = onSpeechModel((s) => {
      heard = true;
      receive(s);
    });
    const offReady = onEngineReady(() => live && setReady(true));
    // Listen first so a stale status can't overwrite newer progress.
    Promise.all([off, offReady]).then(async () => {
      const s = await speechModel.status();
      if (!heard) receive(s);
      if (await speechModel.ready() && live) setReady(true);
    }).catch((e) => live && setError(String(e)));
    return () => {
      live = false;
      for (const end of [off, offReady]) end.then((f) => f()).catch(() => {});
    };
  }, []);

  if (blocked) return null;
  if (error) return <p className="form-error" role="alert">{error}</p>;
  if (!state || (ready && !(setup && home) && !settings)) return null;
  const downloading = state.kind === "downloading";
  const failed = state.kind === "error";
  const firstRun = setup && home;
  return (
    <section className="speech-model" aria-label="Speech models">
      {firstRun && <h2>Set up offline dictation</h2>}
      <div className="model-line">
        <strong>Parakeet TDT 0.6B v2</strong>
        <span className="model-status" role="status">
          {ready ? "Ready" : failed ? "Download interrupted" : downloading ? "Downloading" : "Starting…"}
        </span>
      </div>
      <span className="speech-model-detail">English dictation · 539 MB · Runs on this PC</span>
      {downloading && (
        <div className="speech-model-row">
          <progress aria-label="Speech model download" value={state.done} max={Math.max(1, state.total)} />
          <span>{mb(state.done)} / {mb(state.total)}</span>
        </div>
      )}
      {failed && (
        <div role="alert">
          <p className="form-error">{state.message}</p>
          <button className="btn-honey" onClick={() =>
            speechModel.retry().catch((e) => setError(String(e)))
          }>Retry download</button>
        </div>
      )}
      {firstRun && (
        <>
          <Formatting compact />
          <p className="setting-help">Models download once from Utter’s GitHub releases.</p>
          {ready && <div><button className="btn-honey" onClick={() => setSetup(false)}>Done</button></div>}
        </>
      )}
    </section>
  );
}
