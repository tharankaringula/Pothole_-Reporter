import math, os, secrets, sqlite3, uuid
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "potholes.db")
UPLOADS = os.path.join(BASE, "uploads")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")  # change this
STATUSES = ["Reported", "In progress", "Fixed"]

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("""CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY, lat REAL, lng REAL, photo TEXT, description TEXT,
            status TEXT DEFAULT 'Reported', count INTEGER DEFAULT 1,
            created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()

def csrf_token():
    session.setdefault("csrf", secrets.token_hex(16))
    return session["csrf"]
app.jinja_env.globals["csrf_token"] = csrf_token

@app.before_request
def check_csrf():
    if request.method == "POST" and request.form.get("csrf") != session.get("csrf", ""):
        abort(400)

def metres(a, b, c, d):
    """Haversine distance between two points."""
    p1, p2 = math.radians(a), math.radians(c)
    h = (math.sin((p2 - p1) / 2) ** 2 +
         math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2)
    return 12742000 * math.asin(math.sqrt(h))

def image_type(data):
    if data.startswith(b"\xff\xd8\xff"): return "jpg"
    if data.startswith(b"\x89PNG"): return "png"
    return None

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/reports")
def api_reports():
    return jsonify([dict(r) for r in db().execute("SELECT * FROM reports")])

@app.post("/report")
def report():
    try:
        lat, lng = float(request.form["lat"]), float(request.form["lng"])
        assert -90 <= lat <= 90 and -180 <= lng <= 180
    except (KeyError, ValueError, AssertionError):
        flash("Pick the pothole's location on the map.")
        return redirect(url_for("index"))
    file = request.files.get("photo")
    data = file.read() if file else b""
    ext = image_type(data)
    if not ext:
        flash("Add a JPG or PNG photo.")
        return redirect(url_for("index"))
    for r in db().execute("SELECT * FROM reports WHERE status != 'Fixed'"):
        if metres(lat, lng, r["lat"], r["lng"]) <= 20:
            db().execute("UPDATE reports SET count = count + 1 WHERE id = ?", (r["id"],))
            db().commit()
            flash("This pothole was already reported. We added your report to it.")
            return redirect(url_for("index"))
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(UPLOADS, name), "wb") as f:
        f.write(data)
    db().execute("INSERT INTO reports(lat,lng,photo,description) VALUES(?,?,?,?)",
                 (lat, lng, name, request.form.get("description", "")[:300]))
    db().commit()
    flash("Report saved.")
    return redirect(url_for("index"))

@app.route("/uploads/<name>")
def uploads(name):
    return send_from_directory(UPLOADS, name)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("password", "").encode(), ADMIN_PASSWORD.encode()):
            session["admin"] = True
        else:
            flash("Wrong password.")
        return redirect(url_for("admin"))
    if not session.get("admin"):
        return render_template("admin.html", reports=None)
    rows = db().execute("SELECT * FROM reports ORDER BY count DESC, id DESC").fetchall()
    totals = {s: sum(r["status"] == s for r in rows) for s in STATUSES}
    return render_template("admin.html", reports=rows, totals=totals, statuses=STATUSES)

@app.post("/admin/status/<int:rid>")
def set_status(rid):
    if not session.get("admin"):
        abort(403)
    if request.form.get("status") in STATUSES:
        db().execute("UPDATE reports SET status = ? WHERE id = ?", (request.form["status"], rid))
        db().commit()
    return redirect(url_for("admin"))

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=False)
