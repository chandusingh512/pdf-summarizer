import pymupdf as fitz


def extract_text(file_path, max_pages=200):
    doc = fitz.open(file_path)
    total_pages = len(doc)
    pages_to_read = min(total_pages, max_pages)
    text_parts = []

    for i in range(pages_to_read):
        page = doc[i]
        text_parts.append(page.get_text())

    doc.close()

    full_text = "\n".join(text_parts).strip()
    return {
        "text": full_text,
        "total_pages": total_pages,
        "pages_read": pages_to_read,
        "char_count": len(full_text),
    }
