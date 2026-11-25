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

    def get_session_employee() -> dict | None:
        """Returnerer den medarbejder, der er logget ind i browseren, eller None."""
        return verify_token(session.get("token"))

    def require_staff_form() -> dict:
        """
        Tjekker at en formular kommer fra en indlogget sundhedsmedarbejder.
        CSRF-tokenet sikrer, at formularen er sendt fra vores eget dashboard.

        Returns:
            dict: Medarbejderen der har sendt formularen.
        """
        employee = get_session_employee()
        if employee is None:
            abort(401, "Du er ikke logget ind")
        if not secrets.compare_digest(
            request.form.get("csrf_token", ""), session.get("csrf_token", "")
        ):
            abort(400, "Ugyldig formular")
        if employee["role"] != "health_staff":
            abort(403, "Kun sundhedspersonale må gøre dette")
        return employee

    def back_to_dashboard():
        """Sender brugeren tilbage til dashboardet for den samme borger."""
        citizen_id = request.form.get("citizen", type=int)
        return redirect(url_for("dashboard", citizen=citizen_id))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Viser login-siden og logger ind med brugernavn og adgangskode."""
        if request.method == "POST":
            employee = check_login(
                request.form.get("username", ""), request.form.get("password", "")
            )
            if employee:
                session["token"] = create_token(employee)
                session["csrf_token"] = secrets.token_urlsafe(32)
                return redirect(url_for("dashboard"))
            flash("Forkert brugernavn eller adgangskode.", "error")
        return render_template("login.html")

    @app.get("/logout")
    def logout():
        """Sletter tokenet og sender brugeren tilbage til login."""
        tokens.pop(session.pop("token", None), None)
        session.pop("csrf_token", None)
        return redirect(url_for("login"))

    @app.get("/")
    @app.get("/dashboard")
    def dashboard():
        """Viser den valgte borgers målinger, doser og alarmer. Kræver login."""
        employee = get_session_employee()
        if employee is None:
            return redirect(url_for("login"))

        citizens = repository.get_citizens()
        citizen_id = request.args.get("citizen", type=int)
        if citizen_id is None and citizens:
            citizen_id = citizens[0]["citizen_id"]

        measurements = []
        doses = []
        alarms = []
        if citizen_id is not None:
            measurements = repository.get_measurements(citizen_id)
            doses = repository.get_doses_today(citizen_id)
            alarms = repository.get_alarms(citizen_id)

        return render_template(
            "dashboard.html",
            employee=employee,
            is_health_staff=employee["role"] == "health_staff",
            csrf_token=session.get("csrf_token", ""),
            citizens=citizens,
            citizen_id=citizen_id,
            latest=measurements[0] if measurements else None,
            doses=doses,
            alarms=alarms,
        )

    @app.post("/dashboard/urgent/<int:dose_id>/approve")
    def dashboard_approve_urgent(dose_id: int):
        """Dashboardets knap til at godkende og udlevere en akut dosis."""
        employee = require_staff_form()
        # Planlagte doser udleveres kun af planlæggeren, aldrig manuelt
        if not repository.is_urgent_dose(dose_id):
            flash("Kun akutte doser kan godkendes manuelt.", "error")
        elif dispense(dose_id, employee["employee_id"]):
            flash("Dosis er godkendt og sendt til pilleboksen.", "success")
        else:
            flash("Dosis kan ikke udleveres.", "error")
        return back_to_dashboard()

    @app.post("/dashboard/reminder/<int:citizen_id>")
    def dashboard_reminder(citizen_id: int):
        """Dashboardets knap til at få borgerens armbånd til at vibrere."""
        require_staff_form()
        if send_reminder(citizen_id):
            flash("Påmindelse sendt til armbåndet.", "success")
        else:
            flash("Borgeren har intet armbånd.", "error")
        return back_to_dashboard()

    @app.get("/api/health")
    def health():
        """
        Bruges af health_check.sh. Kræver ikke login og viser ingen data.
        Svarer 503, hvis databasen ikke kan nås.
        """
        try:
            repository.check_database()
        except Exception:
            app.logger.exception("Health check: databasen svarer ikke")
            abort(503, "Databasen svarer ikke")
        return {"status": "ok"}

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
        """
        Sundhedspersonale godkender og udleverer en akut dosis.
        Planlagte og ukendte doser afvises, før pilleboksen får besked.
        """
        if not repository.is_urgent_dose(dose_id):
            abort(409, "Kun akutte doser kan godkendes manuelt")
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
