"""Backend services for GapGPT TTS synthesis, document extraction, and local audio playback."""

from voxora.services.audio_player import LocalAudioPlayer, format_duration
from voxora.services.document_service import ExtractedDocument, extract_document_text
from voxora.services.tts_service import (
    DocumentTtsResult,
    TtsResult,
    TtsService,
    VoiceProfile,
)

__all__ = [
    "DocumentTtsResult",
    "ExtractedDocument",
    "LocalAudioPlayer",
    "TtsResult",
    "TtsService",
    "VoiceProfile",
    "extract_document_text",
    "format_duration",
]
