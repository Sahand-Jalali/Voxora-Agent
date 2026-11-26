"""Configuration and static options for Voxora single-page TTS studio."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

SUPPORTED_DOCUMENT_EXTENSIONS: tuple[str, ...] = ("pdf", "docx", "doc", "txt")

API_BASE_URL = "https://api.gapgpt.ir/v1"
API_KEY = os.getenv("API_KEY") or os.getenv("OPENAI_API_KEY", "")

TTS_MODEL = "gpt-4o-mini-tts"
LLM_MODEL = "gpt-4o-mini"

APP_NAME = "Voxora"
APP_SUBTITLE = "AI Voice Studio"
APP_VERSION = "v1.0.0"

LANGUAGES: list[tuple[str, str]] = [
    ("Persian (Farsi)", "Persian"),
    ("English (US)", "English"),
    ("Arabic", "Arabic"),
    ("French", "French"),
    ("German", "German"),
    ("Spanish", "Spanish"),
    ("Turkish", "Turkish"),
    ("Japanese", "Japanese"),
    ("Russian", "Russian"),
]

TONES: list[tuple[str, str]] = [
    ("Friendly", "Warm, natural, and approachable conversational delivery."),
    ("Professional", "Clear, confident, and composed studio articulation."),
    ("Calm", "Gentle, unhurried, and soothing vocal pacing."),
    ("Energetic", "Upbeat, expressive, and lively emphasis."),
    ("Storyteller", "Narrative, engaging, with natural dramatic pauses."),
    ("Serious", "Focused, formal, and authoritative tone."),
]

VOICES: list[tuple[str, str]] = [
    ("alloy", "Alloy · Balanced"),
    ("nova", "Nova · Bright"),
    ("coral", "Coral · Expressive"),
    ("ash", "Ash · Crisp"),
    ("echo", "Echo · Smooth"),
    ("onyx", "Onyx · Deep"),
    ("sage", "Sage · Calm"),
    ("shimmer", "Shimmer · Warm"),
]
