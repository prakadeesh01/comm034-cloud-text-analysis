import os

import google.auth.transport.requests
import google.oauth2.id_token
import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

FUNCTION_URL = os.environ.get("FUNCTION_URL", "http://localhost:8081")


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
        timeout=30,
    )
    return resp.json(), resp.status_code


@app.route("/")
def index():
    """Health check for the gateway.

    Returns:
        JSON status message.
    """
    return jsonify({"status": "gateway running", "try": "POST /analyse"})


@app.route("/analyse", methods=["POST"])
def analyse():
    """Forward a text-analysis request to the cloud function.

    Returns:
        The function's JSON reply and status code.
    """
    body, status = call_function(request.get_json(silent=True) or {})
    return jsonify(body), status


if __name__ == "__main__":
    app.run(port=5000, debug=True)
