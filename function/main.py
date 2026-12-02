import os

import functions_framework
from google.api_core.exceptions import NotFound
from google.cloud import storage

from analysis import ANALYSES, analyse

DATA_BUCKET = os.environ.get("DATA_BUCKET", "")
_storage = None


def read_object(name):
    """Download a text object from the data bucket.

    Args:
        name: object name inside DATA_BUCKET.
    Returns:
        The object's text, decoded as UTF-8.
    """
    global _storage
    if _storage is None:
        _storage = storage.Client()
    data = _storage.bucket(DATA_BUCKET).blob(name).download_as_bytes()
    return data.decode("utf-8", errors="replace")


@functions_framework.http
def analyse_text(request):
    """HTTP entry point: analyse a stored object or inline text.

    Args:
        request: Flask request with JSON {"object" or "text", "analyses"?}.
    Returns:
        JSON with the selected analyses, or an error with status 400/404.
    """
    body = request.get_json(silent=True) or {}

    selected = body.get("analyses") or list(ANALYSES)
    unknown = [a for a in selected if a not in ANALYSES]
    if unknown:
        return {"error": f"unknown analyses: {unknown}", "allowed": list(ANALYSES)}, 400

    if body.get("object"):
        try:
            text = read_object(body["object"])
        except NotFound:
            return {"error": f"object not found: {body['object']}"}, 404
    else:
        text = body.get("text")

    if not isinstance(text, str) or not text.strip():
        return {"error": "send JSON with an 'object' name or non-empty 'text'"}, 400

    results = analyse(text)
    return {"analyses": {name: results[name] for name in selected}}