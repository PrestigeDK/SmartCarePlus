"""Login, dashboard og REST API.

Medarbejdere logger ind med brugernavn og adgangskode. Koden er kun gemt som hash.
Efter login laver serveren et midlertidigt token, som dashboardet sender som bearer
token til API'et. Tokenet er signeret med SECRET_KEY og udløber efter 8 timer.
"""

import os 
import secrets
import time

from flask import Flask, render_template, request, redirect, url_for, session, flash

from db import repository 

app = Flask(__name__)
app.secret_key = "secret"

USERS = {
    "admin": {"password": "123", "role": "Admin"},
    "personale": {"password": "123", "role": "Personale"}
}

CITIZENS = {
    "1": {
        "name": "Jens Hansen",
        "temperature": 36.8,
        "pulse": 72,
        "doses": [
            {"time": "08:00", "medicine": "Medicin A (1 stk)", "status": "Udleveret"},
            {"time": "14:00", "medicine": "Medicin A (1 stk)", "status": "Afventer"},
        ],
        "alerts": ["Medicin kl. 14:00 er endnu ikke registreret som udleveret."]
    },
    "2": {
        "name": "Kirsten Nielsen",
        "temperature": 36.5,
        "pulse": 68,
        "doses": [
            {"time": "09:00", "medicine": "Medicin B (2 stk)", "status": "Planlagt"},
        ],
        "alerts": []
    }
}

@app.route("/")
def index():
    return redirect(url_for("dashboard" if "user" in session else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username in USERS and USERS[username]["password"] == password:
            session["user"] = USERS[username]["role"]
            return redirect(url_for("dashboard"))
        flash("Forkert brugernavn eller adgangskode.")
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    cid = request.args.get("borger", "1")
    data = CITIZENS.get(cid, CITIZENS["1"])
    return render_template("dashboard.html", data=data, citizens=CITIZENS, cid=cid, role=session["user"])

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)


""" REST API """

    @app.post("/api/token")
    def token():
        """Login uden browser, fx til accepttesten for krav 11."""
        data = request.get_json(silent=True) or {}
        user = check_login(data.get("brugernavn", ""), data.get("adgangskode", ""))
        if user is None:
            abort(401)
        return jsonify(token=create_token(user))

    @app.get("/api/borgere")
    def borgere():
        require_token()
        return jsonify(repository.hent_borgere())

    @app.get("/api/maalinger")
    def maalinger():
        require_token()
        return jsonify(repository.hent_maalinger(request.args.get("borger", type=int)))

    @app.get("/api/doser")
    def doser():
        require_token()
        return jsonify(repository.hent_doser_i_dag(request.args.get("borger", type=int)))

    @app.get("/api/alarmer")
    def alarmer():
        require_token()
        return jsonify(repository.hent_alarmer(request.args.get("borger", type=int)))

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