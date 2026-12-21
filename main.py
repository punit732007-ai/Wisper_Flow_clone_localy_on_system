"""
LocalWhisper Pro v3.3 — Main Entrypoint & Coordinator
Orchestrates Audio Capture, Faster-Whisper GPU Inference, Multi-Mode AI Refiner,
Direct Win32/Clipboard Pasting, Real-time HUD Visualizer, Dynamic 35+ Aesthetic Themes Studio,
Settings, and System Tray.
"""

import os
import sys

if sys.argv[1:] == ["--self-test"]:
    import tempfile
    _test_profile = tempfile.TemporaryDirectory()
    os.environ["USERPROFILE"] = _test_profile.name
    os.environ["HF_HUB_OFFLINE"] = "1"

# Suppress harmless HuggingFace symlinks warning on Windows
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

# Force UTF-8 encoding for Windows terminals to prevent UnicodeEncodeError crashes
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import time
import ctypes
import threading
from dataclasses import asdict
from tkinter import messagebox
from core.speech import speaker
from core.languages import LANGUAGES
from core.pipeline import process_audio

from config import config
from core.audio_engine import AudioEngine
from core.windows_dictation import WindowsDictation, RecognitionError
from core.online_dictation import OnlineDictation, PROVIDERS
from core.ai_refiner import ai_refiner
from core.paster import paste_text
from core.history_manager import history_manager
from core.sound_effects import play_start, play_stop, play_success, play_error
from core.hotkey_manager import HotkeyManager
from ui.floating_hud import FloatingHUD
from ui.settings_window import SettingsWindow
from ui.history_window import HistoryWindow
from ui.theme_window import ThemeWindow
from ui.tray_icon import SystemTray
from ui.studio import Studio, welcome
from core.local_models import Parakeet
from ui.theme_engine import theme_manager
from ui.theme_applicator import theme_applicator


def make_transcriber():
    if config.get("speech_engine") == "parakeet":
        return Parakeet()
    if config.get("speech_engine") in PROVIDERS:
        return OnlineDictation(config.get("speech_engine"))
    if config.get("speech_engine") != "whisper":
        return WindowsDictation()
    from core.transcriber import Transcriber
    return Transcriber()


