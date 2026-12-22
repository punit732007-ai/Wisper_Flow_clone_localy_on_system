import { useEffect, useState } from "react";
import { formatting, onFormattingStatus, type FormattingStatus } from "../lib/api";

const mb = (bytes: number) => `${Math.round(bytes / 1_000_000)} MB`;

/** Settings > Formatting: smart formatting (the optional cleanup model). */
export function Formatting({ compact = false }: { compact?: boolean }) {
  const [status, setStatus] = useState<FormattingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    formatting.status().then(setStatus).catch((e) => setError(String(e)));
    const off = onFormattingStatus(setStatus);
    return () => {
      off.then((f) => f()).catch(() => {});
    };
  }, []);

  async function run(action: Promise<FormattingStatus | void>) {
    try {
      const next = await action;
      if (next) setStatus(next);
      setError(null);
    } catch (e) {
      setError(String(e));
    }
  }

  if (!status) return error ? <p className="form-error">{error}</p> : null;
  const m = status.model;

  return (
    <>
      {!compact && <h2 className="settings-section">Smart formatting</h2>}
      <div className="setting">
        <div>
          <label htmlFor={compact ? "setup-formatting" : "smart-formatting"} className="setting-name">
            Qwen3 0.6B · Utter Cleanup v2
          </label>
          <p className="setting-help">
            Optional · {mb(status.size_bytes)}. Turn on smart formatting for lists, quotes and spoken corrections.
            {!compact && " Uses about 600 MB of memory while active."}
          </p>
        </div>
        <button
          id={compact ? "setup-formatting" : "smart-formatting"}
          role="switch"
          aria-checked={status.enabled}
          className="switch"
          onClick={() => run(formatting.setEnabled(!status.enabled))}
        >
          <span className="switch-knob" />
        </button>
      </div>

      {/* Switched on but the model can't run yet: say so, so the switch isn't mistaken for "working". */}
      {status.enabled && (m.kind === "missing" || m.kind === "downloading" || (m.kind === "error" && !m.model_present)) && (
        <p className="formatting-pending" role="status">
          <strong>Not active yet.</strong>{" "}
          {m.kind === "downloading"
            ? "Smart formatting starts as soon as its model finishes downloading."
            : m.kind === "error"
              ? "Its model didn't download. Retry below; smart formatting starts once it's downloaded."
              : `Smart formatting needs its model (${mb(status.size_bytes)}) before it can run.`}
        </p>
      )}
      <div className="formatting-model" aria-live="polite">
        {!compact && m.kind === "missing" &&
          (status.published ? (
            <button type="button" className="btn-honey" onClick={() => run(formatting.download())}>
              Download ({mb(status.size_bytes)})
            </button>
          ) : (
            <span className="setting-help">The formatting model isn't published yet.</span>
          ))}
        {m.kind === "downloading" && (
          <>
            <progress className="formatting-progress" value={m.done} max={m.total} />
            <span className="setting-help">{Math.floor((100 * m.done) / Math.max(1, m.total))}%</span>
            <button type="button" className="btn-quiet" onClick={() => run(formatting.cancelDownload())}>
              Cancel
            </button>
          </>
        )}
        {m.kind === "starting" && <span className="setting-help">Starting…</span>}
        {(m.kind === "ready" || m.kind === "running") && (
          <>
            <span className="setting-help">{m.kind === "running" ? "Ready" : "Downloaded"}</span>
            <button
              type="button"
              className="btn-quiet"
              onClick={() =>
                window.confirm(`Remove the formatting model (${mb(status.size_bytes)})? You can download it again later.`) &&
                run(formatting.remove())
              }
            >
              Remove
            </button>
          </>
        )}
        {m.kind === "error" && (
          <>
            <span className="form-error">{m.message}</span>
            {/* The model is there (it failed to start or stopped): restart it. Otherwise download again. */}
            {m.model_present ? (
              <button type="button" className="btn-quiet" onClick={() => run(formatting.setEnabled(true))}>
                Retry
              </button>
            ) : (
              status.published && (
                <button type="button" className="btn-quiet" onClick={() => run(formatting.download())}>
                  Retry
                </button>
              )
            )}
          </>
        )}
      </div>
      {!compact && <p className="setting-help formatting-credits">Qwen3-0.6B (Apache-2.0) · llama.cpp (MIT)</p>}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
    </>
  );
}
