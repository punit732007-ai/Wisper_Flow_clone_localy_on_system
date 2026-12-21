"""Offline dictation via the installed Windows desktop speech recognizer."""
import base64
import io
import json
import queue
import subprocess
import threading
import wave

import numpy as np


class RecognitionError(RuntimeError):
    pass


# Keep the recognizer warm between utterances. Only PCM data crosses stdin.
_WORKER = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Speech
$installed = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
$info = $installed | Where-Object { $_.Culture.Name -eq [cultureinfo]::CurrentCulture.Name } | Select-Object -First 1
if (!$info) { $info = $installed | Select-Object -First 1 }
if (!$info) { exit 2 }
$r = New-Object System.Speech.Recognition.SpeechRecognitionEngine($info)
try {
    $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    [Console]::WriteLine($info.Culture.Name)
    while ($null -ne ($line = [Console]::ReadLine())) {
        $stream = [IO.MemoryStream]::new([Convert]::FromBase64String($line))
        try {
            $r.SetInputToWaveStream($stream)
            $parts = [Collections.Generic.List[string]]::new()
            while ($null -ne ($result = $r.Recognize())) {
                if ($result.Text) { $parts.Add($result.Text) }
            }
            [Console]::WriteLine((ConvertTo-Json -Compress -InputObject @{text=($parts -join ' ')}))
        } finally {
            $r.SetInputToNull()
            $stream.Dispose()
        }
    }
} finally { $r.Dispose() }
"""


def wav_bytes(audio):
    with io.BytesIO() as data:
        with wave.open(data, "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", ""))
            out.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        return data.getvalue()


def _reader(pipe, responses):
    with pipe:
        for line in pipe:
            responses.put(line)
    responses.put(None)


class WindowsDictation:
    def __init__(self):
        self._process = None
        self._lock = threading.RLock()
        self.is_loading = False
        self.culture = None
        self._fallback = None
        self._used_fallback = False

    @property
    def model_name(self):
        if self._used_fallback:
            return "Whisper small (offline recovery)"
        return f"Windows Speech ({self.culture})"

    @property
    def is_loaded(self):
        return self._process is not None and self._process.poll() is None and bool(self.culture)

    def close(self):
        with self._lock:
            proc, self._process = self._process, None
            self.culture = None
            if proc:
                if proc.poll() is None:
                    proc.terminate()
                proc.stdin.close()
                proc.wait(timeout=3)

    def _receive(self, timeout):
        try:
            response = self._responses.get(timeout=timeout)
        except queue.Empty:
            self.close()
            raise RecognitionError("Windows Speech timed out. Please try again.") from None
        if not response:
            self.close()
            raise RecognitionError("Windows Speech is unavailable. Check your installed Windows "
                                   "speech languages or choose Whisper in Settings → Speech.")
        return response.decode("utf-8-sig").strip()

    def load_model(self, force=False):
        with self._lock:
            if self.is_loaded and not force:
                return
            self.close()
            self.is_loading = True
            try:
                self._responses = queue.Queue()
                self._process = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _WORKER],
                    creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                )
                threading.Thread(target=_reader, args=(self._process.stdout, self._responses),
                                 daemon=True, name="windows-speech-reader").start()
                self.culture = self._receive(15)
                print(f"[Dictation] {self.model_name} ready")
            finally:
                self.is_loading = False

    def transcribe(self, audio):
        self._used_fallback = False
        if not len(audio) or np.max(np.abs(audio)) < .001:
            return "", "en", 1.0
        try:
            text, language, probability = self._recognize(audio)
            if text:
                return text, language, probability
        except (RecognitionError, OSError):
            # A crashed worker is transient. Retry the same buffered recording.
            self.close()
            try:
                text, language, probability = self._recognize(audio)
                if text:
                    return text, language, probability
            except (RecognitionError, OSError):
                pass

        # No downloads, network, settings mutations or cloud fallback.
        try:
            if self._fallback is None:
                from faster_whisper import WhisperModel
                from core.transcriber import model_path
                self._fallback = WhisperModel(model_path("small"), device="cpu", compute_type="int8",
                                              local_files_only=True)
            segments, info = self._fallback.transcribe(audio, beam_size=1, vad_filter=True)
            text = "".join(segment.text for segment in segments).strip()
            self._used_fallback = True
            return text, info.language, info.language_probability
        except Exception as exc:
            raise RecognitionError("No speech recognized. Check the microphone meter or "
                                   "choose a downloaded model under Settings → Speech.") from exc

    def _recognize(self, audio):
        with self._lock:
            self.load_model()
            lang = self.culture.split("-")[0]
            if not len(audio) or not np.any(audio):
                return "", lang, 1.0
            try:
                self._process.stdin.write(base64.b64encode(wav_bytes(audio)) + b"\n")
                self._process.stdin.flush()
                result = json.loads(self._receive(15 + len(audio) / 8000))
                return result["text"].strip(), lang, 1.0
            except (OSError, ValueError, KeyError) as exc:
                self.close()
                raise RecognitionError("Windows Speech stopped. Try recording again.") from exc
