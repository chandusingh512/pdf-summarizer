"""Gemini summarizer for the online platform (Pro only). Lazy-imported so
the rest of the backend and the tests don't need the SDK or a key."""

from __future__ import annotations

import os

MODEL_ID = "gemini-3.6-flash"
CHAR_LIMIT = 90_000

PROMPTS = {
    "quick": "Summarize the document in one clear, concise paragraph.",
    "detailed": "Give a detailed summary: Overview, Key Points (bullets), Details by Section, Conclusion.",
    "bullets": "Summarize as 8-15 bullet points with sub-bullets for supporting detail.",
}


def summarize(text: str, summary_type: str = "detailed", custom_prompt: str = "") -> dict:
    from google import genai  # lazy

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not configured")
    if len(text) > CHAR_LIMIT:
        text = text[:CHAR_LIMIT] + "\n\n[Document truncated]"
    instr = custom_prompt.strip()[:2000] if summary_type == "custom" and custom_prompt else \
        PROMPTS.get(summary_type, PROMPTS["detailed"])
    resp = genai.Client(api_key=api_key).models.generate_content(
        model=MODEL_ID, contents=f"You are a document analyst. {instr}\n\nDocument:\n\n{text}"
    )
    return {"summary": resp.text or "", "model": MODEL_ID}
