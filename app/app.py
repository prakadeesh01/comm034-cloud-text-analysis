import os

import requests
from flask import Flask, jsonify

app = Flask(__name__)

FUNCTION_URL = os.environ.get("FUNCTION_URL", "http://localhost:8081")


@app.route("/")
def index():
    """Call the cloud function and return its reply.

    Returns:
        JSON with Flask greeting and function response.
    """
    resp = requests.get(FUNCTION_URL, timeout=10).json()
    return jsonify({"flask": "hello from gateway", "function_said": resp})


if __name__ == "__main__":
    app.run(port=5000, debug=True)
