"""Health Chart: a shared clinician workspace for synthetic patient notes."""
import argparse
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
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


class ChartError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class InvalidPatient(ChartError):
    pass


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def text_field(values, key, label, limit, multiline=False):
    value = values.get(key, "")
    if not isinstance(value, str):
        raise ChartError(f"Enter text for {label.lower()}.")
    value = value.strip()
    if not value or len(value) > limit or "\x00" in value or (not multiline and any(ord(c) < 32 for c in value)):
        raise ChartError(f"{label} must contain 1 to {limit:,} characters.")
    return value


def positive_number(value, label="Record"):
    if type(value) not in (str, int) or not re.fullmatch(r"[0-9]{1,10}", str(value)) or int(value) < 1:
        raise ChartError(f"Choose a valid {label.lower()}.")
    return int(value)


def record(row):
    result = dict(row)
    for key, value in result.items():
        if isinstance(value, (datetime, date)):
            result[key] = value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if result.get("signed_patient") and isinstance(result["signed_patient"], str):
        result["signed_patient"] = json.loads(result["signed_patient"])
    return result


def display_record(row):
    result = record(row)
    for key in ("created_at", "signed_at", "updated_at", "changed_at"):
        if result.get(key):
            result[key] = str(result[key]) + " UTC"
    return result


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

    @contextmanager
    def transaction():
        with closing(connect()) as connection, closing(connection.cursor()) as cursor:
            if local:
                cursor.execute("BEGIN IMMEDIATE")
            else:
                connection.begin()
            try:
                yield cursor
                connection.commit()
            except Exception:
                connection.rollback()
                raise

    def init_db():
        note_columns = {
            "patient_id": "INTEGER REFERENCES patients(id)" if local else "INT NULL",
            "author": "VARCHAR(80) NULL", "note_type": "VARCHAR(32) NULL",
            "created_at": "DATETIME NULL", "status": "VARCHAR(16) NOT NULL DEFAULT 'draft'",
            "version": "INT NOT NULL DEFAULT 1", "signed_by": "VARCHAR(80) NULL",
            "signed_at": "DATETIME NULL", "signed_patient": "TEXT NULL",
            "amends_note_id": "INT NULL", "amendment_reason": "VARCHAR(500) NULL",
            "updated_at": "DATETIME NULL",
        }
        patient_columns = {"version": "INT NOT NULL DEFAULT 1", "demo_key": "VARCHAR(40) NULL", "updated_at": "DATETIME NULL"}
        history_columns = ("entity_type VARCHAR(16) NOT NULL, entity_id INT NOT NULL, version INT NOT NULL, "
                           "action VARCHAR(24) NOT NULL, changed_by VARCHAR(80) NOT NULL, changed_at DATETIME NOT NULL, "
                           "reason VARCHAR(500) NOT NULL, snapshot TEXT NOT NULL, UNIQUE(entity_type, entity_id, version)")
        if local:
            Path(app.config["HEALTH_CHART_DB"]).parent.mkdir(parents=True, exist_ok=True)
            with transaction() as cursor:
                cursor.execute("CREATE TABLE IF NOT EXISTS patients (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, mrn TEXT NOT NULL UNIQUE, date_of_birth TEXT NOT NULL)")
                cursor.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT NOT NULL)")
                for table, additions in (("patients", patient_columns), ("notes", note_columns)):
                    columns = {row["name"] for row in cursor.execute(f"PRAGMA table_info({table})")}
                    for name, definition in additions.items():
                        if name not in columns:
                            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                cursor.execute("CREATE INDEX IF NOT EXISTS notes_patient_id ON notes(patient_id, id)")
                cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS patients_demo_key ON patients(demo_key)")
                cursor.execute("CREATE TABLE IF NOT EXISTS chart_history (id INTEGER PRIMARY KEY AUTOINCREMENT, " + history_columns + ")")
            return
        credentials = mysql_credentials()
        database = credentials.get("dbname", "labdb")
        if not isinstance(database, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", database):
            raise ValueError("Invalid database name in the configured secret")
        quoted_database = chr(96) + database + chr(96)
        with closing(connect(with_database=False)) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(%s, 30) AS acquired", ("health_chart_schema",))
            if cursor.fetchone()["acquired"] != 1:
                raise TimeoutError("Schema migration lock unavailable")
            try:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS {quoted_database}")
                cursor.execute(f"USE {quoted_database}")
                cursor.execute("CREATE TABLE IF NOT EXISTS patients (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) NOT NULL, mrn VARCHAR(40) NOT NULL UNIQUE, date_of_birth DATE NOT NULL)")
                cursor.execute("CREATE TABLE IF NOT EXISTS notes (id INT AUTO_INCREMENT PRIMARY KEY, note TEXT NOT NULL)")
                for table, additions in (("notes", note_columns), ("patients", patient_columns)):
                    cursor.execute(f"SHOW COLUMNS FROM {table}")
                    columns = {row["Field"]: row["Type"].lower() for row in cursor.fetchall()}
                    if table == "notes" and columns["note"].startswith("varchar"):
                        cursor.execute("ALTER TABLE notes MODIFY COLUMN note TEXT NOT NULL")
                    for name, definition in additions.items():
                        if name not in columns:
                            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                for table, index, definition in (("notes", "notes_patient_id", "INDEX notes_patient_id ON notes(patient_id, id)"),
                                                  ("patients", "patients_demo_key", "UNIQUE INDEX patients_demo_key ON patients(demo_key)")):
                    cursor.execute(f"SHOW INDEX FROM {table} WHERE Key_name = '{index}'")
                    if not cursor.fetchone():
                        cursor.execute("CREATE " + definition)
                cursor.execute("CREATE TABLE IF NOT EXISTS chart_history (id INT AUTO_INCREMENT PRIMARY KEY, " + history_columns + ")")
            finally:
                cursor.execute("SELECT RELEASE_LOCK(%s)", ("health_chart_schema",))

    def load_row(cursor, entity, identity, lock=False):
        table = "notes" if entity == "note" else "patients"
        query = f"SELECT * FROM {table} WHERE id = {marker}"
        if lock and not local:
            query += " FOR UPDATE"
        cursor.execute(query, (identity,))
        row = cursor.fetchone()
        if row is None or (entity == "note" and row["patient_id"] is None):
            raise ChartError("This chart record is unavailable.", 404)
        return record(row)

    def add_history(cursor, entity, row, action, actor, reason=""):
        snapshot = {key: value for key, value in row.items() if key != "demo_key"}
        cursor.execute(
            f"INSERT INTO chart_history (entity_type, entity_id, version, action, changed_by, changed_at, reason, snapshot) VALUES ({', '.join([marker] * 8)})",
            (entity, row["id"], row["version"], action, actor, utc_now(), reason,
             json.dumps(snapshot, ensure_ascii=False, sort_keys=True)),
        )

    def ensure_baseline(cursor, entity, row):
        cursor.execute(f"SELECT id FROM chart_history WHERE entity_type = {marker} AND entity_id = {marker} AND version = {marker}",
                       (entity, row["id"], row["version"]))
        if cursor.fetchone() is None:
            add_history(cursor, entity, row, "baseline", "Historical record",
                        "State retained before the first tracked change; original attribution may be unavailable.")

    def seed_demo():
        with transaction() as cursor:
            for name, mrn, birthdate in DEMO_PATIENTS:
                cursor.execute(f"SELECT id FROM patients WHERE demo_key = {marker}", (mrn,))
                if cursor.fetchone():
                    continue
                # The stable seed key survives demographic and MRN edits.
                cursor.execute(f"SELECT id FROM patients WHERE mrn = {marker}", (mrn,))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute(f"UPDATE patients SET demo_key = {marker} WHERE id = {marker} AND demo_key IS NULL", (mrn, existing["id"]))
                    continue
                cursor.execute(f"INSERT INTO patients (name, mrn, date_of_birth, demo_key) VALUES ({', '.join([marker] * 4)})",
                               (name, mrn, birthdate, mrn))
                add_history(cursor, "patient", load_row(cursor, "patient", cursor.lastrowid), "created", "Demo seed")

    app.init_db = init_db
    app.seed_demo = seed_demo
    if local:
        init_db()

    def history_rows(cursor, entity, identity):
        # ponytail: full history for this small lab; paginate if a chart accumulates many revisions.
        cursor.execute(f"SELECT version, action, changed_by, changed_at, reason, snapshot FROM chart_history WHERE entity_type = {marker} AND entity_id = {marker} ORDER BY version",
                       (entity, identity))
        rows = []
        for row in cursor.fetchall():
            item = display_record(row)
            item["snapshot"] = json.loads(item["snapshot"])
            rows.append(item)
        return rows

    def read_chart():
        q = request.args.get("q", "").strip()[:MAX_NOTE_LENGTH]
        page = min(max(request.args.get("page", 1, type=int), 1), 100000)
        legacy = request.args.get("legacy") == "1" and request.method == "GET"
        with closing(connect()) as connection, closing(connection.cursor()) as cursor:
            cursor.execute("SELECT id, name, mrn, date_of_birth, version FROM patients ORDER BY name")
            patients = [record(row) for row in cursor.fetchall()]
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
            cursor.execute("SELECT * FROM notes" + where + f" ORDER BY id DESC LIMIT {marker} OFFSET {marker}", params + (PAGE_SIZE, (page - 1) * PAGE_SIZE))
            notes = [display_record(row) for row in cursor.fetchall()]
            active_note, note_history, patient_history, amendments = None, [], [], []
            if selected:
                patient_history = history_rows(cursor, "patient", selected["id"])
                note_id = (request.view_args or {}).get("note_id") or request.args.get("note_id")
                if note_id:
                    active_note = load_row(cursor, "note", positive_number(note_id, "note"))
                    if active_note["patient_id"] != selected["id"]:
                        raise ChartError("That note does not belong to this patient chart.", 404)
                    active_note = display_record(active_note)
                    note_history = history_rows(cursor, "note", active_note["id"])
                    cursor.execute(f"SELECT id, status, note_type, author, created_at FROM notes WHERE amends_note_id = {marker} ORDER BY id", (active_note["id"],))
                    amendments = [display_record(row) for row in cursor.fetchall()]
        return dict(patients=patients, selected_patient=selected, patient_id=selected["id"] if selected else None,
                    legacy=legacy, unassigned_count=unassigned_count, notes=notes, total_count=total_count,
                    filtered_count=filtered_count, q=q, page=page, has_next=page * PAGE_SIZE < filtered_count,
                    active_note=active_note, note_history=note_history, patient_history=patient_history, amendments=amendments)

    def render_workspace(error="", note_value="", author_value="Dr. Morgan Chen", note_type_value=NOTE_TYPES[0],
                         status=200, form_kind="create", form_values=None):
        try:
            context = read_chart()
        except Exception as problem:
            app.logger.warning("Chart unavailable (%s)", type(problem).__name__)
            context = dict(patients=[], selected_patient=None, patient_id=None, legacy=False, unassigned_count=0,
                           notes=[], total_count=0, filtered_count=0, q="", page=1, has_next=False,
                           active_note=None, note_history=[], patient_history=[], amendments=[])
            error = error or (str(problem) if isinstance(problem, ChartError) else "Charts are temporarily unavailable. Please try again shortly.")
            if status == 200:
                status = problem.status if isinstance(problem, ChartError) else 503
        messages = {"draft": "Draft saved.", "edited": "Draft changes saved.", "signed": "Note signed with a simulated attestation.",
                    "amended": "Amendment draft created. Review and sign it separately.", "patient": "Patient information updated."}
        return render_template("index.html", **context, error=error, note_value=note_value,
                               author_value=author_value, note_type_value=note_type_value,
                               saved=request.args.get("saved") == "1" and not error, csrf_token=g.csrf_token,
                               success_message=messages.get(request.args.get("result"), "") if not error else "",
                               form_kind=form_kind, form_values=form_values or {}, today=datetime.now(timezone.utc).date().isoformat()), status

    def submitted_values():
        values = request.get_json(silent=True) if request.is_json else request.form
        if not hasattr(values, "get"):
            raise ChartError("Submit the fields in the form.")
        return values

    def failed_submission(problem, kind, values):
        is_known = isinstance(problem, ChartError)
        if not is_known:
            app.logger.warning("Chart change failed (%s)", type(problem).__name__)
        safe_values = {k: str(v) for k, v in values.items() if isinstance(v, (str, int)) and k != "csrf_token"}
        return render_workspace(str(problem) if is_known else "We couldn’t save these changes. Keep your draft and try again.",
                                safe_values.get("note", ""), safe_values.get("author", "Dr. Morgan Chen"),
                                safe_values.get("note_type", NOTE_TYPES[0]), status=problem.status if is_known else 503,
                                form_kind=kind, form_values=safe_values)

    def redirect_chart(patient_id, result, note_id=None):
        return redirect(url_for("home", patient_id=patient_id, result=result, **({"note_id": note_id} if note_id else {})) +
                        ("#note-editor" if note_id else "#patient-editor" if result == "patient" else "#my-notes"), code=303)

    def note_values(values):
        author = text_field(values, "author", "Clinician name", 80)
        note_type = values.get("note_type", "")
        if note_type not in NOTE_TYPES:
            raise ChartError("Choose a supported note type.")
        return author, note_type, text_field(values, "note", "Clinical note", MAX_NOTE_LENGTH, multiline=True)

    def verify_revision(row, values, draft=False):
        if positive_number(values.get("version"), "version") != row["version"]:
            raise ChartError("This record changed in another session. Copy your draft, reload the latest version, and review before trying again.", 409)
        if draft and row["status"] != "draft":
            raise ChartError("Signed notes are locked. Add an amendment to record a correction.", 409)

    def note_for_write(cursor, note_id, values, draft=False):
        row = load_row(cursor, "note", note_id, lock=True)
        if row["patient_id"] != positive_number(values.get("patient_id"), "patient"):
            raise ChartError("That note does not belong to this patient chart.", 404)
        verify_revision(row, values, draft)
        return row

    @app.before_request
    def prepare_csrf():
        token = request.cookies.get("health_chart_csrf", "")
        g.csrf_token = token if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) else secrets.token_urlsafe(32)
        if request.method == "POST":
            payload = request.get_json(silent=True) if request.is_json else request.form
            supplied = payload.get("csrf_token", "") if hasattr(payload, "get") else ""
            if (not isinstance(supplied, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", supplied) or
                    token != g.csrf_token or not token or not hmac.compare_digest(token, supplied) or
                    request.headers.get("Sec-Fetch-Site") == "cross-site"):
                kind = {"add_note": "create", "edit_note": "edit", "sign_note": "sign",
                        "amend_note": "amend", "edit_patient": "patient"}.get(request.endpoint, "create")
                return failed_submission(ChartError("This form has expired or cannot be verified. Copy your changes, reload the page, and try again.", 403),
                                         kind, payload if hasattr(payload, "items") else {})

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
        except ChartError as problem:
            return jsonify(error=str(problem)), problem.status
        except Exception as problem:
            app.logger.warning("Chart unavailable (%s)", type(problem).__name__)
            return jsonify(error="Charts temporarily unavailable. Please try again."), 503

    @app.post("/add")
    def add_note():
        values = {}
        try:
            values = submitted_values()
            author, note_type, note = note_values(values)
            patient_id = positive_number(values.get("patient_id"), "patient")
            with transaction() as cursor:
                try:
                    load_row(cursor, "patient", patient_id, lock=True)
                except ChartError:
                    raise ChartError("Choose a patient from the chart list.")
                cursor.execute(f"INSERT INTO notes (patient_id, author, note_type, note, created_at) VALUES ({', '.join([marker] * 5)})",
                               (patient_id, author, note_type, note, utc_now()))
                new_note = load_row(cursor, "note", cursor.lastrowid)
                add_history(cursor, "note", new_note, "created", author)
        except Exception as problem:
            return failed_submission(problem, "create", values)
        return redirect_chart(patient_id, "draft", new_note["id"])

    @app.post("/notes/<int:note_id>/edit")
    def edit_note(note_id):
        values = {}
        try:
            values = submitted_values()
            author, note_type, note = note_values(values)
            actor = text_field(values, "changed_by", "Edited by", 80)
            with transaction() as cursor:
                original = note_for_write(cursor, note_id, values, draft=True)
                reason = text_field(values, "amendment_reason", "Amendment reason", 500, multiline=True) if original["amends_note_id"] else None
                ensure_baseline(cursor, "note", original)
                cursor.execute(f"UPDATE notes SET author = {marker}, note_type = {marker}, note = {marker}, amendment_reason = {marker}, updated_at = {marker}, version = version + 1 WHERE id = {marker} AND version = {marker} AND status = 'draft'",
                               (author, note_type, note, reason, utc_now(), note_id, original["version"]))
                if cursor.rowcount != 1:
                    raise ChartError("The draft changed. Reload before editing.", 409)
                add_history(cursor, "note", load_row(cursor, "note", note_id), "edited", actor)
        except Exception as problem:
            return failed_submission(problem, "edit", values)
        return redirect_chart(original["patient_id"], "edited", note_id)

    @app.post("/notes/<int:note_id>/sign")
    def sign_note(note_id):
        values = {}
        try:
            values = submitted_values()
            signer = text_field(values, "signer_name", "Signer name", 80)
            if values.get("attest") != "yes":
                raise ChartError("Confirm the simulated attestation before signing.")
            with transaction() as cursor:
                original = note_for_write(cursor, note_id, values, draft=True)
                note_values(original)
                patient = load_row(cursor, "patient", original["patient_id"], lock=True)
                if positive_number(values.get("patient_version"), "patient version") != patient["version"]:
                    raise ChartError("The patient information changed. Reload and review it before signing.", 409)
                patient_snapshot = {key: patient[key] for key in ("id", "name", "mrn", "date_of_birth", "version")}
                ensure_baseline(cursor, "note", original)
                timestamp = utc_now()
                cursor.execute(f"UPDATE notes SET status = 'signed', signed_by = {marker}, signed_at = {marker}, signed_patient = {marker}, updated_at = {marker}, version = version + 1 WHERE id = {marker} AND version = {marker} AND status = 'draft'",
                               (signer, timestamp, json.dumps(patient_snapshot, ensure_ascii=False, sort_keys=True), timestamp, note_id, original["version"]))
                if cursor.rowcount != 1:
                    raise ChartError("The draft changed. Reload before signing.", 409)
                add_history(cursor, "note", load_row(cursor, "note", note_id), "signed", signer)
        except Exception as problem:
            return failed_submission(problem, "sign", values)
        return redirect_chart(original["patient_id"], "signed", note_id)

    @app.post("/notes/<int:note_id>/amend")
    def amend_note(note_id):
        values = {}
        try:
            values = submitted_values()
            author, note_type, note = note_values(values)
            reason = text_field(values, "amendment_reason", "Amendment reason", 500, multiline=True)
            with transaction() as cursor:
                original = note_for_write(cursor, note_id, values)
                if original["status"] != "signed":
                    raise ChartError("Only a signed note can receive an amendment. Edit the draft instead.", 409)
                cursor.execute(f"INSERT INTO notes (patient_id, author, note_type, note, created_at, amends_note_id, amendment_reason) VALUES ({', '.join([marker] * 7)})",
                               (original["patient_id"], author, note_type, note, utc_now(), note_id, reason))
                amendment = load_row(cursor, "note", cursor.lastrowid)
                add_history(cursor, "note", amendment, "amendment_created", author, reason)
        except Exception as problem:
            return failed_submission(problem, "amend", values)
        return redirect_chart(original["patient_id"], "amended", amendment["id"])

    @app.post("/patients/<int:patient_id>/edit")
    def edit_patient(patient_id):
        values = {}
        try:
            values = submitted_values()
            if patient_id != positive_number(values.get("patient_id"), "patient"):
                raise ChartError("Choose the correct patient chart.", 404)
            name = text_field(values, "name", "Patient name", 120)
            mrn = text_field(values, "mrn", "MRN", 40).upper()
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,39}", mrn):
                raise ChartError("Use letters, numbers, dots, underscores, or hyphens in the MRN.")
            try:
                birthdate_text = text_field(values, "date_of_birth", "Date of birth", 10)
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", birthdate_text):
                    raise ValueError("Invalid date format")
                birthdate = date.fromisoformat(birthdate_text)
            except ValueError:
                raise ChartError("Enter a valid date of birth.")
            if not date(1900, 1, 1) <= birthdate <= datetime.now(timezone.utc).date():
                raise ChartError("Date of birth must be between 1900-01-01 and today.")
            actor = text_field(values, "changed_by", "Changed by", 80)
            reason = text_field(values, "change_reason", "Reason for change", 500)
            with transaction() as cursor:
                original = load_row(cursor, "patient", patient_id, lock=True)
                verify_revision(original, values)
                cursor.execute(f"SELECT id FROM patients WHERE UPPER(mrn) = {marker} AND id <> {marker}", (mrn, patient_id))
                if cursor.fetchone():
                    raise ChartError("That MRN already belongs to another patient.")
                ensure_baseline(cursor, "patient", original)
                try:
                    cursor.execute(f"UPDATE patients SET name = {marker}, mrn = {marker}, date_of_birth = {marker}, updated_at = {marker}, version = version + 1 WHERE id = {marker} AND version = {marker}",
                                   (name, mrn, birthdate.isoformat(), utc_now(), patient_id, original["version"]))
                except Exception as problem:
                    if isinstance(problem, sqlite3.IntegrityError) or (getattr(problem, "args", ()) and problem.args[0] == 1062):
                        raise ChartError("That MRN already belongs to another patient.")
                    raise
                if cursor.rowcount != 1:
                    raise ChartError("The patient information changed. Reload before editing.", 409)
                add_history(cursor, "patient", load_row(cursor, "patient", patient_id), "edited", actor, reason)
        except Exception as problem:
            return failed_submission(problem, "patient", values)
        return redirect_chart(patient_id, "patient")

    def entity_history(entity, identity):
        try:
            with closing(connect()) as connection, closing(connection.cursor()) as cursor:
                load_row(cursor, entity, identity)
                return jsonify(history=history_rows(cursor, entity, identity))
        except ChartError as problem:
            return jsonify(error=str(problem)), problem.status
        except Exception as problem:
            app.logger.warning("Chart history unavailable (%s)", type(problem).__name__)
            return jsonify(error="Chart history is temporarily unavailable."), 503

    @app.get("/notes/<int:note_id>/history")
    def note_history(note_id):
        return entity_history("note", note_id)

    @app.get("/patients/<int:patient_id>/history")
    def patient_history(patient_id):
        return entity_history("patient", patient_id)

    @app.errorhandler(413)
    def body_too_large(_error):
        return render_workspace("This request is too large. Keep the note to 4,000 characters or fewer.", status=413)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-db", action="store_true", help="Migrate the compatible chart schema and exit")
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
