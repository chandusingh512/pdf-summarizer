"""PDF text extraction + local (extractive) summarization.

No network access, no file system access: input is raw bytes, output is a
plain dict. That makes it safe to run in the editor with zero data leakage.
"""

from __future__ import annotations

import io
import re
from collections import Counter
from enum import Enum

from pypdf import PdfReader
from pypdf.errors import PdfReadError, PyPdfError

MAX_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_PAGES = 200


class PdfErrorCode(str, Enum):
    EMPTY = "EMPTY_FILE"
    NOT_PDF = "NOT_A_PDF"
    TOO_LARGE = "FILE_TOO_LARGE"
    ENCRYPTED = "ENCRYPTED"
    MALFORMED = "MALFORMED_PDF"
    NO_TEXT = "NO_TEXT"


class PdfError(Exception):
    def __init__(self, code: PdfErrorCode, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


_STOPWORDS = frozenset(
    "a an and are as at be but by for from has have he her his i if in into is it its "
    "of on or our she that the their them then there these they this to was we were "
    "what when which who will with you your not no can may also than so such".split()
)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")


def _open_reader(data: bytes) -> PdfReader:
    if not data:
        raise PdfError(PdfErrorCode.EMPTY, "The file is empty.")
    if len(data) > MAX_BYTES:
        raise PdfError(PdfErrorCode.TOO_LARGE, "The file exceeds the 50 MB limit.")
    # Real-world PDFs may have junk before the header; spec allows it in the first 1 KB.
    if b"%PDF-" not in data[:1024]:
        raise PdfError(PdfErrorCode.NOT_PDF, "This file is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            # Empty-password PDFs are common; anything else we cannot read.
            try:
                ok = reader.decrypt("")
            except Exception:
                ok = 0
            if not ok:
                raise PdfError(PdfErrorCode.ENCRYPTED, "The PDF is password-protected.")
        # Force page tree parse so structural damage surfaces here.
        _ = len(reader.pages)
        return reader
    except PdfError:
        raise
    except (PdfReadError, PyPdfError, ValueError, KeyError, IndexError, TypeError,
            AttributeError, RecursionError, OSError, AssertionError) as exc:
        raise PdfError(PdfErrorCode.MALFORMED, f"The PDF is damaged or unreadable ({type(exc).__name__}).") from exc


def extract_text(data: bytes, max_pages: int = DEFAULT_MAX_PAGES) -> dict:
    reader = _open_reader(data)
    total = len(reader.pages)
    limit = min(total, max_pages)
    parts: list[str] = []
    bad_pages = 0
    for i in range(limit):
        try:
            parts.append(reader.pages[i].extract_text() or "")
        except Exception:
            # One broken page must not sink the whole document.
            bad_pages += 1
    text = "\n".join(parts).strip()
    if not text:
        raise PdfError(
            PdfErrorCode.NO_TEXT,
            "No extractable text. The PDF may be scanned or image-based.",
        )
    return {
        "text": text,
        "total_pages": total,
        "pages_read": limit,
        "unreadable_pages": bad_pages,
        "char_count": len(text),
    }


def _sentences(text: str) -> list[str]:
    text = re.sub(r"-\n(?=[a-z])", "", text)        # de-hyphenate line breaks
    text = re.sub(r"\s*\n\s*", " ", text)
    return [s.strip() for s in _SENT_SPLIT.split(text) if len(s.strip()) > 25]


def extractive_summary(text: str, summary_type: str = "detailed") -> str:
    """Frequency-based extractive summary. Deterministic and fully offline."""
    sents = _sentences(text)
    if not sents:
        return text[:600].strip()

    freq = Counter(w.lower() for w in _WORD.findall(text) if w.lower() not in _STOPWORDS)
    if not freq:
        return " ".join(sents[:3])
    peak = max(freq.values())

    scored = []
    for idx, s in enumerate(sents):
        words = [w.lower() for w in _WORD.findall(s) if w.lower() not in _STOPWORDS]
        if not words:
            continue
        score = sum(freq[w] / peak for w in words) / (len(words) ** 0.5)
        if idx < 3:
            score *= 1.15  # lead bias
        scored.append((score, idx, s))

    n = {"quick": 3, "bullets": 10, "detailed": 8}.get(summary_type, 6)
    n = min(n, len(scored))
    top = sorted(sorted(scored, reverse=True)[:n], key=lambda t: t[1])  # restore doc order

    if summary_type == "bullets":
        return "\n".join(f"- {s}" for _, _, s in top)
    if summary_type == "quick":
        return " ".join(s for _, _, s in top)
    lead = top[0][2]
    rest = "\n".join(f"- {s}" for _, _, s in top[1:])
    return f"**Overview**\n{lead}\n\n**Key Points**\n{rest}" if rest else lead


def analyze_pdf(data: bytes, summary_type: str = "detailed", max_pages: int = DEFAULT_MAX_PAGES) -> dict:
    """Single entry point used by both the backend and the Pyodide runtime."""
    info = extract_text(data, max_pages=max_pages)
    return {
        "summary": extractive_summary(info["text"], summary_type),
        "text": info["text"],
        "mode": "extractive-local",
        "pdf_info": {k: v for k, v in info.items() if k != "text"},
    }
