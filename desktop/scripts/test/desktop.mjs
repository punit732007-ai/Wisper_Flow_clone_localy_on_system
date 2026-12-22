// UI test against the built pages. The Windows hook and ASR run separately in e2e:shortcuts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { preview } from "vite";
import { chromium } from "playwright-core";

const colors = readFileSync("src-tauri/src/theme.rs", "utf8");
const presets = [...colors.matchAll(/\("([a-z0-9_]+)", "([^"]+)", (\["#[^\]]+\])\)/g)]
  .map(([, id, name, values]) => ({ id, name, swatches: JSON.parse(values) }));
assert.equal(presets.length, 39);
const server = await preview({ preview: { host: "127.0.0.1", port: 0 } });
let browser;
try {
  browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1100, height: 720 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(5000);
  await page.addInitScript((presets) => {
    const callbacks = new Map();
    const handlers = new Map();
    let next = 0;
    window.send = (event, payload) => {
      for (const [id, name] of handlers) if (name === "localwhisper://" + event) callbacks.get(id)?.({ payload });
    };
    const theme = (id) => {
      const [accent, bg, sidebar] = presets.find(p => p.id === id).swatches;
      return { theme: { kind: "preset", id }, presets,
        tokens: [["--finish", id], ["--text", id === "liquid_glass" ? "#e6e8e9" : "#30261a"],
            ["--honey-soft", id === "liquid_glass" ? "#01636c" : "#edd3a2"],
            ["--honey-soft-text", id === "liquid_glass" ? "#e6e8e9" : "#30261a"], ["--ink", bg], ["--sidebar", sidebar], ["--honey", accent]] };
    };
    window.__TAURI_EVENT_PLUGIN_INTERNALS__ = { unregisterListener() {} };
    window.__TAURI_INTERNALS__ = {
      metadata: { currentWindow: { label: "main" }, currentWebview: { label: "main" } },
      transformCallback(fn) { callbacks.set(++next, fn); return next; },
      unregisterCallback(id) { callbacks.delete(id); },
      async invoke(cmd, args) {
        switch (cmd) {
          case "plugin:event|listen": handlers.set(args.handler, args.event); return args.handler;
          case "plugin:event|unlisten": handlers.delete(args.eventId); return;
          case "app_errors": case "history_list": return [];
          case "history_stats": return { total_words: 0, streak_days: 0, wpm: null };
          case "speech_model_status": return { kind: "downloading", done: 4000000, total: 539012608 };
          case "speech_model_download": window.send("speech-model", { kind: "downloading", done: 0, total: 539012608 }); return;
          case "formatting_status": return { enabled: false, published: true, model: {kind: "missing"}, size_bytes: 396704608 };
          case "formatting_set_enabled": return { enabled: args.on, published: true, model: {kind:"downloading",done:25,total:100}, size_bytes:396704608 };
          case "shortcuts_get": return [{id:"push_to_talk", keys:["Ctrl","Win"]}, {id:"paste_last",keys:["Alt","Shift","Z"]}];
          case "settings_get": return { mic_device: null };
          case "mic_list": return { devices: [], default: null };
          case "theme_get": return theme("cream");
          case "theme_set": { const t = theme(args.theme.id); window.send("theme", t.tokens); return t; }
          case "plugin:app|version": return "5.0.0";
          case "style_get": return { personal:"casual", other:"formal", email:"formal", work:"formal" };
          case "style_set": return { [args.category]:args.tone };
          default: return false;
        }
      },
    };
  }, presets);
  await page.goto(server.resolvedUrls.local[0]);
  const emit = (event, payload) => page.evaluate(([e,p]) => window.send(e,p), [event,payload]);
  const shot = async (name) => {
    if (process.env.LW_SHOTS) await page.screenshot({path: process.env.LW_SHOTS + "/" + name + ".png"});
  };
  await page.getByText("Set up offline dictation").waitFor();
  await shot("setup");
  await page.locator("#setup-formatting").click();
  await page.getByText("25%", {exact:true}).waitFor();
  await emit("speech-model", {kind:"error",message:"network offline"});
  await page.getByText("Retry download").click();
  await page.getByText("Downloading", {exact:true}).waitFor();
  await emit("speech-model", {kind:"ready"});
  await page.getByText("Starting…", {exact:true}).waitFor();
  await emit("ready");
  await page.getByText("Done",{exact:true}).click();
  await page.locator("#practice-input").fill("Test dictation");
  await shot("home");
  await page.getByRole("button", {name:"Style",exact:true}).click();
  await page.getByRole("tab",{name:"Email"}).click();
  await page.getByRole("radio",{name:/Formal/}).click();
  assert.equal(await page.getByRole("radio",{name:/Formal/}).getAttribute("aria-checked"), "true");
  await shot("formal");
  await page.getByRole("button",{name:"Settings",exact:true}).click();
  await page.getByText("Browse all 39 themes").click();
  assert.equal(await page.locator(".theme-card").count(),40);
  await page.getByRole("radio",{name:"Liquid Glass",exact:true}).click();
  await page.locator('html[data-finish="liquid_glass"]').waitFor();
  await page.getByRole("button",{name:"Home",exact:true}).click();
  await page.locator("#practice-input").waitFor();
  await shot("glass");
  await page.setViewportSize({width:760, height:480});
  for (const name of ["Home", "Style", "Settings"]) {
    await page.getByRole("button",{name,exact:true}).click();
    assert.ok(await page.locator(".main-body").evaluate(el => el.scrollWidth <= el.clientWidth + 1), name + " overflow");
  }
  assert.deepEqual(errors, []);
  console.log("Passed setup, progress, retry, editor, Formal style, 39 presets, Liquid Glass and small window checks");
} finally {
  await browser?.close();
  await server.close();
}
