"""Text-to-Speech and optional LLM tone adaptation using GapGPT OpenAI-compatible API."""

from __future__ import annotations

import os
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

import httpx2
from openai import OpenAI

from voxora.config import API_BASE_URL, API_KEY, LLM_MODEL, TONES, TTS_MODEL


@dataclass(frozen=True)
class TtsResult:
    """Result returned by speech synthesis."""

    audio_path: Path
    spoken_text: str
    language: str
    tone: str
    voice: str


class TtsService:
    """Wrapper around OpenAI client configured for GapGPT TTS and LLM."""

    def __init__(
        self,
        base_url: str = API_BASE_URL,
        api_key: str = API_KEY,
        output_dir: Path | None = None,
    ) -> None:
        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            http_client=self._build_http_client(),
        )
        self._output_dir = output_dir or (Path(tempfile.gettempdir()) / "voxora_audio")
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._tone_descriptions = dict(TONES)

    @staticmethod
    def _build_http_client() -> httpx2.Client:
        """Create an httpx2 client while normalizing unsupported 'socks://' proxy schemes."""
        for key in (
            "ALL_PROXY",
            "all_proxy",
            "HTTP_PROXY",
            "http_proxy",
            "HTTPS_PROXY",
            "https_proxy",
        ):
            val = os.environ.get(key)
            if val and val.lower().startswith("socks://"):
                os.environ[key] = "socks5://" + val[len("socks://") :]

        try:
            return httpx2.Client(timeout=60.0)
        except (ValueError, ImportError):
            return httpx2.Client(trust_env=False, timeout=60.0)

    def _adapt_text_with_llm(self, text: str, language: str, tone: str) -> str:
        """Use the GapGPT chat model to adapt/translate text into the target language and tone."""
        tone_hint = self._tone_descriptions.get(tone, tone)
        completion = self._client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You prepare scripts for natural text-to-speech narration. "
                        f"Translate or rewrite the user's text into {language} using a {tone} tone "
                        f"({tone_hint}). Preserve the original meaning and return ONLY the final "
                        "spoken script with no quotes, markdown, or explanations."
                    ),
                },
                {"role": "user", "content": text},
            ],
            temperature=0.5,
        )
        adapted = (completion.choices[0].message.content or "").strip()
        return adapted or text

    def synthesize_speech(
        self,
        text: str,
        language: str,
        tone: str,
        voice: str = "alloy",
        adapt_text: bool = False,
    ) -> TtsResult:
        """Convert text into an MP3 audio file using gpt-4o-mini-tts."""
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Input text cannot be empty.")

        spoken_text = (
            self._adapt_text_with_llm(cleaned, language, tone)
            if adapt_text
            else cleaned
        )

        tone_hint = self._tone_descriptions.get(tone, tone)
        instructions = (
            f"Speak clearly in {language}. "
            f"Use a {tone} tone: {tone_hint} "
            "Maintain natural pacing and studio audio clarity."
        )

        speech_file = self._output_dir / f"voxora_{uuid.uuid4().hex[:10]}.mp3"
        with self._client.audio.speech.with_streaming_response.create(
            model=TTS_MODEL,
            voice=voice,
            input=spoken_text,
            instructions=instructions,
        ) as response:
            response.stream_to_file(speech_file)

        if not speech_file.exists() or speech_file.stat().st_size == 0:
            raise RuntimeError("API returned an empty audio file.")

        return TtsResult(
            audio_path=speech_file,
            spoken_text=spoken_text,
            language=language,
            tone=tone,
            voice=voice,
        )
