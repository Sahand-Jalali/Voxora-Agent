"""Document text extraction service for PDF, Word (.docx/.doc), and TXT files."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from voxora.config import SUPPORTED_DOCUMENT_EXTENSIONS


@dataclass(frozen=True)
class ExtractedDocument:
    """Result of extracting readable text from a document file."""

    source_path: Path
    file_type: str
    text: str
    char_count: int
    page_count: int | None = None


def _normalize_extracted_text(raw_text: str) -> str:
    """Clean control whitespace and BiDi wrappers while keeping paragraph structure."""
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n\n")
    normalized = re.sub(r"[\u200e\u200f\u202a-\u202e]", "", normalized)
    normalized = re.sub(r"[ \t]+\n", "\n", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _extract_txt(file_path: Path) -> tuple[str, int | None]:
    """Read plain text using BOM detection, UTF-8, and regional encodings."""
    raw_bytes = file_path.read_bytes()
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw_bytes.decode("utf-16"), None

    for encoding in ("utf-8-sig", "utf-8", "cp1256", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding), None
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace"), None


def _extract_pdf_with_pdftotext(file_path: Path) -> str:
    """Fallback PDF text extraction using system pdftotext if installed."""
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        return ""
    try:
        output = subprocess.check_output(
            [pdftotext, "-enc", "UTF-8", str(file_path), "-"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        return output
    except Exception:
        return ""


def _extract_pdf(file_path: Path) -> tuple[str, int | None]:
    """Extract all pages of text from a PDF file."""
    reader = PdfReader(str(file_path))
    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
        except Exception as exc:
            raise ValueError("This PDF is password-protected and cannot be read.") from exc
        if not decrypt_status:
            raise ValueError("This PDF is password-protected and cannot be read.")

    # Poppler's pdftotext handles RTL (Persian/Arabic) and complex ToUnicode layouts cleanly.
    combined = _extract_pdf_with_pdftotext(file_path)
    if not combined.strip():
        pages: list[str] = []
        for page in reader.pages:
            page_text = (page.extract_text() or "").strip()
            if page_text:
                pages.append(page_text)
        combined = "\n\n".join(pages)

    return combined, len(reader.pages)


def _extract_docx(file_path: Path) -> tuple[str, int | None]:
    """Extract all paragraphs and tables in document order from a .docx file."""
    doc = Document(str(file_path))
    blocks: list[str] = []

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, doc).text.strip()
            if text:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    blocks.append(" | ".join(row_cells))

    return "\n\n".join(blocks), None


def _extract_legacy_doc(file_path: Path) -> tuple[str, int | None]:
    """Convert legacy .doc to .docx via LibreOffice headless and extract text."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError(
            "Legacy .doc files require LibreOffice or converting the file to .docx."
        )

    with tempfile.TemporaryDirectory(prefix="voxora_doc_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        proc = subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "docx",
                "--outdir",
                str(tmp_path),
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        converted = tmp_path / f"{file_path.stem}.docx"
        if proc.returncode != 0 or not converted.exists():
            raise RuntimeError(
                f"Failed to convert legacy .doc file: {proc.stderr.strip() or 'conversion error'}"
            )
        return _extract_docx(converted)


def extract_document_text(file_path: Path | str) -> ExtractedDocument:
    """Extract the full text content from a PDF, Word (.docx/.doc), or TXT file."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Document file not found: {path}")

    ext = path.suffix.lower().lstrip(".")
    if ext not in SUPPORTED_DOCUMENT_EXTENSIONS:
        supported = ", ".join(f".{item}" for item in SUPPORTED_DOCUMENT_EXTENSIONS)
        raise ValueError(f"Unsupported file format '.{ext}'. Supported: {supported}")

    extractors = {
        "txt": _extract_txt,
        "pdf": _extract_pdf,
        "docx": _extract_docx,
        "doc": _extract_legacy_doc,
    }
    raw_text, page_count = extractors[ext](path)
    cleaned = _normalize_extracted_text(raw_text)
    if not cleaned:
        raise ValueError(
            f"No readable text could be extracted from '{path.name}'."
        )

    return ExtractedDocument(
        source_path=path,
        file_type=ext,
        text=cleaned,
        char_count=len(cleaned),
        page_count=page_count,
    )
