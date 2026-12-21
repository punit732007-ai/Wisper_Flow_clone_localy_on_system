"""Explicit, single-request speech transcription with a user-selected provider."""
import os
import requests

from config import config
from core.windows_dictation import RecognitionError, wav_bytes


PROVIDERS = {
    "groq": ("Groq", "https://api.groq.com/openai/v1/audio/transcriptions",
             ("whisper-large-v3-turbo", "whisper-large-v3")),
    "openai": ("OpenAI", "https://api.openai.com/v1/audio/transcriptions", ("gpt-transcribe",)),
}


def provider_key(provider, value=None):
    if value is None:
        value = config.get(provider + "_speech_api_key", "")
    return value.strip() or os.getenv(provider.upper() + "_API_KEY", "").strip()


class OnlineDictation:
    is_loading = False

    def __init__(self, provider):
        self.provider = provider
        self.name, self.endpoint, models = PROVIDERS[provider]
        selected = config.get(provider + "_speech_model")
        self.model_name = selected if selected in models else models[0]
        self.is_loaded = False

    def load_model(self, force=False):
        if not provider_key(self.provider):
            raise RecognitionError(f"Enter your {self.name} API key under Settings → Speech.")
        self.is_loaded = True

    def transcribe(self, audio):
        self.load_model()
        if len(audio) * 2 + 44 > 25_000_000:
            raise RecognitionError("Recording exceeds 25 MB. Use a shorter recording or offline mode.")
        language = config.get("online_language")
        data = {"model": self.model_name}
        if language:
            data["language"] = language
        try:
            response = requests.post(
                self.endpoint,
                headers={"Authorization": "Bearer " + provider_key(self.provider)},
                files={"file": ("speech.wav", wav_bytes(audio), "audio/wav")},
                data=data, timeout=(5, 90), allow_redirects=False,
            )
        except requests.RequestException:
            raise RecognitionError(f"{self.name} connection failed. Check your network.") from None
        if response.status_code != 200:
            reason = {401: "Check your API key.", 403: "Check your account permissions.",
                      429: "Check your rate limit or balance.", 413: "Try a shorter recording."}
            raise RecognitionError(f"{self.name} HTTP {response.status_code}. "
                                   + reason.get(response.status_code, "Check your model and account."))
        try:
            result = response.json()
            text = result["text"].strip()
        except (TypeError, KeyError, ValueError, AttributeError):
            raise RecognitionError(f"{self.name} returned an invalid transcript.") from None
        return text, language or result.get("language") or "auto", 1.0
