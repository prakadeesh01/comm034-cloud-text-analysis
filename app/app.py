import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor

import google.auth.transport.requests
import google.oauth2.id_token
import requests
from flask import Flask, render_template, request
from google.api_core.exceptions import PreconditionFailed
from google.cloud import storage

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024

FUNCTION_URL = os.environ.get("FUNCTION_URL", "http://localhost:8081")
DATA_BUCKET = os.environ.get("DATA_BUCKET", "")
ANALYSES = ("word_frequency", "sentence_starts", "sentence_lengths")
MAX_WORKERS = 4

_storage = None


def store_upload(data):
    """Save file bytes to the data bucket under their SHA-256 hash.

    Args:
        data: raw file bytes.
    Returns:
        Tuple of (sha256 hex digest, object name).
    """
    global _storage
    if _storage is None:
        _storage = storage.Client()
    sha = hashlib.sha256(data).hexdigest()
    name = f"uploads/{sha}.txt"
    blob = _storage.bucket(DATA_BUCKET).blob(name)
    try:
        blob.upload_from_string(data, content_type="text/plain", if_generation_match=0)
    except PreconditionFailed:
        pass
    return sha, name


def call_function(payload):
    """POST a JSON payload to the private cloud function with an ID token.

    Args:
        payload: dict sent as the JSON body.
    Returns:
        Tuple of (parsed JSON reply, HTTP status code).
    """
    token = google.oauth2.id_token.fetch_id_token(
        google.auth.transport.requests.Request(), FUNCTION_URL
    )
    resp = requests.post(
        FUNCTION_URL,
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    )
    return resp.json(), resp.status_code


def analyse_one(upload, analyses):
    """Store one uploaded file and analyse it with the cloud function.

    Args:
        upload: tuple of (filename, file bytes).
        analyses: list of analysis names to return.
    Returns:
        Dict with filename, sha256, duration_ms and results or error.
    """
    filename, data = upload
    start = time.perf_counter()
    result = {"filename": filename, "sha256": None, "results": None, "error": None}
    try:
        sha, name = store_upload(data)
        result["sha256"] = sha
        body, status = call_function({"object": name, "analyses": analyses})
        if status == 200:
            result["results"] = body["analyses"]
        else:
            result["error"] = body.get("error", f"function returned {status}")
    except Exception as e:
        result["error"] = str(e)
    result["duration_ms"] = (time.perf_counter() - start) * 1000
    return result


@app.route("/")
def index():
    """Show the upload form.

    Returns:
        Rendered home page.
    """
    return render_template("index.html", analyses=ANALYSES)


@app.route("/analyse", methods=["POST"])
def analyse():
    """Analyse every uploaded file in parallel and show the results.

    Returns:
        Rendered results page, or the form with an error message.
    """
    uploads = [(f.filename, f.read()) for f in request.files.getlist("files") if f.filename]
    analyses = [a for a in request.form.getlist("analyses") if a in ANALYSES]
    if not uploads:
        return render_template("index.html", analyses=ANALYSES, error="Choose at least one file."), 400
    if not analyses:
        return render_template("index.html", analyses=ANALYSES, error="Tick at least one analysis."), 400

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(uploads))) as pool:
        results = list(pool.map(lambda u: analyse_one(u, analyses), uploads))
    total_ms = (time.perf_counter() - start) * 1000

    return render_template("results.html", results=results, analyses=analyses, total_ms=total_ms)


if __name__ == "__main__":
    app.run(port=5000, debug=True)