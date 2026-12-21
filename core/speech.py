"""Offline Windows desktop voices. Transcript data only travels over stdin."""
import json
import subprocess
import threading

_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.Encoding]::UTF8
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice = $synth.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq ($request.language -split "-")[0]
    } | Select-Object -First 1
    if ($voice) { $synth.SelectVoice($voice.VoiceInfo.Name) }
    if ($request.wav) { $synth.SetOutputToWaveFile($request.wav) }
    $synth.Speak([string]$request.text)
} finally { $synth.Dispose() }
"""


class Speaker:
    def __init__(self):
        self._lock = threading.RLock()
        self._process = None

    @property
    def playing(self):
        with self._lock:
            return self._process is not None and self._process.poll() is None

    def stop(self):
        with self._lock:
            if self._process and self._process.poll() is None:
                self._process.terminate()
            self._process = None

    def speak(self, text, language="en", *, wav=None, wait=False, on_error=None):
        """Replace current playback. Use wait=True for command-line callers."""
        if not text.strip():
            return
        payload = json.dumps(dict(text=text, language=language, wav=wav)).encode()
        with self._lock:
            self.stop()
            proc = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self._process = proc

        def finish():
            try:
                proc.communicate(payload)
            finally:
                with self._lock:
                    current = self._process is proc
                    if current:
                        self._process = None
            if current and proc.returncode:
                error = "Windows speech failed. Check your desktop voices and audio device."
                if wait:
                    raise RuntimeError(error)
                if on_error:
                    on_error(error)
                else:
                    print(error)

        if wait:
            finish()
        else:
            threading.Thread(target=finish, daemon=True, name="speech").start()


speaker = Speaker()
