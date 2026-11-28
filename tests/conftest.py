import base64
import io
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pypdf import PdfWriter
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TEXT = (
    "Solar power is growing quickly across the world. Solar panels convert sunlight into electricity. "
    "The cost of solar power has fallen by ninety percent in a decade. Governments now subsidise solar "
    "installations to reduce carbon emissions. Wind power also contributes to the energy transition. "
    "Storage batteries allow solar energy to be used at night. Critics note that manufacturing panels "
    "requires mining. Overall, solar power is expected to dominate new electricity capacity."
)


def make_pdf(text: str = TEXT, pages: int = 1) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for _ in range(pages):
        y = 800
        for i in range(0, len(text), 80):
            c.drawString(40, y, text[i:i + 80])
            y -= 14
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def good_pdf():
    return make_pdf()


@pytest.fixture
def blank_pdf():
    w = PdfWriter()
    w.add_blank_page(200, 200)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


@pytest.fixture
def encrypted_pdf():
    w = PdfWriter()
    w.add_blank_page(200, 200)
    w.encrypt("secret")
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


@pytest.fixture(autouse=True)
def signing_key(monkeypatch):
    k = Ed25519PrivateKey.generate()
    raw = k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())
    monkeypatch.setenv("LICENSE_SIGNING_KEY", base64.urlsafe_b64encode(raw).rstrip(b"=").decode())
    monkeypatch.delenv("LEMON_SQUEEZY_PRODUCT_ID", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