class LocalWhisperApp:
    """Master application coordinator."""

    def __init__(self):
        self.audio = AudioEngine()
        self.transcriber = make_transcriber()
        self._engine = config.get("speech_engine")
        self._studio_capture = False
        self._pending_reload = False
        self.is_processing = False
        self._session = 0

        # UI Windows
        self.hud = FloatingHUD(
            on_toggle_recording=self.toggle_recording,
            on_cycle_mode=self.cycle_mode,
            on_open_settings=self.open_settings,
            on_open_history=self.open_history,
            on_open_themes=self.open_themes,
            on_quit=self.shutdown,
        )

        self.theme_win = ThemeWindow(
            parent_root=self.hud.root,
            on_theme_changed=self.on_theme_changed,
        )

        self.settings_win = SettingsWindow(
            parent_root=self.hud.root,
            on_settings_changed=self.reload_settings,
            on_open_themes=self.open_themes,
        )

        self.history_win = HistoryWindow(
            parent_root=self.hud.root,
        )

        self.tray = SystemTray(
            on_open_app=lambda: self.hud.schedule(self.studio.show),
            on_toggle_hud=self._toggle_hud_visibility,
            on_open_settings=self.open_settings,
            on_open_themes=self.open_themes,
            on_open_history=self.open_history,
            on_cycle_mode=self.cycle_mode,
            on_quit=self.shutdown,
        )

        self.hotkeys = HotkeyManager(
            on_start_record=lambda: self.hud.schedule(self.start_recording),
            on_stop_record=lambda: self.hud.schedule(self.stop_and_process),
            on_toggle_record=lambda: self.hud.schedule(self.toggle_recording),
            on_cycle_mode=self.cycle_mode,
            on_cancel_record=lambda: self.hud.schedule(self.cancel_recording),
        )

        # Register UI windows with ThemeApplicator for seamless live recoloring
        theme_applicator.register_hud(self.hud)
        theme_applicator.register_settings(self.settings_win)
        theme_applicator.register_history(self.history_win)
        theme_applicator.register_root(self.hud.root)

        # Apply saved layout and theme
        initial_layout = config.get("hud_layout", "compact_pill")
        self.hud.set_layout(initial_layout)
        theme_applicator.apply_current_theme()
        self.studio = Studio(self)
        self.hud._context_menu.insert_command(0, label="Open LocalWhisper", command=self.studio.show)

    # ── Startup & Initialization ─────────────────────────────────

    def run(self) -> None:
        """Initialize background workers and start UI event loop."""
        print("[LocalWhisper Pro] Starting v4.0 with 35+ Aesthetic Themes...")

        # 1. Start global hotkeys
        self.hotkeys.start()

        # 2. Start system tray
        self.tray.start()

        # 3. Load Whisper model and check AI backend in parallel background threads
        threading.Thread(target=self._init_models, daemon=True, name="model-loader").start()

        # 4. Start Tkinter event loop (blocks main thread)
        self.hud.run()

    def _init_models(self) -> None:
        """Load Whisper and AI refiner in background."""
        t0 = time.perf_counter()
        try:
            self.transcriber.load_model()
            if config.get("ai_backend") != "none":
                ai_refiner.check_backend_status()
            elapsed = time.perf_counter() - t0
            print(f"[LocalWhisper Pro] All systems initialized in {elapsed:.1f}s — Ready!")
            print(f"[LocalWhisper Pro] Press or hold '{config.get('hotkey', 'ctrl+space')}' to dictate!")
            self.hud.schedule(self.hud.set_state, "ready")
            self.hud.schedule(self.studio.report, "Ready. Click the microphone or press F8.")
        except Exception as exc:
            if isinstance(exc, (RecognitionError, ImportError)):
                self.hud.schedule(messagebox.showwarning, "Dictation", str(exc))
            self.hud.schedule(self.studio.report, "Engine unavailable. Choose another in Settings → Speech.", True)
            print(f"[LocalWhisper Pro] Initialization error: {exc}")
            play_error()
            self.hud.schedule(self.hud.set_state, "error")

    # ── Recording Control ─────────────────────────────────────────

    def start_recording(self, in_studio=False) -> None:
        """Begin audio capture."""
        if self.is_processing or self.audio.is_recording or self.studio.busy:
            return

        if not self.transcriber.is_loaded and self.transcriber.is_loading:
            self.studio.report("Speech engine is still loading. Please wait.")
            return

        focused = self.studio.win.focus_get()
        self._studio_capture = in_studio or (focused is not None and focused.winfo_toplevel() == self.studio.win)
        self.studio.started = time.monotonic()
        self._session += 1
        session = self._session
        try:
            speaker.stop()
            play_start()
            self.hud.set_state("recording")
            self.audio.start(
                on_level=self._on_audio_level,
                on_silence_stop=lambda: self.hud.schedule(self._on_vad_silence, session),
            )
            self.studio.report("Listening… Click the microphone again to finish. Esc cancels.")
            if not self._studio_capture and config.get("show_indicator", True):
                self.hud.show()
            print("[Main] Recording started...")
        except Exception as e:
            self.studio.report("Microphone unavailable. Check Settings → Microphone.", True)
            print(f"[Main] Failed to start recording: {e}")
            play_error()
            self.hud.schedule(self.hud.set_state, "error")
            self.hud.root.after(1500, self._reset_status, session)

    def stop_and_process(self) -> None:
        """Stop audio capture and process through transcription & AI pipeline."""
        if not self.audio.is_recording or self.is_processing:
            return

        self.is_processing = True
        play_stop()
        self.hud.set_state("processing")

        try:
            audio_data = self.audio.stop()
            duration = len(audio_data) / config.get("sample_rate", 16000)
            self.studio.draw()
            self.studio.report("Transcribing…")
            self._process(audio_data, duration)
        except Exception:
            self._finish("error")
            raise

    def process_file(self, data):
        if self.is_processing or self.audio.is_recording:
            return
        self.is_processing = True
        self._studio_capture = True
        self.studio.report("Transcribing file…")
        self._process(data, len(data) / 16000)

    def _process(self, data, duration):
        threading.Thread(target=self._pipeline_worker,
                         args=(data, duration, config.get("current_mode"), config.get("translation_target")),
                         daemon=True, name="pipeline-worker").start()

    def cancel_recording(self) -> None:
        """Discard current recording without processing."""
        speaker.stop()
        if self.audio.is_recording:
            self.audio.stop()
            play_error()
            if self._pending_reload:
                self._reload_engine()
            self.studio.draw()
            self.studio.report("Recording cancelled.")
            print("[Main] Recording cancelled.")
            self.hud.schedule(self.hud.set_state, "ready")

    def toggle_recording(self) -> None:
        """Toggle between recording and processing states."""
        if self.audio.is_recording:
            self.stop_and_process()
        else:
            self.start_recording()

    def _on_vad_silence(self, session) -> None:
        """Triggered automatically by AudioEngine when silence duration is reached in VAD mode."""
        if session != self._session:
            return
        print("[Main] VAD silence detected — auto-stopping recording...")
        self.stop_and_process()

    def _on_audio_level(self, rms: float, bands: list) -> None:
        """Forward audio levels to HUD visualizer widget."""
        self.studio.level = rms
        self.hud.update_audio_levels(rms, bands)

    # ── Pipeline Worker ───────────────────────────────────────────

    def _pipeline_worker(self, audio_data, duration_sec, mode=None, target=None):
        state = "ready"
        try:
            result = process_audio(self.transcriber, audio_data, duration_sec, mode=mode, target=target)
            if result is None:
                self.hud.schedule(self.studio.report, "No speech detected. Check the input in Settings → Microphone.", True)
                if not self._studio_capture:
                    self.hud.schedule(self.studio.show)
                return
            entry = asdict(result)
            warning = entry.pop("warning")
            history_manager.add_entry(**entry)
            local = getattr(self, "_studio_capture", False)
            if hasattr(self, "studio"):
                self.hud.schedule(self.studio.received, result, local)
            if warning:
                self.hud.schedule(messagebox.showwarning, "Translation", warning + " Original saved in History.")
                state = "error"
                return

            if not local:
                paste_text(result.refined_text)
            state = "success"
            play_success()
            if not local and config.get("read_aloud", False):
                try:
                    speaker.speak(result.refined_text, result.output_language,
                                  on_error=lambda msg: self.hud.schedule(messagebox.showwarning, "Speech", msg))
                except OSError as exc:
                    self.hud.schedule(messagebox.showwarning, "Speech", str(exc))
        except Exception as exc:
            if isinstance(exc, RecognitionError):
                self.hud.schedule(messagebox.showwarning, "Dictation", str(exc))
            if hasattr(self, "studio"):
                self.hud.schedule(self.studio.show)
                self.hud.schedule(self.studio.report, "Processing failed. Check the speech engine and History.", True)
            print(f"[Pipeline] Processing failed: {type(exc).__name__}")
            state = "error"
        finally:
            self.hud.schedule(self._finish, state)

    def _finish(self, state):
        self.is_processing = False
        self.hud.set_state(state)
        if self.studio.win.winfo_viewable():
            self.hud.hide()
        if getattr(self, "_pending_reload", False):
            self._reload_engine()
        if state == "error":
            play_error()
        if state != "ready":
            self.hud.root.after(1200, self._reset_status, self._session)

    def _reset_status(self, session):
        if session == self._session and not self.audio.is_recording and not self.is_processing:
            self.hud.set_state("ready")

    # ── UI Actions & Navigation ───────────────────────────────────

    def cycle_mode(self) -> None:
        """Cycle to next dictation mode."""
        new_mode = config.cycle_next_mode()
        mode_info = config.current_mode_info
        self.hud.schedule(self.hud._apply_state_style)
        print(f"[Main] Switched to mode: {mode_info.get('name', new_mode)} ({mode_info.get('badge', '')})")

    def speech_settings(self):
        self.settings_win.show()
        self.settings_win.notebook.select(2)

    def open_settings(self) -> None:
        """Open the graphical settings dialog."""
        self.hud.schedule(self.settings_win.show)

    def open_themes(self) -> None:
        """Open the interactive Themes & Appearance studio."""
        self.hud.schedule(self.theme_win.show)

    def on_theme_changed(self) -> None:
        """Notify application components when a theme is switched."""
        print(f"[Main] Theme switched to: {theme_manager.current_theme.get('name')}")
        self.hud.schedule(self.hud._apply_state_style)

    def open_history(self) -> None:
        """Open the transcript history drawer."""
        self.hud.schedule(self.history_win.show)

    def reload_settings(self) -> None:
        """Apply dynamic configuration changes without restart."""
        print("[Main] Reloading updated configuration...")
        self.hotkeys.rebind()
        self.studio.refresh()
        self.studio.target.set(LANGUAGES.get(config.get("translation_target"), "English"))
        self.studio.auto.set(config.get("read_aloud", False))
        self.hud.schedule(self.hud._apply_state_style)
        if self.is_processing or self.audio.is_recording:
            self._pending_reload = True
        else:
            self._reload_engine()

    def _reload_engine(self):
        self._pending_reload = False
        if self._engine != config.get("speech_engine") or self._engine in PROVIDERS:
            try:
                replacement = make_transcriber()
            except ImportError:
                config.set("speech_engine", self._engine)
                messagebox.showwarning("Whisper", "Install requirements.txt to enable Whisper.")
                return
            if isinstance(self.transcriber, WindowsDictation):
                self.transcriber.close()
            self.transcriber = replacement
            self._engine = config.get("speech_engine")
        threading.Thread(target=self._init_models, daemon=True, name="engine-loader").start()

    def _toggle_hud_visibility(self) -> None:
        """Show or hide the floating HUD from system tray."""
        if self.hud.root.winfo_viewable():
            self.hud.schedule(self.hud.hide)
        else:
            self.hud.schedule(self.hud.show)

    def shutdown(self) -> None:
        """Gracefully shut down all subsystems."""
        print("[LocalWhisper Pro] Shutting down...")
        speaker.stop()
        if isinstance(self.transcriber, WindowsDictation):
            self.transcriber.close()
        self.hotkeys.stop()
        self.tray.stop()
        if self.audio.is_recording:
            self.audio.stop()
        try:
            self.hud.root.quit()
            self.hud.root.destroy()
        except Exception:
            pass
        import os
        os._exit(0)


