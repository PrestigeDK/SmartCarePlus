"""Login, dashboard og REST API med bearer token."""

import os
import secrets
import time

from apiflask import APIFlask, HTTPTokenAuth, abort
from apiflask.fields import String
from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import repository

TOKEN_LIFETIME = 8 * 60 * 60


def create_app(dispense, send_reminder) -> APIFlask:
    """Opretter appen. Funktionerne til pilleboks og armbånd gives med fra main.py."""
    app = APIFlask(__name__, enable_openapi=False)
    app.secret_key = os.environ["SECRET_KEY"]
    app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Lax")
    auth = HTTPTokenAuth()
    tokens = {}

    def check_login(username: str, password: str) -> dict | None:
        employee = repository.find_employee(username)
        if employee and check_password_hash(employee["password_hash"], password):
            return {key: employee[key] for key in ("employee_id", "name", "role")}
        return None

    def create_token(employee: dict) -> str:
        token = secrets.token_urlsafe(32)
        tokens[token] = (employee, time.time() + TOKEN_LIFETIME)
        return token

    @auth.verify_token
    def find_employee(token: str | None) -> dict | None:
        """Returnerer None, hvis tokenet er ukendt eller udløbet. Så svarer API'et 401."""
        employee, expires = tokens.get(token, (None, 0))
        return employee if time.time() < expires else None

    @auth.get_user_roles
    def get_role(employee: dict) -> str:
        return employee["role"]

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            employee = check_login(request.form.get("username", ""), request.form.get("password", ""))
            if employee:
                session["token"] = create_token(employee)
                return redirect(url_for("dashboard"))
            flash("Forkert brugernavn eller adgangskode.")
        return render_template("login.html")

    @app.get("/logout")
    def logout():
        tokens.pop(session.pop("token", None), None)
        return redirect(url_for("login"))

    @app.get("/")
    @app.get("/dashboard")
    def dashboard():
        token = session.get("token")
        employee = find_employee(token)
        if employee is None:
            return redirect(url_for("login"))
        return render_template("dashboard.html", employee=employee, token=token)

    @app.post("/api/token")
    @app.input({"username": String(required=True), "password": String(required=True)})
    def token(json_data):
        employee = check_login(json_data["username"], json_data["password"])
        if employee is None:
            abort(401, "Forkert brugernavn eller adgangskode")
        return {"token": create_token(employee)}

    @app.get("/api/citizens")
    @app.auth_required(auth)
    def citizens():
        return repository.get_citizens()

    @app.get("/api/measurements")
    @app.auth_required(auth)
    def measurements():
        return repository.get_measurements(request.args.get("citizen", type=int))

    @app.get("/api/doses")
    @app.auth_required(auth)
    def doses():
        return repository.get_doses_today(request.args.get("citizen", type=int))

    @app.get("/api/alarms")
    @app.auth_required(auth)
    def alarms():
        return repository.get_alarms(request.args.get("citizen", type=int))

    @app.post("/api/urgent/<int:dose_id>/approve")
    @app.auth_required(auth, roles=["health_staff"])
    def approve_urgent(dose_id):
        if not dispense(dose_id, auth.current_user["employee_id"]):
            abort(409, "Dosis kan ikke udleveres")
        return {"status": "Udleveret"}, 201

    @app.post("/api/reminder/<int:citizen_id>")
    @app.auth_required(auth, roles=["health_staff"])
    def reminder(citizen_id):
        if not send_reminder(citizen_id):
            abort(404, "Borgeren har intet armbånd")
        return {"status": "Sendt"}, 202

    return app