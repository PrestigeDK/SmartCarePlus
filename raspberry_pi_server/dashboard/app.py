from flask import Flask, render_template, request, redirect, url_for, session, flash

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