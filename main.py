"""
LocalWhisper Pro v3.3 — Main Entrypoint & Coordinator
Orchestrates Audio Capture, Faster-Whisper GPU Inference, Multi-Mode AI Refiner,
Direct Win32/Clipboard Pasting, Real-time HUD Visualizer, Dynamic 35+ Aesthetic Themes Studio,
Settings, and System Tray.
"""

import os
import sys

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
import threading
from dataclasses import asdict
from tkinter import messagebox
from core.speech import speaker
from core.pipeline import process_audio

from config import config
from core.audio_engine import AudioEngine
from core.transcriber import Transcriber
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
from ui.theme_engine import theme_manager
from ui.theme_applicator import theme_applicator


class LocalWhisperApp:
    """Master application coordinator."""

    def __init__(self):
        self.audio = AudioEngine()
        self.transcriber = Transcriber()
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

    # ── Startup & Initialization ─────────────────────────────────

    def run(self) -> None:
        """Initialize background workers and start UI event loop."""
        print("[LocalWhisper Pro] Starting v3.3 with 35+ Aesthetic Themes...")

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
            ai_refiner.check_backend_status()
            elapsed = time.perf_counter() - t0
            print(f"[LocalWhisper Pro] All systems initialized in {elapsed:.1f}s — Ready!")
            print(f"[LocalWhisper Pro] Press or hold '{config.get('hotkey', 'ctrl+space')}' to dictate!")
            self.hud.schedule(self.hud.set_state, "ready")
        except Exception as exc:
            print(f"[LocalWhisper Pro] Initialization error: {exc}")
            play_error()
            self.hud.schedule(self.hud.set_state, "error")

    # ── Recording Control ─────────────────────────────────────────

    def start_recording(self) -> None:
        """Begin audio capture."""
        if self.is_processing or self.audio.is_recording:
            return

        if not self.transcriber.is_loaded and self.transcriber.is_loading:
            print("[Main] Whisper model is still loading, please wait...")
            return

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
            print("[Main] Recording started...")
        except Exception as e:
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
            threading.Thread(
                target=self._pipeline_worker,
                args=(audio_data, duration, config.get("current_mode"), config.get("translation_target")),
                daemon=True, name="pipeline-worker",
            ).start()
        except Exception:
            self._finish("error")
            raise

    def cancel_recording(self) -> None:
        """Discard current recording without processing."""
        speaker.stop()
        if self.audio.is_recording:
            self.audio.stop()
            play_error()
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
        self.hud.update_audio_levels(rms, bands)

    # ── Pipeline Worker ───────────────────────────────────────────

    def _pipeline_worker(self, audio_data, duration_sec, mode=None, target=None):
        state = "ready"
        try:
            result = process_audio(self.transcriber, audio_data, duration_sec, mode=mode, target=target)
            if result is None:
                return
            entry = asdict(result)
            warning = entry.pop("warning")
            history_manager.add_entry(**entry)
            if warning:
                self.hud.schedule(messagebox.showwarning, "Translation", warning + " Original saved in History.")
                state = "error"
                return

            paste_text(result.refined_text)
            state = "success"
            play_success()
            if config.get("read_aloud", False):
                try:
                    speaker.speak(result.refined_text, result.output_language,
                                  on_error=lambda msg: self.hud.schedule(messagebox.showwarning, "Speech", msg))
                except OSError as exc:
                    self.hud.schedule(messagebox.showwarning, "Speech", str(exc))
        except Exception as exc:
            print(f"[Pipeline] Processing failed: {type(exc).__name__}")
            state = "error"
        finally:
            self.hud.schedule(self._finish, state)

    def _finish(self, state):
        self.is_processing = False
        self.hud.set_state(state)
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
        self.hud.schedule(self.hud._apply_state_style)
        # Reload whisper model if changed
        threading.Thread(target=lambda: self.transcriber.load_model(force=False), daemon=True).start()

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


def main():
    app = LocalWhisperApp()
    app.run()


if __name__ == "__main__":
    main()
