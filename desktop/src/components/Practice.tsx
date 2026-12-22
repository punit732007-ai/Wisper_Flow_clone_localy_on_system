import { useEffect, useState } from "react";
import { shortcuts, type ShortcutInfo } from "../lib/api";
import { Keys } from "./Shortcuts";

/** A real editable target for the same global shortcut used outside the app. */
export function Practice() {
  const [bindings, setBindings] = useState<ShortcutInfo[]>([]);
  const [copied, setCopied] = useState("");
  const [value, setValue] = useState("");
  useEffect(() => {
    shortcuts.get().then(setBindings).catch(() => {});
  }, []);
  const talk = bindings.find((s) => s.id === "push_to_talk");
  const again = bindings.find((s) => s.id === "paste_last");
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied("Copied");
    } catch {
      setCopied("Select the text and press Ctrl + C");
    }
  }
  return (
    <div className="practice">
      <label htmlFor="practice-input">Try dictation</label>
      <p>Click below or in another app. Hold {talk ? <Keys keys={talk.keys} /> : "your shortcut"}, speak and release to paste.</p>
      <textarea id="practice-input" rows={3} value={value}
        placeholder="Click here, then use your shortcut…"
        onChange={(e) => { setValue(e.target.value); setCopied(""); }} />
      <div className="practice-actions">
        {again && <span>Paste last <Keys keys={again.keys} /></span>}
        {value && <button className="btn-quiet" onClick={copy}>{copied || "Copy"}</button>}
      </div>
    </div>
  );
}
