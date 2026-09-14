# Health Chart

A clinician workspace for writing and finding notes in synthetic patient charts. Choose a patient, review that chart, and add an authored progress note, consultation, or follow-up. This shared lab has no authentication: the entered clinician name is unverified attribution, not an authenticated identity. Use made-up patient information only.

## Run locally

From the lab directory:

```bash
python3 -m venv /tmp/health-chart-venv
/tmp/health-chart-venv/bin/pip install -r app/requirements.txt
HEALTH_CHART_DB=/tmp/health-chart-demo.sqlite3 /tmp/health-chart-venv/bin/python app/app.py --seed-demo --port 8765
```

Open `http://127.0.0.1:8765`. `HEALTH_CHART_DB` selects standard-library SQLite, without AWS credentials or calls. `--seed-demo` idempotently creates three fictional patients and never creates clinical notes. Omit it for an empty patient table. Use a fresh local database for this version; an intermediate notebook prototype used a different local length constraint.

```bash
/tmp/health-chart-venv/bin/python -m unittest discover -s tests -p 'test_app.py' -v
```

## Use patient charts

1. Choose a synthetic patient from the sidebar. Confirm the name, demo MRN, and date of birth before entering a note.
2. Enter the clinician's name, choose a supported note type, and write up to 4,000 characters. Saving records the patient association and UTC timestamp.
3. Search within the selected chart or browse six notes per page, newest ID first. Search treats percent and underscore characters literally.
4. Use **Unassigned legacy notes** to inspect records that predate patient associations. This view is read-only; old notes are never assigned to a patient automatically.

Validation and storage errors preserve the submitted author, note type and draft text. When the chart remains available, the selected patient also stays selected; a database outage exposes a read-only draft for copying until the chart can be reloaded. Storage errors display a generic message rather than connection details. The app has no patient-registration, record-deletion, medical-decision or identity-verification features.

| Route | Contract |
| --- | --- |
| `GET /` | Clinician UI; optional `patient_id`, `q`, and `page` query parameters |
| `GET /?legacy=1` | Read-only unassigned records, with optional search/pagination |
| `POST /add` | Form or JSON body: `patient_id`, `author`, `note_type`, `note`, `csrf_token`; success redirects with HTTP 303 |
| `GET /list` | JSON chart context, notes, counts, pagination and CSRF token; accepts the same selectors |
| `GET /health` | Process liveness, independent of database readiness |

Allowed note types are `Progress note`, `Consultation`, and `Follow-up`. Clinician names must contain 1–80 characters, and notes 1–4,000 characters after trimming. Unknown patients and unsupported types are rejected. Retain the CSRF cookie from a GET and submit its matching token when writing; the browser form does this automatically. CSRF protection does not authenticate a user. `GET /add` cannot write, no public `/init` exists, and query parameters are never used to create clinical notes. Jinja escapes stored text, SQL uses parameters, and responses disable caching.

## Existing data and initialization

The original MySQL `notes(id, note VARCHAR(255))` table is preserved. Startup widens `note` to `TEXT` and adds nullable `patient_id`, `author`, `note_type`, and `created_at` columns plus a patient index. Existing IDs/text remain unchanged, and existing rows retain NULL metadata. A separate `patients` table stores synthetic demographics. A database-level named lock serializes MySQL DDL when several instances start together; retries do not drop or truncate data. SQLite performs its compatible column additions within a write transaction.

The schema upgrade is idempotent, but MySQL DDL still changes a shared database when the new service starts. Back up the database before deployment and inspect schema permissions. Source-file updates alone do not migrate a live database. The `--init-db --seed-demo` command performs schema setup and explicit lab-patient seeding, then exits. Repeated patient seeding inserts missing demo MRNs without replacing existing patients or notes.

## AWS runtime

Without `HEALTH_CHART_DB`, the app obtains JSON credentials from `SECRET_ID` using Secrets Manager in `AWS_REGION`. Required fields are `host`, `username`, and `password`; `port` defaults to 3306 and `dbname` to `labdb`. Secret-region and cross-region networking behavior remain separate infrastructure decisions. Verified database TLS and a dedicated least-privilege application database user remain pending that review.

The Golden AMI bootstrap installs Flask, PyMySQL, boto3 and Gunicorn in `/opt/health-chart/venv`. Rebuild the AMI before deployment; the old AMI lacks this environment. `health-chart.service` runs Gunicorn as the `health-chart` system user on port 80, with the bind-port capability. Its startup command migrates the schema and explicitly seeds the three synthetic patients. It never seeds clinical notes. Logs go to journald:

```bash
sudo systemctl status health-chart
sudo journalctl -u health-chart -n 100 --no-pager
```

Terraform embeds application source, templates and static assets as compressed user-data content. The complete script is also gzip-compressed before base64 encoding for the launch template. This keeps the decoded EC2 payload below 16 KiB while generated `.sh` copies stay readable. The target-group check uses `/health`, preventing a database interruption from causing an instance replacement loop. Passing this liveness check does not establish database readiness.
