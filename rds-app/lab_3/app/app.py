"""Health Chart: a shared clinician workspace for synthetic patient notes."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time

from flask import Flask, g, jsonify, redirect, render_template, request, url_for

PAGE_SIZE = 6
MAX_NOTE_LENGTH = 4000
NOTE_TYPES = ("Progress note", "Consultation", "Follow-up")
DEMO_PATIENTS = (
    ("Avery Brooks", "DEMO-1001", "1989-04-14"),
    ("Jordan Ellis", "DEMO-1002", "1976-09-22"),
    ("Samira Patel", "DEMO-1003", "2001-02-08"),
)


class InvalidPatient(ValueError):
    pass


def create_app(config=None):
    app = Flask(__name__, root_path=str(Path(__file__).resolve().parent))
    app.config.from_mapping(
        HEALTH_CHART_DB=os.environ.get("HEALTH_CHART_DB", ""),
        AWS_REGION=os.environ.get("AWS_REGION", "us-east-1"),
        SECRET_ID=os.environ.get("SECRET_ID", "lab/health-chart/mysql"),
        MAX_CONTENT_LENGTH=65536,
    )
    app.config.update(config or {})
    local = bool(app.config["HEALTH_CHART_DB"])
    marker = "?" if local else "%s"

    def mysql_credentials():
        import boto3
        client = boto3.client("secretsmanager", region_name=app.config["AWS_REGION"])
        return json.loads(client.get_secret_value(SecretId=app.config["SECRET_ID"])["SecretString"])

    def connect(with_database=True):
        if local:
            connection = sqlite3.connect(app.config["HEALTH_CHART_DB"], timeout=10)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            return connection
        import pymysql
        credentials = mysql_credentials()
        return pymysql.connect(
            host=credentials["host"], user=credentials["username"],
            password=credentials["password"], port=int(credentials.get("port", 3306)),
            database=credentials.get("dbname", "labdb") if with_database else None,
            charset="utf8mb4", connect_timeout=5, read_timeout=35, write_timeout=15,
            autocommit=True, cursorclass=pymysql.cursors.DictCursor,
        )

    def init_db():
        if local:
            Path(app.config["HEALTH_CHART_DB"]).parent.mkdir(parents=True, exist_ok=True)
            with closing(connect()) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute("CREATE TABLE IF NOT EXISTS patients (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, mrn TEXT NOT NULL UNIQUE, date_of_birth TEXT NOT NULL)")
                connection.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT NOT NULL)")
                columns = {row["name"] for row in connection.execute("PRAGMA table_info(notes)")}
                for name, definition in {"patient_id": "INTEGER REFERENCES patients(id)", "author": "TEXT", "note_type": "TEXT", "created_at": "TEXT"}.items():
                    if name not in columns:
                        connection.execute(f"ALTER TABLE notes ADD COLUMN {name} {definition}")
                connection.execute("CREATE INDEX IF NOT EXISTS notes_patient_id ON notes(patient_id, id)")
                connection.commit()
            return
        credentials = mysql_credentials()
        database = credentials.get("dbname", "labdb")
        if not isinstance(database, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", database):
            raise ValueError("Invalid database name in the configured secret")
        with closing(connect(with_database=False)) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(%s, 30) AS acquired", ("health_chart_schema",))
            if cursor.fetchone()["acquired"] != 1:
                raise TimeoutError("Schema migration lock unavailable")
            try:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
                cursor.execute(f"USE `{database}`")
                cursor.execute("CREATE TABLE IF NOT EXISTS patients (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) NOT NULL, mrn VARCHAR(40) NOT NULL UNIQUE, date_of_birth DATE NOT NULL)")
                cursor.execute("CREATE TABLE IF NOT EXISTS notes (id INT AUTO_INCREMENT PRIMARY KEY, note TEXT NOT NULL)")
                cursor.execute("SHOW COLUMNS FROM notes")
                columns = {row["Field"]: row["Type"].lower() for row in cursor.fetchall()}
                if columns["note"].startswith("varchar"):
                    cursor.execute("ALTER TABLE notes MODIFY COLUMN note TEXT NOT NULL")
                for name, definition in {"patient_id": "INT NULL", "author": "VARCHAR(80) NULL", "note_type": "VARCHAR(32) NULL", "created_at": "DATETIME NULL"}.items():
                    if name not in columns:
                        cursor.execute(f"ALTER TABLE notes ADD COLUMN {name} {definition}")
                cursor.execute("SHOW INDEX FROM notes WHERE Key_name = 'notes_patient_id'")
                if not cursor.fetchone():
                    cursor.execute("CREATE INDEX notes_patient_id ON notes(patient_id, id)")
            finally:
                cursor.execute("SELECT RELEASE_LOCK(%s)", ("health_chart_schema",))

    def seed_demo():
        prefix = "INSERT OR IGNORE" if local else "INSERT IGNORE"
        with closing(connect()) as connection, closing(connection.cursor()) as cursor:
            cursor.executemany(f"{prefix} INTO patients (name, mrn, date_of_birth) VALUES ({marker}, {marker}, {marker})", DEMO_PATIENTS)
            connection.commit()

    app.init_db = init_db
    app.seed_demo = seed_demo
    if local:
        init_db()

    def read_chart():
        q = request.args.get("q", "").strip()[:MAX_NOTE_LENGTH]
        page = min(max(request.args.get("page", 1, type=int), 1), 100000)
        legacy = request.args.get("legacy") == "1"
        with closing(connect()) as connection, closing(connection.cursor()) as cursor:
            cursor.execute("SELECT id, name, mrn, date_of_birth FROM patients ORDER BY name")
            patients = [dict(row) for row in cursor.fetchall()]
            for patient in patients:
                patient["date_of_birth"] = str(patient["date_of_birth"])
            selected = None
            if not legacy and patients:
                posted = request.get_json(silent=True) if request.is_json else request.form
                requested = (str(posted.get("patient_id", "")) if request.method == "POST" and hasattr(posted, "get")
                             else request.args.get("patient_id", str(patients[0]["id"])))
                selected = next((patient for patient in patients if str(patient["id"]) == requested), None)
                if selected is None:
                    raise InvalidPatient("Choose a patient from the chart list.")
            cursor.execute("SELECT COUNT(*) AS count FROM notes WHERE patient_id IS NULL")
            unassigned_count = cursor.fetchone()["count"]
            where = " WHERE patient_id IS NULL" if legacy else f" WHERE patient_id = {marker}"
            params = () if legacy else (selected["id"] if selected else -1,)
            cursor.execute("SELECT COUNT(*) AS count FROM notes" + where, params)
            total_count = cursor.fetchone()["count"]
            if q:
                pattern = "%" + q.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
                where += f" AND note LIKE {marker} ESCAPE '!'"
                params += (pattern,)
                cursor.execute("SELECT COUNT(*) AS count FROM notes" + where, params)
                filtered_count = cursor.fetchone()["count"]
            else:
                filtered_count = total_count
            page = min(page, max(1, (filtered_count + PAGE_SIZE - 1) // PAGE_SIZE))
            cursor.execute("SELECT id, note, author, note_type, created_at FROM notes" + where + f" ORDER BY id DESC LIMIT {marker} OFFSET {marker}", params + (PAGE_SIZE, (page - 1) * PAGE_SIZE))
            notes = [dict(row) for row in cursor.fetchall()]
            for note in notes:
                note["created_at"] = str(note["created_at"]) + " UTC" if note["created_at"] else ""
        return dict(patients=patients, selected_patient=selected, patient_id=selected["id"] if selected else None,
                    legacy=legacy, unassigned_count=unassigned_count, notes=notes, total_count=total_count,
                    filtered_count=filtered_count, q=q, page=page, has_next=page * PAGE_SIZE < filtered_count)

    def render_workspace(error="", note_value="", author_value="Dr. Morgan Chen", note_type_value=NOTE_TYPES[0], status=200):
        try:
            context = read_chart()
        except Exception as problem:
            app.logger.warning("Chart unavailable (%s)", type(problem).__name__)
            context = dict(patients=[], selected_patient=None, patient_id=None, legacy=False, unassigned_count=0,
                           notes=[], total_count=0, filtered_count=0, q="", page=1, has_next=False)
            error = error or (str(problem) if isinstance(problem, InvalidPatient) else "Charts are temporarily unavailable. Please try again shortly.")
            if status == 200:
                status = 400 if isinstance(problem, InvalidPatient) else 503
        return render_template("index.html", **context, error=error, note_value=note_value,
                               author_value=author_value, note_type_value=note_type_value,
                               saved=request.args.get("saved") == "1" and not error, csrf_token=g.csrf_token), status

    @app.before_request
    def prepare_csrf():
        token = request.cookies.get("health_chart_csrf", "")
        g.csrf_token = token if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) else secrets.token_urlsafe(32)
        if request.method == "POST":
            payload = request.get_json(silent=True) if request.is_json else request.form
            supplied = payload.get("csrf_token", "") if hasattr(payload, "get") else ""
            if (not isinstance(supplied, str) or token != g.csrf_token or not token or
                    not hmac.compare_digest(token, supplied) or request.headers.get("Sec-Fetch-Site") == "cross-site"):
                return render_workspace("This form has expired. Reload the page and try again.", status=403)

    @app.after_request
    def security_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        if hasattr(g, "csrf_token"):
            response.set_cookie("health_chart_csrf", g.csrf_token, httponly=True, secure=not local, samesite="Lax")
        return response

    @app.get("/")
    def home():
        return render_workspace()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/list")
    def list_notes():
        try:
            return jsonify(**read_chart(), csrf_token=g.csrf_token)
        except InvalidPatient:
            return jsonify(error="Choose a patient from the chart list."), 400
        except Exception as problem:
            app.logger.warning("Chart unavailable (%s)", type(problem).__name__)
            return jsonify(error="Charts temporarily unavailable. Please try again."), 503

    @app.post("/add")
    def add_note():
        payload = request.get_json(silent=True) if request.is_json else request.form
        if not hasattr(payload, "get"):
            return render_workspace("Submit a patient, author, note type, and note text.", status=400)
        value, author, note_type = payload.get("note", ""), payload.get("author", ""), payload.get("note_type", "")
        patient_id = str(payload.get("patient_id", ""))
        if not all(isinstance(item, str) for item in (value, author, note_type)):
            return render_workspace("Submit text for the author, note type, and note.", status=400)
        note, author = value.strip(), author.strip()
        error = ""
        if not patient_id.isascii() or not patient_id.isdigit() or not 1 <= len(patient_id) <= 10:
            error = "Choose a patient before adding a chart note."
        elif not author or len(author) > 80 or "\x00" in author:
            error = "Enter a clinician name of 1 to 80 characters."
        elif note_type not in NOTE_TYPES:
            error = "Choose a supported note type."
        elif not note or len(note) > MAX_NOTE_LENGTH or "\x00" in note:
            error = "Enter a note of 1 to 4,000 characters without unsupported characters."
        if error:
            return render_workspace(error, value, author, note_type, status=400)
        try:
            with closing(connect()) as connection, closing(connection.cursor()) as cursor:
                cursor.execute(f"SELECT id FROM patients WHERE id = {marker}", (int(patient_id),))
                if not cursor.fetchone():
                    return render_workspace("The selected patient does not exist. Choose a patient from the chart list.", value, author, note_type, status=400)
                cursor.execute(f"INSERT INTO notes (patient_id, author, note_type, note, created_at) VALUES ({marker}, {marker}, {marker}, {marker}, {marker})",
                               (int(patient_id), author, note_type, note, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")))
                connection.commit()
        except Exception as problem:
            app.logger.warning("Chart note save failed (%s)", type(problem).__name__)
            return render_workspace("We couldn’t save this note. Your text is still here; please try again.", value, author, note_type, status=503)
        return redirect(url_for("home", patient_id=patient_id, saved="1") + "#my-notes", code=303)

    @app.errorhandler(413)
    def body_too_large(_error):
        return render_workspace("This request is too large. Keep the note to 4,000 characters or fewer.", status=413)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-db", action="store_true", help="Migrate the compatible notes schema and exit")
    parser.add_argument("--seed-demo", action="store_true", help="Idempotently add three synthetic patients; never add clinical notes")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    application = create_app()
    if args.init_db:
        for attempt in range(24):
            try:
                application.init_db()
                if args.seed_demo:
                    application.seed_demo()
                break
            except Exception as problem:
                application.logger.warning("Database initialization attempt %s failed (%s)", attempt + 1, type(problem).__name__)
                if attempt == 23:
                    raise SystemExit("Database initialization failed; inspect secret access and database connectivity.")
                time.sleep(5)
    else:
        if args.seed_demo:
            application.seed_demo()
        application.run(host="127.0.0.1", port=args.port, debug=False)
