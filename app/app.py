import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import google.auth.transport.requests
import google.oauth2.id_token
import requests
from flask import Flask, redirect, render_template, request, url_for
from google.api_core.exceptions import PreconditionFailed
from google.cloud import firestore, storage

import warehouse

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024

FUNCTION_URL = os.environ.get("FUNCTION_URL", "http://localhost:8081")
DATA_BUCKET = os.environ.get("DATA_BUCKET", "")
PIPELINE_URL = os.environ.get("PIPELINE_URL", "")
ANALYSES = ("word_frequency", "sentence_starts", "sentence_lengths")
MAX_WORKERS = 4

_storage = None
_db = None


def get_db():
    """Return a shared Firestore client, creating it on first use.

    Returns:
        firestore.Client for the default database.
    """
    global _db
    if _db is None:
        _db = firestore.Client()
    return _db


def get_cached(sha):
    """Look up a file's cached analysis by its SHA-256 hash.

    Args:
        sha: SHA-256 hex digest of the file bytes.
    Returns:
        The stored document as a dict, or None if the hash is unseen.
    """
    doc = get_db().collection("analyses").document(sha).get()
    return doc.to_dict() if doc.exists else None


def save_result(sha, filename, all_results, size_bytes):
    """Cache the full analysis of a file under its SHA-256 hash.

    Args:
        sha: SHA-256 hex digest, used as the document ID.
        filename: original name of the first upload with this content.
        all_results: dict holding every analysis result.
        size_bytes: size of the file in bytes.
    Returns:
        None.
    """
    get_db().collection("analyses").document(sha).set({
        "sha256": sha,
        "filename": filename,
        "size_bytes": size_bytes,
        "results_json": json.dumps(all_results),
        "created_at": firestore.SERVER_TIMESTAMP,
    })


def log_request(result):
    """Record one file request, cached or fresh, for later reporting.

    Args:
        result: dict from analyse_one with sha256, filename, cached, duration_ms.
    Returns:
        None. Failures are logged and never break the analysis.
    """
    try:
        get_db().collection("requests").add({
            "sha256": result["sha256"],
            "filename": result["filename"],
            "cache_hit": result["cached"],
            "duration_ms": result["duration_ms"],
            "created_at": firestore.SERVER_TIMESTAMP,
        })
    except Exception as e:
        app.logger.warning("request log failed: %s", e)


def store_upload(sha, data):
    """Save file bytes to the data bucket under their SHA-256 hash.

    Args:
        sha: SHA-256 hex digest of the bytes.
        data: raw file bytes.
    Returns:
        Object name in the bucket.
    """
    global _storage
    if _storage is None:
        _storage = storage.Client()
    name = f"uploads/{sha}.txt"
    blob = _storage.bucket(DATA_BUCKET).blob(name)
    try:
        blob.upload_from_string(data, content_type="text/plain", if_generation_match=0)
    except PreconditionFailed:
        pass
    return name


def call_function(payload, url=None):
    """POST a JSON payload to a private cloud function with an ID token.

    Args:
        payload: dict sent as the JSON body.
        url: function URL; defaults to the analysis function.
    Returns:
        Tuple of (parsed JSON reply, HTTP status code).
    """
    url = url or FUNCTION_URL
    token = google.oauth2.id_token.fetch_id_token(
        google.auth.transport.requests.Request(), url
    )
    resp = requests.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    )
    return resp.json(), resp.status_code


def analyse_one(upload, analyses):
    """Analyse one uploaded file, using the cache when its hash is known.

    Args:
        upload: tuple of (filename, file bytes).
        analyses: list of analysis names to show.
    Returns:
        Dict with filename, sha256, cached, duration_ms and results or error.
    """
    filename, data = upload
    start = time.perf_counter()
    result = {
        "filename": filename, "sha256": None, "results": None,
        "error": None, "cached": False,
    }
    try:
        sha = hashlib.sha256(data).hexdigest()
        result["sha256"] = sha
        cached = get_cached(sha)
        if cached:
            all_results = json.loads(cached["results_json"])
            result["cached"] = True
        else:
            name = store_upload(sha, data)
            body, status = call_function({"object": name, "analyses": list(ANALYSES)})
            if status != 200:
                raise RuntimeError(body.get("error", f"function returned {status}"))
            all_results = body["analyses"]
            save_result(sha, filename, all_results, len(data))
        result["results"] = {a: all_results[a] for a in analyses}
    except Exception as e:
        result["error"] = str(e)
    result["duration_ms"] = (time.perf_counter() - start) * 1000
    if result["sha256"] and not result["error"]:
        log_request(result)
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
    cached_count = sum(1 for r in results if r["cached"])

    return render_template(
        "results.html", results=results, analyses=analyses,
        total_ms=total_ms, cached_count=cached_count,
    )

@app.route("/report")
def report():
    """Show summary statistics queried live from BigQuery.

    Returns:
        Rendered report page.
    """
    try:
        data = warehouse.report()
    except Exception as e:
        return render_template("report.html", data=None, error=f"Warehouse query failed: {e}"), 500
    return render_template("report.html", data=data, message=request.args.get("msg"))


@app.route("/pipeline/run", methods=["POST"])
def run_pipeline():
    """Trigger the warehouse pipeline on demand, then show the report.

    Returns:
        Redirect to the report page with the run summary.
    """
    try:
        body, status = call_function({"trigger": "manual"}, url=PIPELINE_URL)
        msg = (f"Pipeline run {body.get('status')}: {body.get('files_loaded')} files and "
               f"{body.get('requests_loaded')} requests loaded.")
    except Exception as e:
        msg = f"Pipeline call failed: {e}"
    return redirect(url_for("report", msg=msg))

if __name__ == "__main__":
    app.run(port=5000, debug=True)