import pytest

from core import PdfError, analyze_pdf
from core.engine import MAX_BYTES
from tests.conftest import make_pdf


def code(exc):
    return exc.value.code.value


def test_happy_path_modes(good_pdf):
    for mode in ("quick", "detailed", "bullets"):
        r = analyze_pdf(good_pdf, mode)
        assert "solar" in r["summary"].lower()
        assert r["pdf_info"]["total_pages"] == 1
    assert analyze_pdf(good_pdf, "bullets")["summary"].startswith("- ")


def test_page_cap(good_pdf):
    r = analyze_pdf(make_pdf(pages=5), max_pages=2)
    assert r["pdf_info"]["pages_read"] == 2 and r["pdf_info"]["total_pages"] == 5


@pytest.mark.parametrize("data,expected", [
    (b"", "EMPTY_FILE"),
    (b"hello world, not a pdf", "NOT_A_PDF"),
    (b"\x00" * 5000, "NOT_A_PDF"),
    (b"%PDF-1.7\n garbage garbage no objects", "MALFORMED_PDF"),
])
def test_bad_inputs(data, expected):
    with pytest.raises(PdfError) as e:
        analyze_pdf(data)
    assert code(e) == expected


def test_truncated_pdf(good_pdf):
    for cut in (len(good_pdf) // 2, len(good_pdf) - 30, 200):
        with pytest.raises(PdfError):
            analyze_pdf(good_pdf[:cut])


def test_corrupted_bytes_never_crash_with_unexpected_exception(good_pdf):
    """Fuzz-lite: any damage must give PdfError or a result, never a raw exception."""
    import random
    rng = random.Random(1234)
    for _ in range(60):
        b = bytearray(good_pdf)
        for _ in range(rng.randint(1, 40)):
            b[rng.randrange(len(b))] = rng.randrange(256)
        try:
            analyze_pdf(bytes(b))
        except PdfError:
            pass


def test_blank_pdf_has_no_text(blank_pdf):
    with pytest.raises(PdfError) as e:
        analyze_pdf(blank_pdf)
    assert code(e) == "NO_TEXT"


def test_encrypted(encrypted_pdf):
    with pytest.raises(PdfError) as e:
        analyze_pdf(encrypted_pdf)
    assert code(e) == "ENCRYPTED"


def test_too_large():
    with pytest.raises(PdfError) as e:
        analyze_pdf(b"%PDF-" + b"0" * MAX_BYTES)
    assert code(e) == "FILE_TOO_LARGE"


def test_junk_before_header_is_tolerated(good_pdf):
    assert analyze_pdf(b"\n\n junk \n" + good_pdf)["summary"]
