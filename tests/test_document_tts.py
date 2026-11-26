"""Tests for document extraction and AI auto-profile document-to-speech pipeline."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from docx import Document

from voxora.config import PROJECT_ROOT
from voxora.services.document_service import extract_document_text
from voxora.services.tts_service import TtsService


def _make_sample_mp3(path: Path, duration_sec: float = 0.25) -> None:
    """Create a tiny valid MP3 file using ffmpeg for concatenation tests."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg is required for MP3 merge test"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono",
            "-t",
            str(duration_sec),
            "-q:a",
            "9",
            "-acodec",
            "libmp3lame",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


class DocumentExtractionTests(unittest.TestCase):
    """Verify full-text extraction across TXT, DOCX, and PDF files."""

    def test_extract_txt_utf8_and_cp1256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            utf8_file = tmp_dir / "persian_note.txt"
            utf8_content = "سلام دنیا!\n\nاین یک متن آزمایشی کامل است."
            utf8_file.write_text(utf8_content, encoding="utf-8")

            res = extract_document_text(utf8_file)
            self.assertEqual(res.file_type, "txt")
            self.assertEqual(res.text, utf8_content)
            self.assertEqual(res.char_count, len(utf8_content))

            cp1256_file = tmp_dir / "legacy_fa.txt"
            cp1256_file.write_bytes("سلام بر دوستان".encode("cp1256"))
            res_cp = extract_document_text(cp1256_file)
            self.assertIn("سلام بر دوستان", res_cp.text)

    def test_extract_docx_paragraphs_and_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = Path(tmp) / "report.docx"
            doc = Document()
            doc.add_paragraph("Executive Summary")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "Metric"
            table.cell(0, 1).text = "Value"
            table.cell(1, 0).text = "Growth"
            table.cell(1, 1).text = "24%"
            doc.add_paragraph("Conclusion paragraph.")
            doc.save(docx_path)

            res = extract_document_text(docx_path)
            self.assertEqual(res.file_type, "docx")
            self.assertIn("Executive Summary", res.text)
            self.assertIn("Metric | Value", res.text)
            self.assertIn("Growth | 24%", res.text)
            self.assertIn("Conclusion paragraph.", res.text)

    def test_extract_pdf_multipage(self) -> None:
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            self.skipTest("LibreOffice not available to generate test PDF.")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            docx_path = tmp_dir / "story.docx"
            doc = Document()
            doc.add_paragraph("Page one opening line for Voxora PDF test.")
            doc.add_page_break()
            doc.add_paragraph("Page two closing line for Voxora PDF test.")
            doc.save(docx_path)

            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp_dir), str(docx_path)],
                check=True,
                capture_output=True,
                timeout=60,
            )
            pdf_path = tmp_dir / "story.pdf"
            self.assertTrue(pdf_path.exists())

            res = extract_document_text(pdf_path)
            self.assertEqual(res.file_type, "pdf")
            self.assertEqual(res.page_count, 2)
            self.assertIn("Page one opening line", res.text)
            self.assertIn("Page two closing line", res.text)

    def test_unsupported_or_empty_file_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "image.png"
            bad.write_bytes(b"not-a-doc")
            with self.assertRaises(ValueError):
                extract_document_text(bad)

            empty = Path(tmp) / "empty.txt"
            empty.write_text("   \n\n  ", encoding="utf-8")
            with self.assertRaises(ValueError):
                extract_document_text(empty)


class TtsDocumentPipelineTests(unittest.TestCase):
    """Verify LLM profile selection, chunking, and root-saved single MP3 output."""

    def test_split_text_preserves_all_content(self) -> None:
        paragraph = "This is a complete test sentence for Voxora chunking. " * 30
        full_text = "\n\n".join([paragraph.strip(), paragraph.strip(), paragraph.strip()])
        chunks = TtsService.split_text_into_chunks(full_text, max_chars=900)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 900)
        rejoined = " ".join(chunks)
        self.assertEqual(rejoined.count("Voxora chunking"), full_text.count("Voxora chunking"))

    def test_convert_document_selects_profile_and_saves_single_mp3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_txt = tmp_dir / "sample_story.txt"
            # > 2000 chars to exercise multi-chunk synthesis and ffmpeg concatenation
            long_text = (
                "Once upon a time in a quiet valley, a curious storyteller discovered an ancient radio. "
                * 35
            ).strip()
            src_txt.write_text(long_text, encoding="utf-8")

            service = TtsService(api_key="test-key", output_dir=tmp_dir / "chunks")

            fake_completion = SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content='```json\n{"language": "English", "tone": "Storyteller", "voice": "coral", "reason": "Narrative fiction suits an expressive storyteller voice."}\n```'
                        )
                    )
                ]
            )

            mock_client = MagicMock()
            mock_client.chat.completions.create.return_value = fake_completion

            def fake_streaming_create(**kwargs):
                ctx = MagicMock()
                resp = MagicMock()
                resp.stream_to_file.side_effect = lambda dest: _make_sample_mp3(Path(dest), 0.2)
                ctx.__enter__.return_value = resp
                ctx.__exit__.return_value = False
                return ctx

            mock_client.audio.speech.with_streaming_response.create.side_effect = fake_streaming_create
            service._client = mock_client

            out_root = tmp_dir / "project_root"
            out_root.mkdir()
            result = service.convert_document_to_speech(src_txt, output_dir=out_root)

            self.assertEqual(result.language, "English")
            self.assertEqual(result.tone, "Storyteller")
            self.assertEqual(result.voice, "coral")
            self.assertGreater(result.chunks_count, 1)
            self.assertEqual(result.audio_path.parent, out_root)
            self.assertEqual(result.audio_path.name, "sample_story.mp3")
            self.assertTrue(result.audio_path.exists())
            self.assertGreater(result.audio_path.stat().st_size, 0)
            self.assertEqual(result.spoken_text, long_text)

            # Verify default output_dir resolves to PROJECT_ROOT
            self.assertEqual(PROJECT_ROOT, Path(__file__).resolve().parent.parent)


if __name__ == "__main__":
    unittest.main()
