import os

import google.auth.transport.requests
import google.oauth2.id_token
import requests
from flask import Flask, jsonify

app = Flask(__name__)

FUNCTION_URL = os.environ.get("FUNCTION_URL", "http://localhost:8081")


@app.route("/")
def index():
    """Call the cloud function with an ID token and return its reply.

    Returns:
        JSON with Flask greeting and function response.
    """
    token = google.oauth2.id_token.fetch_id_token(
        google.auth.transport.requests.Request(), FUNCTION_URL
    )
    resp = requests.get(
        FUNCTION_URL, headers={"Authorization": f"Bearer {token}"}, timeout=10
    ).json()
    return jsonify({"flask": "hello from gateway", "function_said": resp})


if __name__ == "__main__":
    app.run(port=5000, debug=True)