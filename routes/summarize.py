import os
import uuid
import traceback
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify, current_app

from services.pdf_parser import extract_text
from services.ai_summarizer import summarize
from services.usage_tracker import can_summarize, record_usage, get_usage_today, FREE_MAX_PAGES

summarize_bp = Blueprint("summarize", __name__)


@summarize_bp.route("/summarize", methods=["POST"])
def summarize_pdf():
    ip = request.remote_addr

    if not can_summarize(ip):
        return jsonify({
            "success": False,
            "message": "Daily free limit reached (3/day). Upgrade to Pro for unlimited summaries.",
            "error": {"code": "LIMIT_REACHED"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 429

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "No PDF file uploaded.",
            "error": {"code": "NO_FILE"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 400

    file = request.files["file"]
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return jsonify({
            "success": False,
            "message": "Please upload a valid PDF file.",
            "error": {"code": "INVALID_FILE"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 400

    summary_type = request.form.get("summary_type", "detailed")
    custom_prompt = request.form.get("custom_prompt", "")

    temp_filename = f"{uuid.uuid4().hex}.pdf"
    temp_path = os.path.join(current_app.config["UPLOAD_FOLDER"], temp_filename)

    try:
        file.save(temp_path)

        pdf_data = extract_text(temp_path, max_pages=FREE_MAX_PAGES)

        if not pdf_data["text"].strip():
            return jsonify({
                "success": False,
                "message": "Could not extract text from this PDF. It may be scanned or image-based.",
                "error": {"code": "NO_TEXT"},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }), 422

        result = summarize(pdf_data["text"], summary_type, custom_prompt)

        record_usage(ip, file.filename, summary_type, pdf_data["total_pages"])

        return jsonify({
            "success": True,
            "message": "PDF summarized successfully.",
            "data": {
                "summary": result["summary"],
                "model": result["model"],
                "tokens_used": result["tokens_used"],
                "pdf_info": {
                    "filename": file.filename,
                    "total_pages": pdf_data["total_pages"],
                    "pages_read": pdf_data["pages_read"],
                    "char_count": pdf_data["char_count"],
                },
                "summary_type": summary_type,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    except Exception:
        traceback.print_exc()
        return jsonify({
            "success": False,
            "message": "An error occurred while processing the PDF.",
            "error": {"code": "PROCESSING_ERROR", "details": "Please try again or use a different file."},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 500

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@summarize_bp.route("/usage", methods=["GET"])
def check_usage():
    ip = request.remote_addr
    usage = get_usage_today(ip)
    return jsonify({"success": True, "data": usage})
