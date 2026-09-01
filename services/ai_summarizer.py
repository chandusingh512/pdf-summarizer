"""
AI Summarizer — calls Google Gemini to summarize extracted PDF text.
Uses the google-genai SDK with gemini-3.6-flash (free tier).
"""

import os
import ssl
import certifi
from google import genai

# Fix SSL on corporate networks: point to certifi's CA bundle,
# and inject the OS trust store certs into it at runtime.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

try:
    import truststore
    # Patch ssl so all connections use the OS trust store
    # (includes corporate proxy CAs installed on the machine)
    truststore.inject_into_ssl()
except Exception:
    pass

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_ID = "gemini-3.6-flash"

SUMMARY_PROMPTS = {
    "quick": (
        "Summarize the following document in one clear, concise paragraph. "
        "Focus on the main point and key takeaway."
    ),
    "detailed": (
        "Provide a detailed summary of the following document. Structure it as:\n"
        "1. **Overview** — one paragraph summary\n"
        "2. **Key Points** — the most important points as bullet items\n"
        "3. **Details by Section** — summarize each major section\n"
        "4. **Conclusion** — the document's final takeaway or recommendation"
    ),
    "bullets": (
        "Summarize the following document as a clear bullet-point list. "
        "Each bullet should capture one distinct key point. "
        "Use sub-bullets for supporting details. Aim for 8-15 bullets."
    ),
    "custom": "",
}


def summarize(text, summary_type="detailed", custom_prompt=""):
    """Send extracted PDF text to Gemini and return a structured summary."""

    if not text or not text.strip():
        return {
            "summary": "The PDF contained no extractable text.",
            "model": "none",
            "tokens_used": 0,
        }

    if summary_type == "custom" and custom_prompt:
        instruction = (
            "You are a document analyst. The user has uploaded a PDF. "
            f"Follow their instruction about the document:\n\n{custom_prompt}"
        )
    else:
        instruction = (
            "You are a document analyst. "
            f"{SUMMARY_PROMPTS.get(summary_type, SUMMARY_PROMPTS['detailed'])}"
        )

    # Truncate very long documents to stay within token limits
    char_limit = 90_000
    if len(text) > char_limit:
        text = text[:char_limit] + "\n\n[Document truncated — full text exceeds processing limit]"

    prompt = f"{instruction}\n\nHere is the document:\n\n{text}"

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
    )

    summary_text = response.text or ""

    tokens_used = 0
    if response.usage_metadata:
        tokens_used = (
            (response.usage_metadata.prompt_token_count or 0)
            + (response.usage_metadata.candidates_token_count or 0)
        )

    return {
        "summary": summary_text,
        "model": MODEL_ID,
        "tokens_used": tokens_used,
    }
