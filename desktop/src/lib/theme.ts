import { getCurrentWindow } from "@tauri-apps/api/window";
import { autostart, onThemeChanged, themes, type ThemeTokens } from "./api";

/** Sets the theme's colours on this window. styles.css keeps Cream as the fallback. */
export function applyTokens(tokens: ThemeTokens) {
  const root = document.documentElement.style;
  const finish = tokens.find(([k]) => k === "--finish")?.[1];
  if (finish) document.documentElement.dataset.finish = finish;
  else delete document.documentElement.dataset.finish;
  for (const [name, value] of tokens) root.setProperty(name, value);
}

/**
 * Applies the saved theme now and follows later changes. Call once per window, before render.
 * The main window starts hidden (no flash of the wrong theme): `show` reveals it once coloured.
 */
export function followTheme({ show = false }: { show?: boolean } = {}) {
  themes
    .get()
    .then((s) => applyTokens(s.tokens))
    .catch(() => {})
    .finally(() => {
      if (show) requestAnimationFrame(() => void reveal());
    });
  onThemeChanged(applyTokens).catch(() => {});
}

/**
 * Shows the main window, unless something already showed it (the user opened LocalWhisper again, or the
 * fallback timer ran). Started by Windows at sign-in, or closed by the user since, it stays hidden:
 * LocalWhisper waits in the tray.
 */
async function reveal() {
  const win = getCurrentWindow();
  if (await win.isVisible().catch(() => false)) return;
  if (await autostart.staysInTray().catch(() => false)) return;
  await win.show().catch(() => {});
}
