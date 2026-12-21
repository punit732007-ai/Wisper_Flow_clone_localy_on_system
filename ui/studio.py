"""Main desktop workspace. The floating HUD remains available for other apps."""
import math
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from PIL import ImageTk
from config import config
from core.ai_refiner import ai_refiner, TranslationError
from core.languages import LANGUAGES
from core.speech import speaker
from ui.brand import mark

BG, PANEL, FIELD = "#10121b", "#191d2b", "#252b3d"
FG, MUTED, MINT, RED = "#f4f6ff", "#adb6cf", "#75ebcb", "#ff8496"


def label(parent, text, size=10, color=FG, bold=False, **kwargs):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, bd=0,
                    font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs)


def button(parent, text, command, primary=False):
    return tk.Button(parent, text=text, command=command, relief="flat", bd=0,
                     bg=MINT if primary else FIELD, fg=BG if primary else FG,
                     activebackground="#a3fbe5" if primary else "#38435c",
                     activeforeground=BG if primary else FG, padx=13, pady=7,
                     font=("Segoe UI", 10, "bold" if primary else "normal"), cursor="hand2")


class Studio:
    def __init__(self, app):
        self.app = app
        self.win = w = tk.Toplevel(app.hud.root, bg=BG)
        w.title("LocalWhisper")
        w.geometry("890x710")
        w.minsize(740, 630)
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.icon = ImageTk.PhotoImage(mark(64), master=w)
        w.iconphoto(False, self.icon)
        self.logo = ImageTk.PhotoImage(mark(34), master=w)
        self.busy = False
        self.level = 0
        self.started = 0
        self.source = tk.StringVar(w, "Auto")
        self.target = tk.StringVar(w, LANGUAGES.get(config.get("translation_target"), "English"))
        self.auto = tk.BooleanVar(w, config.get("read_aloud", False))
        self.languages = {v: k for k, v in LANGUAGES.items()}
        header = tk.Frame(w, bg=BG)
        header.pack(fill="x", padx=26, pady=(19, 15))
        label(header, "", image=self.logo).pack(side="left")
        label(header, "LocalWhisper", 16, bold=True).pack(side="left", padx=10)
        for name, fn in (("Settings", app.open_settings), ("Themes", app.open_themes),
                         ("History", app.open_history), ("Mini mode", self.mini)):
            button(header, name, fn).pack(side="right", padx=(6, 0))

        nav = tk.Frame(w, bg=BG)
        nav.pack(fill="x", padx=26, pady=(0, 12))
        for section in ("Insights", "Dictionary", "Snippets", "Style", "Models"):
            button(nav, section, lambda tab=section: self.tools(tab)).pack(side="left", padx=(0, 7))

        bottom = tk.Frame(w, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=26, pady=(12, 18))
        self.status = label(bottom, "Loading speech engine…", 10, MUTED, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        self.shortcut = label(bottom, "", 10, MINT)
        self.shortcut.pack(side="right")

        top = tk.Frame(w, bg=PANEL, padx=18, pady=13)
        top.pack(fill="x", padx=26)
        tools = tk.Frame(top, bg=PANEL)
        tools.pack(fill="x")
        self.engine = label(tools, "", 10, MINT, True)
        self.engine.pack(side="left")
        self.mode = button(tools, "", self.cycle)
        self.mode.pack(side="right")
        self.wave = tk.Canvas(top, bg=PANEL, height=123, highlightthickness=0, cursor="hand2")
        self.wave.pack(fill="x")
        self.wave.bind("<Button-1>", lambda e: self.record())
        self.wave.bind("<Configure>", lambda e: self.draw())
        self.action = label(top, "Start recording", 13, FG, True)
        self.action.configure(cursor="hand2")
        self.action.bind("<Button-1>", lambda e: self.record())
        self.action.pack()
        self.device = label(top, "", 9, MUTED)
        self.device.pack(pady=(4, 0))

        controls = tk.Frame(w, bg=BG)
        controls.pack(fill="x", padx=26, pady=(15, 12))
        label(controls, "From", 10, MUTED).pack(side="left", padx=(0, 7))
        self.picker(controls, self.source, ["Auto"] + sorted(self.languages))
        label(controls, "to", 10, MUTED).pack(side="left", padx=9)
        self.picker(controls, self.target, sorted(self.languages))
        button(controls, "Translate", self.translate, True).pack(side="left", padx=10)
        tk.Checkbutton(controls, text="Auto-play", variable=self.auto, bg=BG,
                       activebackground=BG, activeforeground=FG, fg=FG, selectcolor=FIELD,
                       font=("Segoe UI", 10), cursor="hand2").pack(side="right")

        area = tk.Frame(w, bg=PANEL, padx=17, pady=13)
        area.pack(fill="both", expand=True, padx=26)
        row = tk.Frame(area, bg=PANEL)
        row.pack(fill="x")
        label(row, "Transcript", 12, FG, True).pack(side="left")
        self.words = label(row, "0 words", 9, MUTED)
        self.words.pack(side="left", padx=12)
        for name, fn in (("Clear", self.clear), ("Copy", self.copy), ("Open file", self.open_file)):
            button(row, name, fn).pack(side="right", padx=(6, 0))
        footer = tk.Frame(area, bg=PANEL)
        footer.pack(side="bottom", fill="x")
        self.play = button(footer, "▶   Read aloud", self.read, True)
        self.play.pack(side="left")
        button(footer, "Save audio", self.save_audio).pack(side="left", padx=8)
        button(footer, "Save text", self.save_text).pack(side="left")
        self.undo = button(footer, "Original", self.restore)
        self.undo.pack(side="right")
        self.editor = tk.Text(area, bg=PANEL, fg=FG, insertbackground=MINT, selectbackground="#436182",
                              bd=0, highlightthickness=0, height=4, wrap="word", undo=True,
                              font=("Segoe UI", 13), spacing2=3)
        self.editor.pack(fill="both", expand=True, pady=12)
        self.hint = label(self.editor, "Speak, type or open a text or audio file…", 12, MUTED)
        self.hint.bind("<Button-1>", lambda _: self.editor.focus_set())
        self.editor.bind("<<Modified>>", self.changed)
        self.editor.bind("<FocusIn>", lambda _: self.hint.place_forget())
        self.editor.bind("<FocusOut>", self.changed)
        self.original = ""
        self.output_lang = None
        self.changed()
        self.refresh()
        self.tick()
        w.bind("<Control-o>", lambda _: self.open_file())
        w.bind("<Control-s>", lambda _: self.save_text())
        w.bind("<F8>", lambda _: self.record())
        self.show()

    def tools(self, section):
        from core.history_manager import history_manager
        dialog = tk.Toplevel(self.win, bg=BG, padx=24, pady=20)
        dialog.title("LocalWhisper · " + section)
        dialog.geometry("540x410")
        dialog.transient(self.win)
        label(dialog, section, 18, FG, True).pack(anchor="w", pady=(0, 12))
        if section == "Insights":
            entries = history_manager.get_entries(limit=500)
            words = sum(e.get("word_count", 0) for e in entries)
            seconds = sum(e.get("duration_sec", 0) for e in entries)
            for value, unit in [(len(entries), "dictations"), (words, "words"),
                                (round(seconds/60, 1), "minutes"),
                                (round(words*60/max(seconds, 1)), "words / min")]:
                label(dialog, f"{value}   {unit}", 15, MINT, True).pack(anchor="w", pady=6)
            label(dialog, "Based on your saved dictations.", 10, MUTED).pack(anchor="w", pady=12)
            return
        if section in ("Style", "Models"):
            smart = tk.BooleanVar(dialog, config.get("smart_format", False))
            fillers = tk.BooleanVar(dialog, config.get("remove_fillers", False))
            style = tk.StringVar(dialog, config.get("writing_style", "Original"))
            def apply():
                config.update(dict(smart_format=smart.get(), remove_fillers=fillers.get(),
                                   writing_style=style.get()))
                dialog.destroy()
            if section == "Models":
                label(dialog, "Parakeet TDT 0.6B v2   ·   English", 12, MINT, True).pack(anchor="w")
                label(dialog, "Whisper Small   ·   Multilingual", 12, MINT, True).pack(anchor="w", pady=6)
                button(dialog, "Choose speech engine", lambda: (dialog.destroy(), self.app.speech_settings())).pack(anchor="w", pady=6)
            else:
                row = tk.Frame(dialog, bg=BG)
                row.pack(fill="x")
                self.picker(row, style, ["Original", "Formal", "Casual", "Very casual", "Excited"])
            for name, var in (("Qwen3 0.6B · Utter Cleanup v2", smart), ("Remove filler words", fillers)):
                tk.Checkbutton(dialog, text=name, variable=var, bg=BG, fg=FG, selectcolor=FIELD,
                               activebackground=BG, activeforeground=FG,
                               font=("Segoe UI", 11)).pack(anchor="w", pady=5)
            label(dialog, "Formatting and style apply in Smart mode.", 10, MUTED).pack(anchor="w", pady=6)
            button(dialog, "Save", apply, True).pack(anchor="e", pady=8)
            return
        key = section.lower()
        example = "open ai = OpenAI" if key == "dictionary" else "my sign off = Kind regards, Alex"
        label(dialog, "One spoken phrase = replacement per line. Direct mode skips rules.",
              10, MUTED).pack(anchor="w")
        label(dialog, "Example   " + example, 10, MINT).pack(anchor="w", pady=6)
        box = tk.Text(dialog, bg=PANEL, fg=FG, insertbackground=MINT, relief="flat",
                      height=8, padx=10, pady=10, font=("Segoe UI", 11))
        box.pack(fill="both", expand=True, pady=10)
        box.insert("1.0", "\n".join(f"{k} = {v}" for k, v in config.get(key, {}).items()))
        def save_rules():
            rules = {}
            for line in box.get("1.0", "end").splitlines():
                if not line.strip():
                    continue
                name, _, value = line.partition("=")
                if not name.strip() or not value.strip():
                    messagebox.showwarning(section, "Each line needs a phrase and a replacement.", parent=dialog)
                    return
                rules[name.strip()] = value.strip()
            config.set(key, rules)
            dialog.destroy()
        button(dialog, "Save", save_rules, True).pack(anchor="e")

    def picker(self, parent, var, choices):
        control = tk.Menubutton(parent, textvariable=var, width=13, anchor="w", bg=FIELD,
                                fg=FG, activebackground=FIELD, activeforeground=MINT,
                                relief="flat", font=("Segoe UI", 10), indicatoron=True,
                                cursor="hand2", padx=9, pady=7)
        menu = tk.Menu(control, tearoff=False, bg=FIELD, fg=FG, activebackground="#355165",
                       activeforeground=FG)
        for choice in choices:
            menu.add_radiobutton(label=choice, variable=var, value=choice)
        control.config(menu=menu)
        control.pack(side="left")

    def show(self):
        self.app.hud.hide()
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    def close(self):
        if config.get("close_to_tray", True):
            self.win.withdraw()
            self.app.hud.show()
        else:
            self.app.shutdown()

    def mini(self):
        self.win.withdraw()
        self.app.hud.show()

    def cycle(self):
        self.app.cycle_mode()
        self.refresh()

    def refresh(self):
        key = config.get("speech_engine")
        name = {"parakeet": "Parakeet v2", "windows": "Windows Speech", "whisper": "Whisper " + config.get("whisper_model"),
                "groq": "Groq", "openai": "OpenAI"}.get(key, key)
        connection = "Online" if key in ("groq", "openai") else "Local"
        if config.get("ai_backend") != "none":
            connection += "   /   " + config.get("ai_backend")
        self.engine.config(text=f"●   {name}    ·    {connection}")
        self.device.config(text=config.get("mic_device_name") or "Default microphone")
        self.mode.config(text=config.current_mode_info["name"] + "   ↻")
        self.shortcut.config(text=config.get("hotkey").replace("+", " + ").title())

    def report(self, text, error=False):
        self.status.config(text=text, fg=RED if error else MUTED)

    def text(self):
        return self.editor.get("1.0", "end-1c").strip()

    def changed(self, event=None):
        self.editor.edit_modified(False)
        text = self.text()
        self.words.config(text=f"{len(text.split())} words")
        if text or self.win.focus_get() == self.editor:
            self.hint.place_forget()
        else:
            self.hint.place(x=0, y=0)

    def replace(self, text, language=None):
        self.editor.edit_separator()
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_separator()
        self.output_lang = language
        self.changed()

    def clear(self):
        self.replace("")
        self.original = ""

    def restore(self):
        if self.original:
            self.replace(self.original, self.languages.get(self.source.get()))
        else:
            self.report("Record or translate something first.")

    def copy(self):
        if self.text():
            self.win.clipboard_clear()
            self.win.clipboard_append(self.text())
            self.report("Copied to the clipboard.")

    def record(self):
        if self.busy or self.app.is_processing:
            return
        if self.app.audio.is_recording:
            self.app.stop_and_process()
        else:
            self.app.start_recording(in_studio=True)

    def draw(self):
        c = self.wave
        c.delete("all")
        x, y = c.winfo_width()//2, 62
        active = self.app.audio.is_recording
        color = RED if active else MINT
        for side in (-1, 1):
            for i in range(1, max(2, (x-68)//7)):
                p = i*7 / max(x-68, 1)
                height = (1-p)**.6 * (5+16*math.sin(p*9)**2+10*math.sin(i*4.8)**2)
                if active:
                    height = 2 + min(49, height*self.level*14*(1+.5*math.sin(i+time.monotonic()*12)))
                xx = x+side*(56+i*7)
                shade = tuple(int(a+(b-a)*p) for a,b in zip((111,234,205),(97,85,174)))
                c.create_line(xx,y-height,xx,y+height,fill="#%02x%02x%02x"%shade,
                              width=3,capstyle="round")
        for r, fill in ((54, "#263444"), (47, "#34515a"), (41, color)):
            c.create_oval(x-r,y-r,x+r,y+r, fill=fill, outline="")
        if active:
            c.create_rectangle(x-11,y-11,x+11,y+11,fill=BG,outline="")
        else:
            c.create_line(x,y-14,x,y,fill=BG,width=13,capstyle="round")
            c.create_arc(x-13,y-13,x+13,y+12,start=180,extent=180,style="arc",outline=BG,width=3)
            c.create_line(x,y+12,x,y+19,fill=BG,width=3)
            c.create_line(x-7,y+19,x+7,y+19,fill=BG,width=3)

    def tick(self):
        recording = self.app.audio.is_recording
        if recording:
            elapsed = int(time.monotonic()-self.started)
            self.action.config(text=f"Stop recording    {elapsed//60:02}:{elapsed%60:02}")
            self.draw()
        else:
            self.action.config(text="Working…" if self.app.is_processing or self.busy else "Start recording")
        self.play.config(text="■   Stop" if speaker.playing else "▶   Read aloud")
        self.win.after(85 if recording else 180, self.tick)

    def received(self, result, local):
        text = result.refined_text
        if local and self.text() and not result.warning:
            text = self.text() + "\n" + text
        self.original = result.raw_text
        self.replace(text, result.output_language)
        self.source.set(LANGUAGES.get(result.output_language, "Auto"))
        self.report(result.warning or f"Transcribed with {result.model_name}  ·  {result.duration_sec:.1f} s",
                    bool(result.warning))
        if local and self.auto.get() and not result.warning:
            self.read()

    def work(self, task, done, message):
        if self.busy or self.app.audio.is_recording or self.app.is_processing:
            self.report("Finish the current task first.")
            return
        self.busy = True
        self.report(message)

        def finish(result, error):
            self.busy = False
            if error:
                self.report(error, True)
            else:
                done(result)

        def worker():
            try:
                result = task()
            except Exception as exc:
                error = str(exc) if isinstance(exc, (TranslationError, RuntimeError)) else "Could not process this file or request."
                self.app.hud.schedule(finish, None, error)
            else:
                self.app.hud.schedule(finish, result, None)
        threading.Thread(target=worker, daemon=True).start()

    def translate(self):
        text = self.text()
        if not text:
            self.report("Type or record some text to translate.")
            return
        src = self.languages.get(self.source.get(), "auto")
        dest = self.languages[self.target.get()]
        if src == dest:
            self.report("Choose a different output language.")
            return
        if config.get("ai_backend") == "none":
            self.report("Choose a translation provider under Settings → AI Refiners.", True)
            self.app.open_settings()
            return

        def done(output):
            if self.text() != text:
                self.report("Text changed while translating. Translate again.", True)
                return
            self.original = text
            self.replace(output, dest)
            self.report("Translated into " + LANGUAGES[dest])
            if self.auto.get():
                speaker.stop()
                self.read()
        self.work(lambda: ai_refiner.refine(text, src, mode_key="translate", target=dest),
                  done, "Translating…")

    def read(self):
        if speaker.playing:
            speaker.stop()
            self.report("Playback stopped.")
            return
        if self.app.audio.is_recording or not self.text():
            self.report("Finish recording or enter text to read.")
            return
        lang = self.output_lang or self.languages.get(self.source.get(), "en")
        try:
            speaker.speak(self.text(), lang,
                          on_error=lambda msg: self.app.hud.schedule(self.report, msg, True))
            self.report("Playing with Windows speech.")
        except OSError:
            self.report("Unable to open Windows speech.", True)

    def open_file(self):
        filename = filedialog.askopenfilename(parent=self.win, filetypes=[
            ("Text or audio", "*.txt *.md *.wav *.mp3 *.m4a *.flac *.ogg")])
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() in (".txt", ".md"):
            try:
                self.original = path.read_text(encoding="utf-8-sig")
                self.replace(self.original)
                self.report("Opened " + path.name)
            except (OSError, UnicodeError):
                self.report("Choose a readable UTF-8 text file.", True)
            return
        if config.get("speech_engine") in ("groq", "openai") and not messagebox.askyesno(
                "Upload audio?", "Send this file to the selected online provider for transcription?", parent=self.win):
            return
        def decode():
            from faster_whisper.audio import decode_audio
            return decode_audio(str(path))
        self.work(decode, self.app.process_file, "Opening audio…")

    def save_text(self):
        if self.text():
            name = filedialog.asksaveasfilename(parent=self.win, defaultextension=".txt",
                                                filetypes=[("Text", "*.txt")])
            if name:
                try:
                    Path(name).write_text(self.text(), encoding="utf-8")
                    self.report("Saved text.")
                except OSError:
                    self.report("Could not save text.", True)

    def save_audio(self):
        text = self.text()
        if not text:
            self.report("Enter text to export speech.")
            return
        name = filedialog.asksaveasfilename(parent=self.win, defaultextension=".wav",
                                            filetypes=[("Wave audio", "*.wav")])
        if name:
            lang = self.output_lang or self.languages.get(self.source.get(), "en")
            self.work(lambda: speaker.speak(text, lang, wav=name, wait=True),
                      lambda _: self.report("Saved audio."), "Saving audio…")

def welcome():
    """First-run choices precede model loading, listeners and any network activity."""
    root = tk.Tk()
    root.title("LocalWhisper  •  Get started")
    root.config(bg=BG, padx=28, pady=22)
    root.resizable(False, False)
    logo = ImageTk.PhotoImage(mark(44), master=root)
    root.iconphoto(False, logo)
    label(root, "", image=logo).pack(anchor="w")
    label(root, "Choose your speech model", 20, FG, True).pack(anchor="w", pady=(10, 4))
    label(root, "All three options work offline. You can switch later in Models.", 10, MUTED).pack(anchor="w", pady=(0, 16))
    engine = tk.StringVar(root, "parakeet")
    smart = tk.BooleanVar(root, False)
    for key, title, detail in [
        ("parakeet", "Parakeet TDT 0.6B v2", "English dictation   ·   539 MB included"),
        ("whisper", "Whisper Small", "Hindi, English and other languages   ·   486 MB included"),
        ("windows", "Windows Speech", "Uses your installed Windows speech language")]:
        box = tk.Frame(root, bg=PANEL, padx=12, pady=8)
        box.pack(fill="x", pady=3)
        option = tk.Radiobutton(box, text=title, value=key, variable=engine, bg=PANEL, fg=FG,
                                activebackground=PANEL, activeforeground=MINT, selectcolor=BG,
                                font=("Segoe UI", 12, "bold"), cursor="hand2")
        option.pack(anchor="w")
        sub = label(box, detail, 10, MUTED)
        sub.pack(anchor="w", padx=26)
        for item in (box, sub):
            item.bind("<Button-1>", lambda e, value=key: engine.set(value))
    tk.Checkbutton(root, text="Smart formatting   ·   Qwen3 0.6B / Utter Cleanup v2",
                   variable=smart, bg=BG, fg=FG, activeforeground=MINT, activebackground=BG,
                   selectcolor=FIELD, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(16, 2))
    label(root, "Optional English cleanup. Runs locally and may add a few seconds.",
          9, MUTED).pack(anchor="w", padx=6)
    def start():
        config.update(dict(speech_engine=engine.get(), whisper_model="small",
                           whisper_language=None, whisper_beam_size=5, whisper_device="cpu",
                           whisper_compute_type="int8", current_mode="smart", ai_backend="none",
                           smart_format=smart.get(), desktop_v4_initialized=True))
        root.destroy()
    button(root, "Start dictating   →", start, True).pack(fill="x", pady=(19, 0))
    root.bind("<Return>", lambda e: start())
    root.mainloop()
    return config.get("desktop_v4_initialized", False)
