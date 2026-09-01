"""
PDF Summarizer AI — Flask application entry point.
Serves the frontend and exposes the /api REST endpoints.
"""

import os
from flask import Flask
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, static_folder="static", static_url_path="")

app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret")
app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "uploads")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max upload

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

from routes.summarize import summarize_bp

app.register_blueprint(summarize_bp, url_prefix="/api")


@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/app")
def summarizer_app():
    return app.send_static_file("app.html")


if __name__ == "__main__":
    # use_reloader=False prevents mid-request restarts when files change
    app.run(debug=True, port=5000, use_reloader=False)
