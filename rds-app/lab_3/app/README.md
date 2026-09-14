# Health Chart

A clinician workspace for synthetic patient charts. Users can edit patient demographics, write and revise drafts, apply a simulated attestation, and add amendments to signed notes. This lab has no authentication: clinician and signer names are entered manually. Signing models a chart workflow; it does not establish an authenticated identity, cryptographic signature, or compliance certification.

## Run locally

From the lab directory:

```bash
python3 -m venv /tmp/health-chart-venv
/tmp/health-chart-venv/bin/pip install -r app/requirements.txt
HEALTH_CHART_DB=/tmp/health-chart-demo.sqlite3 /tmp/health-chart-venv/bin/python app/app.py --seed-demo --port 8765
```

Open `http://127.0.0.1:8765`. Setting `HEALTH_CHART_DB` selects SQLite without AWS calls. Startup upgrades the compatible local chart schema. `--seed-demo` adds three fictional patients and never generates clinical notes. A stable internal seed key prevents changes to a demo patient's MRN or name from creating another copy on restart. Use a fresh database if coming from the intermediate notebook prototype with a different local note-length constraint.

## Chart workflow

1. **Select a patient.** Confirm the name, MRN, and date of birth.
2. **Save a draft.** Enter clinician author, note type, and text. New notes start at draft version 1.
3. **Review or edit the draft.** Open **Review draft**, change the author, note type, or text, and enter the person making the change. Saving increments the version and preserves the previous content in history.
4. **Sign the saved draft.** Save edits first, review the displayed saved text and patient details, enter the signing clinician name, and check the explicit demo-attestation checkbox. **Sign and lock saved draft** records the signer, UTC time, and a snapshot of the patient's demographics. It freezes that saved note.
5. **Amend a signed note.** Open the signed note and choose **Create an amendment**. Enter a reason and the additional/corrected text. This creates a separate linked draft; the original note remains unchanged. Review and sign the amendment separately.
6. **Inspect history.** Expand **Note version history** or **Demographic history** to see recorded versions, attribution, and timestamps. Existing records receive a baseline snapshot before their first tracked change; that baseline does not invent historical authorship.

Signing uses the saved note version and the patient version displayed when the form was loaded. If either changes before submission, the server rejects the signature until the current record is reviewed. Editing a signed note is rejected by the server, including direct HTTP requests. Notes cannot be moved to another patient through an edit.

| State | Allowed operations |
| --- | --- |
| Draft | Read, edit author/type/text, sign |
| Signed | Read, inspect history, create a linked amendment |
| Amendment draft | Read, edit text/author/type/reason, sign |
| Signed amendment | Read, inspect history, create a further linked amendment |
| Unassigned legacy note | Read/search only; no editing, signing, or reassignment |

There are no deletion, patient-registration, or medical-decision features in this iteration.

## Edit patient demographics

Expand **Patient demographics** to change the name, MRN, or birthdate. Enter **Changed by** and a reason. The update retains the internal patient ID, so existing chart associations remain intact. MRNs are normalized to uppercase and must be unique. Previously signed notes continue to show the demographics captured at signing, even if current chart details change.

Limits: patient name 1–120 characters; MRN 1–40 letters/numbers/dots/underscores/hyphens, starting with a letter or number; birthdate in `YYYY-MM-DD` format between January 1, 1900 and today; clinician names 1–80 characters; change/amendment reasons 1–500 characters; note text 1–4,000 characters. Note types are `Progress note`, `Consultation`, and `Follow-up`.

## Conflicts, failures, and history

Every edit, signature, and patient change checks the submitted version. A stale form returns HTTP 409 and leaves the newer record untouched. Copy the submitted draft, open the latest saved version, compare changes, and resubmit deliberately. Failed forms retain their submitted version rather than silently adopting the newer version.

Database changes and their history entries use one transaction. If history recording fails, the record mutation rolls back too. SQLite serializes writers; MySQL locks the relevant rows and uses conditional version updates. The MySQL deployment must use transactional tables. Validation/storage failures preserve submitted fields; when a record is unavailable or becomes locked, the page provides a read-only copy of the submission.

`chart_history` stores full version snapshots for patient and note changes. Application endpoints do not edit or delete previous history entries. This is application-level history, not tamper-proof storage: privileged database access can still change records. There is no automatic deletion or retention policy for chart history in this app.

Search and pagination remain patient-scoped, with six notes per page, newest first. Search treats percent and underscore characters literally. Drafts, signed notes, and amendments are shown together with their status. Unassigned legacy notes remain in their separate read-only view.

## HTTP contracts

