"""
Dashboard modul til SmartCare+ serveren.
Login, dashboard og REST API beskyttet med bearer token.
"""

import os
import secrets
import time
from collections.abc import Callable

from apiflask import APIFlask, HTTPTokenAuth, abort
from apiflask.fields import String
from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import repository

TOKEN_LIFETIME_SEC = 8 * 60 * 60


def create_app(
    dispense: Callable[[int, int | None], bool],
    send_reminder: Callable[[int], bool],
) -> APIFlask:
    """
    Opretter Flask-appen. Funktionerne til pilleboks og armbånd gives med fra main.py.

    Args:
        dispense (Callable[[int, int | None], bool]): Udleverer en dosis.
        send_reminder (Callable[[int], bool]): Får en borgers armbånd til at vibrere.

    Returns:
        APIFlask: Den færdige app.
    """
    app = APIFlask(__name__, enable_openapi=False)
    app.secret_key = os.environ["SECRET_KEY"]
    app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Lax")
    auth = HTTPTokenAuth()
    tokens = {}

    def check_login(username: str, password: str) -> dict | None:
        """Returnerer medarbejderen, hvis brugernavn og adgangskode passer."""
        employee = repository.find_employee(username)
        if employee and check_password_hash(employee["password_hash"], password):
            return {key: employee[key] for key in ("employee_id", "name", "role")}
        return None

    def create_token(employee: dict) -> str:
        """Opretter et tilfældigt token, der udløber efter TOKEN_LIFETIME_SEC."""
        token = secrets.token_urlsafe(32)
        tokens[token] = (employee, time.time() + TOKEN_LIFETIME_SEC)
        return token

    def get_citizen_id() -> int:
        """Læser ?citizen= fra URL'en. Mangler den, svarer API'et 400."""
        citizen_id = request.args.get("citizen", type=int)
        if citizen_id is None:
            abort(400, "Parameteren citizen mangler")
        return citizen_id

    @auth.verify_token
    def verify_token(token: str | None) -> dict | None:
        """Returnerer None, hvis tokenet er ukendt eller udløbet. Så svares 401."""
        employee, expires = tokens.get(token, (None, 0))
        return employee if time.time() < expires else None

    @auth.get_user_roles
    def get_role(employee: dict) -> str:
        """Bruges til at begrænse endpoints til bestemte roller."""
        return employee["role"]

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Viser login-siden og logger ind med brugernavn og adgangskode."""
        if request.method == "POST":
            employee = check_login(
                request.form.get("username", ""), request.form.get("password", "")
            )
            if employee:
                session["token"] = create_token(employee)
                return redirect(url_for("dashboard"))
            flash("Forkert brugernavn eller adgangskode.")
        return render_template("login.html")

    @app.get("/logout")
    def logout():
        """Sletter tokenet og sender brugeren tilbage til login."""
        tokens.pop(session.pop("token", None), None)
        return redirect(url_for("login"))

    @app.get("/")
    @app.get("/dashboard")
    def dashboard():
        """Viser dashboardet, hvis brugeren er logget ind."""
        token = session.get("token")
        employee = verify_token(token)
        if employee is None:
            return redirect(url_for("login"))
        return render_template("dashboard.html", employee=employee, token=token)

    @app.post("/api/token")
    @app.input({"username": String(required=True), "password": String(required=True)})
    def token(json_data):
        """Udsteder et bearer token til API'et."""
        employee = check_login(json_data["username"], json_data["password"])
        if employee is None:
            abort(401, "Forkert brugernavn eller adgangskode")
        return {"token": create_token(employee)}

    @app.get("/api/citizens")
    @app.auth_required(auth)
    def citizens():
        """Alle borgere."""
        return repository.get_citizens()

    @app.get("/api/measurements")
    @app.auth_required(auth)
    def measurements():
        """Borgerens seneste målinger."""
        return repository.get_measurements(get_citizen_id())

    @app.get("/api/doses")
    @app.auth_required(auth)
    def doses():
        """Borgerens doser i dag med status."""
        return repository.get_doses_today(get_citizen_id())

    @app.get("/api/alarms")
    @app.auth_required(auth)
    def alarms():
        """Borgerens doser, der ikke er udleveret til tiden."""
        return repository.get_alarms(get_citizen_id())

    @app.post("/api/urgent/<int:dose_id>/approve")
    @app.auth_required(auth, roles=["health_staff"])
    def approve_urgent(dose_id: int):
        """Sundhedspersonale godkender og udleverer en akut dosis."""
        if not dispense(dose_id, auth.current_user["employee_id"]):
            abort(409, "Dosis kan ikke udleveres")
        return {"status": "Udleveret"}, 201

    @app.post("/api/reminder/<int:citizen_id>")
    @app.auth_required(auth, roles=["health_staff"])
    def reminder(citizen_id: int):
        """Sundhedspersonale får borgerens armbånd til at vibrere."""
        if not send_reminder(citizen_id):
            abort(404, "Borgeren har intet armbånd")
        return {"status": "Sendt"}, 202

    return app
