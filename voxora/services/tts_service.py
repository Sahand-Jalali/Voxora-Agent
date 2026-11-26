"""Text-to-Speech and optional LLM tone adaptation using GapGPT OpenAI-compatible API."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx2
from openai import OpenAI

from voxora.config import (
    API_BASE_URL,
    API_KEY,
    LANGUAGES,
    LLM_MODEL,
    PROJECT_ROOT,
    TONES,
    TTS_MODEL,
    VOICES,
)
from voxora.services.document_service import extract_document_text

MAX_TTS_CHUNK_CHARS = 2000


@dataclass(frozen=True)
class TtsResult:
    """Result returned by speech synthesis."""

    audio_path: Path
    spoken_text: str
    language: str
    tone: str
    voice: str


@dataclass(frozen=True)
class VoiceProfile:
    """LLM-recommended language, tone, and voice for a document."""

    language: str
    tone: str
    voice: str
    reason: str = ""


@dataclass(frozen=True)
class DocumentTtsResult:
    """Result returned by full-document speech synthesis."""

    audio_path: Path
    spoken_text: str
    language: str
    tone: str
    voice: str
    reason: str
    source_path: Path
    chunks_count: int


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

    @staticmethod
    def _sample_document_text(text: str, max_chars: int = 3600) -> str:
        """Build a representative sample of a document for LLM profile analysis."""
        if len(text) <= max_chars:
            return text
        part = max_chars // 3
        mid_start = max(0, (len(text) - part) // 2)
        return (
            f"{text[:part].strip()}\n...\n"
            f"{text[mid_start : mid_start + part].strip()}\n...\n"
            f"{text[-part:].strip()}"
        )

    @staticmethod
    def _parse_json_object(raw: str) -> dict[str, object]:
        """Parse a JSON object from an LLM response, tolerating code fences."""
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        raise ValueError("LLM response did not contain a valid JSON object.")

    @staticmethod
    def _normalize_language(raw_language: str) -> str:
        """Map detected language name to configured LANGUAGES keys when applicable."""
        candidate = raw_language.strip()
        if not candidate:
            return "English"

        aliases = {
            "farsi": "Persian",
            "persian (farsi)": "Persian",
            "english (us)": "English",
            "en": "English",
            "fa": "Persian",
        }
        lowered = candidate.lower()
        if lowered in aliases:
            return aliases[lowered]

        for label, key in LANGUAGES:
            if lowered == key.lower() or lowered == label.lower():
                return key
        return candidate

    @staticmethod
    def _normalize_tone(raw_tone: str) -> str:
        """Validate LLM-selected tone against supported TONES."""
        lowered = raw_tone.strip().lower()
        for tone, _ in TONES:
            if lowered == tone.lower():
                return tone
        return "Professional"

    @staticmethod
    def _normalize_voice(raw_voice: str) -> str:
        """Validate LLM-selected voice ID against supported VOICES."""
        lowered = raw_voice.strip().lower()
        for voice_id, _ in VOICES:
            if lowered == voice_id.lower():
                return voice_id
        return "alloy"

    @staticmethod
    def split_text_into_chunks(text: str, max_chars: int = MAX_TTS_CHUNK_CHARS) -> list[str]:
        """Split full text into TTS-safe chunks without losing content."""
        cleaned = text.strip()
        if not cleaned:
            return []
        if len(cleaned) <= max_chars:
            return [cleaned]

        chunks: list[str] = []
        remaining = cleaned
        separators = ("\n\n", "\n", ". ", "! ", "? ", "؟ ", "؛ ", "。", " ")

        while len(remaining) > max_chars:
            window = remaining[:max_chars]
            split_at = -1
            for sep in separators:
                idx = window.rfind(sep)
                if idx > max_chars // 3:
                    split_at = idx + len(sep)
                    break

            if split_at <= 0:
                split_at = max_chars

            chunk = remaining[:split_at].strip()
            if chunk:
                chunks.append(chunk)
            remaining = remaining[split_at:].strip()

        if remaining:
            chunks.append(remaining)
        return chunks

    @staticmethod
    def _build_project_audio_path(source_path: Path, target_dir: Path) -> Path:
        """Choose a collision-safe MP3 filename in the target directory."""
        safe_stem = re.sub(r"[^\w\-]+", "_", source_path.stem, flags=re.UNICODE).strip("_")
        if not safe_stem:
            safe_stem = "voxora_document"

        candidate = target_dir / f"{safe_stem}.mp3"
        if not candidate.exists():
            return candidate

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        candidate = target_dir / f"{safe_stem}_{stamp}.mp3"
        counter = 1
        while candidate.exists():
            candidate = target_dir / f"{safe_stem}_{stamp}_{counter}.mp3"
            counter += 1
        return candidate

    @staticmethod
    def _merge_mp3_files(chunk_paths: list[Path], output_path: Path) -> None:
        """Combine one or more MP3 chunks into a single output MP3 file."""
        if not chunk_paths:
            raise ValueError("No audio chunks to merge.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if len(chunk_paths) == 1:
            shutil.copy2(chunk_paths[0], output_path)
            return

        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", encoding="utf-8", delete=False
            ) as list_file:
                list_path = Path(list_file.name)
                for chunk in chunk_paths:
                    escaped = str(chunk.resolve()).replace("'", "'\\''")
                    list_file.write(f"file '{escaped}'\n")

            try:
                copy_cmd = [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_path),
                    "-c",
                    "copy",
                    str(output_path),
                ]
                proc = subprocess.run(copy_cmd, capture_output=True, text=True, timeout=120)
                if proc.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                    return

                reencode_cmd = [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_path),
                    "-c:a",
                    "libmp3lame",
                    "-q:a",
                    "2",
                    str(output_path),
                ]
                proc = subprocess.run(reencode_cmd, capture_output=True, text=True, timeout=180)
                if proc.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                    return
            finally:
                list_path.unlink(missing_ok=True)

        with output_path.open("wb") as out_f:
            for chunk in chunk_paths:
                out_f.write(chunk.read_bytes())

    def select_voice_profile(self, text: str) -> VoiceProfile:
        """Ask the LLM to detect document language and choose optimal tone and voice."""
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Document text cannot be empty.")

        language_keys = ", ".join(key for _, key in LANGUAGES)
        tones_guide = "; ".join(f"{name}: {desc}" for name, desc in TONES)
        voices_guide = "; ".join(f"{vid} ({label})" for vid, label in VOICES)
        sample = self._sample_document_text(cleaned)

        completion = self._client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an expert AI voice casting director for text-to-speech. "
                        "Analyze the document excerpt and choose the best spoken language, "
                        "narration tone, and voice.\n"
                        f"- Allowed language keys when matching: {language_keys} "
                        "(or the English name of the detected language if outside this list).\n"
                        f"- Allowed tones (choose exact name): {tones_guide}\n"
                        f"- Allowed voices (choose exact id): {voices_guide}\n"
                        'Return ONLY a raw JSON object with keys: "language", "tone", "voice", "reason".'
                    ),
                },
                {"role": "user", "content": sample},
            ],
            temperature=0.2,
        )
        raw_content = (completion.choices[0].message.content or "").strip()
        parsed = self._parse_json_object(raw_content)

        return VoiceProfile(
            language=self._normalize_language(str(parsed.get("language", ""))),
            tone=self._normalize_tone(str(parsed.get("tone", ""))),
            voice=self._normalize_voice(str(parsed.get("voice", ""))),
            reason=str(parsed.get("reason", "")).strip(),
        )

    def _synthesize_to_file(
        self,
        spoken_text: str,
        language: str,
        tone: str,
        voice: str,
        dest_file: Path,
    ) -> None:
        """Synthesize a single chunk of text to an MP3 file."""
        tone_hint = self._tone_descriptions.get(tone, tone)
        instructions = (
            f"Speak clearly in {language}. "
            f"Use a {tone} tone: {tone_hint} "
            "Maintain natural pacing and studio audio clarity."
        )

        with self._client.audio.speech.with_streaming_response.create(
            model=TTS_MODEL,
            voice=voice,
            input=spoken_text,
            instructions=instructions,
        ) as response:
            response.stream_to_file(dest_file)

        if not dest_file.exists() or dest_file.stat().st_size == 0:
            raise RuntimeError("API returned an empty audio file.")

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

        speech_file = self._output_dir / f"voxora_{uuid.uuid4().hex[:10]}.mp3"
        self._synthesize_to_file(
            spoken_text=spoken_text,
            language=language,
            tone=tone,
            voice=voice,
            dest_file=speech_file,
        )

        return TtsResult(
            audio_path=speech_file,
            spoken_text=spoken_text,
            language=language,
            tone=tone,
            voice=voice,
        )

    def synthesize_document_audio(
        self,
        text: str,
        source_path: Path,
        profile: VoiceProfile,
        output_dir: Path | None = None,
    ) -> DocumentTtsResult:
        """Synthesize full extracted document text into one MP3 saved in project root."""
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Document text cannot be empty.")

        chunks = self.split_text_into_chunks(cleaned)
        target_dir = output_dir or PROJECT_ROOT
        target_path = self._build_project_audio_path(source_path, target_dir)

        chunk_files: list[Path] = []
        try:
            for chunk in chunks:
                chunk_file = self._output_dir / f"voxora_chunk_{uuid.uuid4().hex[:10]}.mp3"
                self._synthesize_to_file(
                    spoken_text=chunk,
                    language=profile.language,
                    tone=profile.tone,
                    voice=profile.voice,
                    dest_file=chunk_file,
                )
                chunk_files.append(chunk_file)

            self._merge_mp3_files(chunk_files, target_path)
        finally:
            for chunk_file in chunk_files:
                chunk_file.unlink(missing_ok=True)

        if not target_path.exists() or target_path.stat().st_size == 0:
            raise RuntimeError("Failed to write synthesized document audio file.")

        return DocumentTtsResult(
            audio_path=target_path,
            spoken_text=cleaned,
            language=profile.language,
            tone=profile.tone,
            voice=profile.voice,
            reason=profile.reason,
            source_path=source_path,
            chunks_count=len(chunks),
        )

    def convert_document_to_speech(
        self,
        file_path: Path | str,
        output_dir: Path | None = None,
    ) -> DocumentTtsResult:
        """Extract all text from PDF/Word/TXT, auto-select profile via LLM, and save MP3."""
        extracted = extract_document_text(file_path)
        profile = self.select_voice_profile(extracted.text)
        return self.synthesize_document_audio(
            text=extracted.text,
            source_path=extracted.source_path,
            profile=profile,
            output_dir=output_dir,
        )