All writes use POST with the CSRF cookie and its matching `csrf_token` field. Forms include those automatically. JSON clients obtain the token and cookie from a GET, then submit the same fields as the browser form. CSRF protection is not user authentication.

| Route | Fields or behavior |
| --- | --- |
| `GET /` | UI; selectors `patient_id`, `note_id`, `q`, `page`; `legacy=1` selects legacy records |
| `GET /list` | JSON chart context, record versions, status, signing metadata, counts, and CSRF token |
| `POST /add` | `patient_id`, `author`, `note_type`, `note`; creates a draft |
| `POST /notes/<id>/edit` | `patient_id`, `version`, `author`, `note_type`, `note`, `changed_by`; amendments also require `amendment_reason` |
| `POST /notes/<id>/sign` | `patient_id`, `version`, `patient_version`, `signer_name`, `attest=yes` |
| `POST /notes/<id>/amend` | `patient_id`, signed-note `version`, `author`, `note_type`, `note`, `amendment_reason` |
| `POST /patients/<id>/edit` | `patient_id`, `version`, `name`, `mrn`, `date_of_birth`, `changed_by`, `change_reason` |
| `GET /notes/<id>/history` | JSON `history` array, ordered by version |
| `GET /patients/<id>/history` | JSON `history` array, ordered by version |
| `GET /health` | Process liveness; no database access |

Successful writes return HTTP 303 to the chart. Validation errors return 400, failed CSRF checks 403, missing/wrong-chart or unassigned note targets 404, stale/locked state conflicts 409, and storage failures 503. Unknown patients on new-note submission return 400. History endpoints have the same unauthenticated demo access as the rest of the application.

## Existing data and initialization

Startup preserves the original `notes(id, note)` records. MySQL widens an existing `VARCHAR` note column to `TEXT`; missing patient association and metadata columns are added. Signing adds status/version, signer/time, signed-patient snapshot, amendment linkage/reason, and update time. Existing patient-linked notes become unsigned drafts; no historical signatures are fabricated. Legacy rows retain a NULL patient association and remain read-only.

The `patients` table gains a version, update time, and internal seed key. `chart_history` is created for revision snapshots. Schema initialization is idempotent: MySQL DDL uses a database-level named lock, while SQLite upgrades run within a write transaction. MySQL DDL still changes a shared database and is not made rollback-safe by that lock. Back up the database and review migration permissions before deployment.

`--init-db --seed-demo` performs schema setup and patient seeding, then exits. The AWS service runs this command before Gunicorn starts. Source changes alone do not migrate a deployed database.

## AWS runtime and release packaging

Without `HEALTH_CHART_DB`, credentials come from `SECRET_ID` through Secrets Manager in `AWS_REGION`. Required JSON fields are `host`, `username`, and `password`; `port` defaults to 3306 and `dbname` to `labdb`. Both regional application configurations target the Tokyo database. Secret access, cross-region networking, verified database TLS, and a dedicated application database user remain separate deployment corrections.

The app, templates, static assets, and dependencies are baked into the Golden AMI. Small user data verifies the AMI's source digest against the Terraform checkout before configuring or starting `health-chart.service`. **Rebuild the regional AMIs for this release and for future runtime-source changes.** See [application packaging and rollout](../docs/application-packaging.md) for builder commands, release matching, AMI selection, and instance refresh.

Gunicorn runs as the `health-chart` system user from `/opt/health-chart` on port 80. Its bind-port capability avoids running the application as root. Logs go to journald:

```bash
sudo systemctl status health-chart
sudo journalctl -u health-chart -n 100 --no-pager
```

The load-balancer check uses `/health`; passing liveness does not prove database readiness. Patient content is not deliberately included in application error messages. Database/infrastructure logging policies still require their separate review.

## Verification

```bash
/tmp/health-chart-venv/bin/python -m unittest discover -s tests -p 'test_app.py' -v
python3 -m unittest discover -s terraform/modules/compute/tests -p 'test_application_packaging.py' -v
```

The tests exercise real temporary SQLite writes, version conflicts, signing/amendments, signed demographic snapshots, stable seeding, invalid inputs, and rollback when history writes fail. MySQL schema calls use mocks; this is not evidence of a live RDS migration. Packaging checks run offline with Terraform on PATH.

For a browser check, save and edit a synthetic draft, sign it, verify editing is unavailable, create an amendment, then update the patient's demographics and verify the original signed snapshot remains unchanged. In two browser tabs, submit a change from one and verify the older form in the other is rejected. Repeat against the deployed Tokyo and São Paulo paths only after the open infrastructure corrections and deployment are complete.
