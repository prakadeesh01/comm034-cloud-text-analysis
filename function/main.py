import functions_framework

from analysis import ANALYSES, analyse


@functions_framework.http
def analyse_text(request):
    """HTTP entry point: analyse the text in the JSON body.

    Args:
        request: Flask request with JSON {"text", "analyses"?}.
    Returns:
        JSON with the selected analyses, or an error with status 400.
    """
    body = request.get_json(silent=True) or {}
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return {"error": "send JSON with a non-empty 'text' field"}, 400

    selected = body.get("analyses") or list(ANALYSES)
    unknown = [a for a in selected if a not in ANALYSES]
    if unknown:
        return {"error": f"unknown analyses: {unknown}", "allowed": list(ANALYSES)}, 400

    results = analyse(text)
    return {"analyses": {name: results[name] for name in selected}}