def self_test():
    """Installed-binary check with an isolated profile, no microphone or network."""
    import numpy as np
    from core.local_models import format_local
    from core.transcriber import Transcriber
    config.update(dict(speech_engine="parakeet", whisper_model="small", whisper_device="cpu",
                       whisper_compute_type="int8", ai_backend="none"))
    app = LocalWhisperApp()
    try:
        app.hud.root.update()
        pcm = np.random.default_rng(1).normal(0, .002, 16000).astype("float32")
        app.transcriber.transcribe(pcm)
        Transcriber().transcribe(pcm)
        value = format_local("Please send the notes.")
        if not value or "[end of text]" in value:
            raise RuntimeError("Formatter test failed")
        app.studio.replace("Desktop test")
        if app.studio.text() != "Desktop test":
            raise RuntimeError("Editor test failed")
    finally:
        app.hud.root.destroy()


def main():
    if sys.argv[1:] == ["--self-test"]:
        try:
            self_test()
        except Exception:
            import traceback
            from pathlib import Path
            Path(tempfile.gettempdir(), "LocalWhisper-self-test.log").write_text(traceback.format_exc(), encoding="utf8")
            sys.exit(1)
        return
    if sys.platform == "win32":
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateEventW.restype = ctypes.c_void_p
        event = api.CreateEventW(None, False, False, "Local\\LocalWhisperDesktop4")
        if ctypes.get_last_error() == 183:
            api.SetEvent(ctypes.c_void_p(event))
            return
    if getattr(sys, "frozen", False) and not config.get("desktop_v4_initialized"):
        if not welcome():
            return
    app = LocalWhisperApp()
    if sys.platform == "win32" and event:
        def check_launch():
            if api.WaitForSingleObject(ctypes.c_void_p(event), 0) == 0:
                app.studio.show()
            app.hud.root.after(250, check_launch)
        check_launch()
    app.run()


if __name__ == "__main__":
    main()
