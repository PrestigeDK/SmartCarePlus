"""REST API og dashboard.

Alle /api-endpoints kræver et bearer token. Tokens og roller indlæses fra
miljøvariablen API_TOKENS i formatet "token:rolle:medarbejder_id,...",
så ingen koder står i koden.
"""

import os

from flask import Flask, abort, jsonify, request, send_from_directory

from db import repository

DASHBOARD_DIR = os.path.join(os.path.dirname(__file__), "..", "dashboard")


def load_tokens() -> dict:
    """Laver API_TOKENS om til et opslag: token -> {rolle, medarbejder_id}."""
    tokens = {}
    for entry in os.environ.get("API_TOKENS", "").split(","):
        if entry.strip():
            token, rolle, medarbejder_id = entry.strip().split(":")
            tokens[token] = {"rolle": rolle, "medarbejder_id": int(medarbejder_id)}
    return tokens


def create_app(udlever, send_paamindelse) -> Flask:
    """Opretter Flask-appen. Funktionerne til pilleboks og armbånd gives med udefra,
    så API'et ikke selv skal kende til UART og MQTT."""
    app = Flask(__name__)
    tokens = load_tokens()

    def require_token(rolle: str | None = None) -> dict:
        """Stopper kaldet med 401 uden gyldigt token og 403 ved forkert rolle."""
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            abort(401)
        user = tokens.get(header.removeprefix("Bearer "))
        if user is None:
            abort(401)
        if rolle and user["rolle"] != rolle:
            abort(403)
        return user

    @app.get("/")
    def dashboard():
        return send_from_directory(DASHBOARD_DIR, "index.html")

    @app.get("/api/maalinger")
    def maalinger():
        require_token()
        return jsonify(repository.hent_maalinger())

    @app.get("/api/udleveringer")
    def udleveringer():
        require_token()
        return jsonify(repository.hent_udleveringer())

    @app.get("/api/alarmer")
    def alarmer():
        require_token()
        return jsonify(repository.hent_alarmer())

    @app.get("/api/akut")
    def akutte_doser():
        require_token()
        return jsonify(repository.hent_akutte_doser())

    @app.post("/api/akut/<int:dosis_id>/godkend")
    def godkend_akut(dosis_id):
        user = require_token("sundhedspersonale")
        if not udlever(dosis_id, user["medarbejder_id"]):
            return jsonify(error="Dosis kan ikke udleveres"), 409
        return jsonify(status="udleveret"), 201

    @app.post("/api/paamindelse/<int:borger_id>")
    def paamindelse(borger_id):
        require_token("sundhedspersonale")
        if not send_paamindelse(borger_id):
            return jsonify(error="Borgeren har intet armbånd"), 404
        return jsonify(status="sendt"), 202

    return app
