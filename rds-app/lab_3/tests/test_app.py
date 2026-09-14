from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch

SPEC = importlib.util.spec_from_file_location("health_chart", Path(__file__).resolve().parents[1] / "app/app.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class HealthChartTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = str(Path(self.directory.name) / "charts.sqlite3")
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT NOT NULL)")
            connection.execute("INSERT INTO notes (id, note) VALUES (42, 'Unassigned original note')")
            connection.commit()
        self.app = module.create_app({"TESTING": True, "HEALTH_CHART_DB": self.database})
        self.app.seed_demo()
        self.client = self.app.test_client()
        data = self.client.get("/list").json
        self.token = data["csrf_token"]
        self.patient_a, self.patient_b = [patient["id"] for patient in data["patients"][:2]]

    def save(self, note, patient=None, **kwargs):
        data = {"note": note, "csrf_token": self.token, "patient_id": patient or self.patient_a,
                "author": "Dr. Morgan Chen", "note_type": "Progress note"}
        data.update(kwargs.pop("fields", {}))
        return self.client.post("/add", data=data, **kwargs)

    def chart(self, patient=None):
        return self.client.get(f"/list?patient_id={patient or self.patient_a}").json

    def submit(self, path, **fields):
        if path.endswith("/sign"):
            fields.setdefault("patient_version", self.chart()["selected_patient"]["version"])
        return self.client.post(path, data={"csrf_token": self.token, "patient_id": self.patient_a, **fields})

    def edit_note(self, record, **fields):
        return self.submit(f"/notes/{record['id']}/edit", version=record["version"],
                           author=fields.pop("author", record["author"]),
                           note_type=fields.pop("note_type", record["note_type"]),
                           note=fields.pop("note", record["note"]), changed_by="Dr. Morgan Chen", **fields)

    def edit_patient(self, patient, **fields):
        return self.submit(f"/patients/{patient['id']}/edit", version=fields.pop("version", patient["version"]),
                           name=fields.pop("name", patient["name"]), mrn=fields.pop("mrn", patient["mrn"]),
                           date_of_birth=fields.pop("date_of_birth", patient["date_of_birth"]),
                           changed_by="Demo registrar", change_reason="Correct synthetic demographics", **fields)

    def history(self, entity, record_id):
        response = self.client.get(f"/{entity}/{record_id}/history?patient_id={self.patient_a}")
        self.assertEqual(response.status_code, 200)
        return response.json["history"]

    def test_draft_edit_sign_and_amend_preserve_the_signed_record(self):
        self.assertEqual(self.save("Original synthetic draft").status_code, 303)
        draft = self.chart()["notes"][0]
        self.assertEqual((draft["status"], draft["version"]), ("draft", 1))
        self.assertFalse(draft["signed_at"])
        self.assertEqual(self.edit_note(draft, note="Reviewed synthetic finding", author="Dr. Avery Demo",
                                        note_type="Consultation").status_code, 303)
        edited = self.chart()["notes"][0]
        self.assertEqual((edited["version"], edited["author"], edited["note_type"]), (2, "Dr. Avery Demo", "Consultation"))
        sign_url = f"/notes/{draft['id']}/sign"
        self.assertEqual(self.submit(sign_url, version=2, signer_name="Dr. Avery Demo").status_code, 400)
        self.assertEqual(self.submit(sign_url, version=2, signer_name="Dr. Avery Demo", attest="yes").status_code, 303)
        signed = self.chart()["notes"][0]
        self.assertEqual((signed["status"], signed["version"], signed["signed_by"]), ("signed", 3, "Dr. Avery Demo"))
        self.assertTrue(signed["signed_at"])
        self.assertEqual(signed["signed_patient"]["id"], self.patient_a)
        self.assertEqual(self.edit_note(signed, note="Forbidden silent overwrite").status_code, 409)
        self.assertEqual(self.submit(sign_url, version=3, signer_name="Another person", attest="yes").status_code, 409)
        history = self.history("notes", draft["id"])
        self.assertEqual([row["version"] for row in history], [1, 2, 3])
        self.assertEqual([row["snapshot"]["note"] for row in history],
                         ["Original synthetic draft", "Reviewed synthetic finding", "Reviewed synthetic finding"])
        self.assertTrue(all(row["action"] and row["changed_by"] and row["changed_at"] for row in history))
        amendment_fields = dict(version=3, author="Dr. Avery Demo", note_type="Follow-up",
                                note="Synthetic correction", amendment_reason="Correct the recorded synthetic finding.\nClarify the encounter description.")
        self.assertEqual(self.submit(f"/notes/{draft['id']}/amend", **amendment_fields).status_code, 303)
        amendment, original = self.chart()["notes"]
        self.assertEqual((amendment["status"], amendment["version"], amendment["amends_note_id"]), ("draft", 1, draft["id"]))
        self.assertEqual(amendment["amendment_reason"], amendment_fields["amendment_reason"])
        self.assertEqual(original, signed)
        self.assertEqual(self.edit_note(amendment, amendment_reason="").status_code, 400)
        self.assertEqual(self.edit_note(amendment, note="Clarified synthetic correction",
                                        amendment_reason="Clarify the original correction").status_code, 303)
        self.assertEqual(len(self.history("notes", draft["id"])), 3)
        self.assertEqual(self.history("notes", amendment["id"])[-1]["snapshot"]["amends_note_id"], draft["id"])

    def test_patient_edits_keep_history_signed_demographics_and_stable_demo_identity(self):
        self.save("Synthetic note before demographics correction")
        before = self.chart()
        patient, note = before["selected_patient"], before["notes"][0]
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=1,
                                    signer_name="Dr. Morgan Chen", attest="yes").status_code, 303)
        signed = self.chart()["notes"][0]
        self.assertEqual(self.edit_patient(patient, name="Avery Demo Updated", mrn="demo-updated-1",
                                          date_of_birth="1990-05-20").status_code, 303)
        updated = self.chart()["selected_patient"]
        self.assertEqual((updated["name"], updated["mrn"], updated["date_of_birth"], updated["version"]),
                         ("Avery Demo Updated", "DEMO-UPDATED-1", "1990-05-20", 2))
        history = self.history("patients", self.patient_a)
        self.assertEqual([row["version"] for row in history], [1, 2])
        self.assertEqual(history[0]["snapshot"]["mrn"], patient["mrn"])
        self.assertEqual(history[1]["snapshot"]["mrn"], "DEMO-UPDATED-1")
        self.assertEqual(history[1]["changed_by"], "Demo registrar")
        self.assertEqual(self.chart()["notes"][0], signed)
        self.assertEqual(signed["signed_patient"]["name"], patient["name"])
        self.assertEqual(signed["signed_patient"]["mrn"], patient["mrn"])
        self.app.init_db()
        self.app.seed_demo()
        self.app.seed_demo()
        reseeded = self.chart()
        self.assertEqual(len(reseeded["patients"]), 3)
        self.assertEqual(reseeded["selected_patient"], updated)

    def test_stale_edits_and_cross_patient_mutations_cannot_overwrite_records(self):
        self.save("First draft")
        note = self.chart()["notes"][0]
        self.assertEqual(self.edit_note(note, note="Saved from the first browser tab").status_code, 303)
        self.assertEqual(self.edit_note(note, note="Stale second tab overwrite").status_code, 409)
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=1,
                                    signer_name="Dr. Demo", attest="yes").status_code, 409)
        current = self.chart()["notes"][0]
        for action in ("edit", "sign", "amend"):
            response = self.submit(f"/notes/{note['id']}/{action}", patient_id=self.patient_b,
                                   version=2, author="Dr. Demo", note_type="Progress note", note="Wrong chart",
                                   changed_by="Dr. Demo", signer_name="Dr. Demo", attest="yes",
                                   amendment_reason="Synthetic correction")
            self.assertEqual(response.status_code, 404, action)
        self.assertEqual(self.chart()["notes"][0], current)
        patient = self.chart()["selected_patient"]
        self.assertEqual(self.edit_patient(patient, name="First saved demographics").status_code, 303)
        self.assertEqual(self.edit_patient(patient, name="Stale demographics").status_code, 409)
        self.assertEqual(self.chart()["selected_patient"]["name"], "First saved demographics")
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=2, patient_version=patient["version"],
                                    signer_name="Dr. Demo", attest="yes").status_code, 409)
        self.assertEqual(self.chart()["notes"][0], current)
        self.assertEqual(self.edit_patient(self.chart(self.patient_b)["selected_patient"],
                                          name="Wrong chart demographics").status_code, 404)
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=2,
                                    signer_name="Dr. Demo", attest="yes").status_code, 303)
        self.assertEqual(self.chart()["notes"][0]["signed_patient"]["name"], "First saved demographics")

    def test_new_mutations_validate_input_and_require_csrf(self):
        self.save("Synthetic draft")
        note, patient = self.chart()["notes"][0], self.chart()["selected_patient"]
        urls = [f"/notes/{note['id']}/{action}" for action in ("edit", "sign", "amend")]
        urls.append(f"/patients/{patient['id']}/edit")
        for path in urls:
            self.assertEqual(self.client.get(path).status_code, 405)
            self.assertEqual(self.client.post(path, data={"patient_id": self.patient_a}).status_code, 403)
            self.assertEqual(self.client.post(path, data={"patient_id": self.patient_a, "csrf_token": self.token},
                                              headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        for fields in ({"note": ""}, {"note": "x" * 4001}, {"author": ""}, {"author": "x" * 81}, {"note_type": "Unknown"}):
            self.assertEqual(self.edit_note(note, **fields).status_code, 400)
        for fields in ({"name": ""}, {"name": "x" * 121}, {"mrn": ""}, {"mrn": "x" * 41},
                       {"date_of_birth": "1899-12-31"}, {"date_of_birth": "2999-01-01"},
                       {"date_of_birth": "2001-02-29"}, {"date_of_birth": "not-a-date"},
                       {"date_of_birth": "20010520"}, {"date_of_birth": "2001-W20-7"},
                       {"date_of_birth": "2001-5-20"}):
            self.assertEqual(self.edit_patient(patient, **fields).status_code, 400, fields)
        malformed_note = self.client.post(f"/notes/{note['id']}/edit", json={
            "csrf_token": self.token, "patient_id": self.patient_a, "version": 1,
            "author": "Dr. Demo", "note_type": "Progress note", "note": 123, "changed_by": "Dr. Demo"})
        self.assertEqual(malformed_note.status_code, 400)
        duplicate_mrn = self.chart(self.patient_b)["selected_patient"]["mrn"].lower()
        self.assertEqual(self.edit_patient(patient, mrn=duplicate_mrn).status_code, 400)
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=1, signer_name="", attest="yes").status_code, 400)
        self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=1, signer_name="Dr. Demo", attest="no").status_code, 400)
        for version in ("invalid", "0", "-1"):
            self.assertEqual(self.submit(f"/notes/{note['id']}/sign", version=version,
                                        signer_name="Dr. Demo", attest="yes").status_code, 400)
        for values in ({"version": True}, {"version": []}, {"patient_id": {}}, {"signer_name": []}, {"patient_version": True}):
            response = self.client.post(f"/notes/{note['id']}/sign", json={
                "csrf_token": self.token, "patient_id": self.patient_a, "version": 1, "patient_version": 1,
                "signer_name": "Dr. Demo", "attest": "yes", **values})
            self.assertEqual(response.status_code, 400, values)
        self.assertEqual(self.submit("/notes/999999/sign", version=1, signer_name="Dr. Demo", attest="yes").status_code, 404)
        self.assertEqual(self.chart()["notes"][0], note)
        self.assertEqual(self.chart()["selected_patient"], patient)

    def test_legacy_notes_are_read_only_and_existing_linked_drafts_get_baseline_history(self):
        legacy = self.client.get("/list?legacy=1").json["notes"][0]
        for action in ("edit", "sign", "amend"):
            response = self.submit(f"/notes/42/{action}", version=legacy["version"], author="Dr. Demo",
                                   note_type="Progress note", note="Do not assign legacy text", changed_by="Dr. Demo",
                                   signer_name="Dr. Demo", attest="yes", amendment_reason="Synthetic correction")
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get("/list?legacy=1").json["notes"][0], legacy)
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("INSERT INTO notes (patient_id, author, note_type, note, created_at) VALUES (?, ?, ?, ?, ?)",
                               (self.patient_a, "Dr. Earlier Demo", "Progress note", "Preserved pre-upgrade text", "2026-01-01 12:00:00"))
            connection.commit()
        existing = self.chart()["notes"][0]
        self.assertEqual(self.edit_note(existing, note="Edited after upgrade").status_code, 303)
        history = self.history("notes", existing["id"])
        self.assertEqual([row["version"] for row in history], [1, 2])
        self.assertEqual(history[0]["snapshot"]["note"], "Preserved pre-upgrade text")
        self.assertEqual(history[0]["snapshot"]["author"], "Dr. Earlier Demo")
        self.app.init_db()
        self.assertEqual(self.history("notes", existing["id"]), history)

    def test_audit_failure_rolls_back_every_mutation_without_leaking_database_details(self):
        self.save("Editable synthetic draft")
        draft = self.chart()["notes"][0]
        self.save("Synthetic signed original")
        original = self.chart()["notes"][0]
        self.assertEqual(self.submit(f"/notes/{original['id']}/sign", version=1,
                                    signer_name="Dr. Demo", attest="yes").status_code, 303)
        before = self.chart()
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("CREATE TRIGGER reject_test_history BEFORE INSERT ON chart_history BEGIN SELECT RAISE(ABORT, 'private-history-detail'); END")
            connection.commit()
        responses = [
            self.save("Must not partially insert"),
            self.edit_note(draft, note="Must not partially edit"),
            self.submit(f"/notes/{draft['id']}/sign", version=1, signer_name="Dr. Demo", attest="yes"),
            self.submit(f"/notes/{original['id']}/amend", version=2, author="Dr. Demo", note_type="Follow-up",
                        note="Must not partially amend", amendment_reason="Synthetic correction"),
            self.edit_patient(before["selected_patient"], name="Must not partially change"),
        ]
        for response in responses:
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b"private-history-detail", response.data)
        after = self.chart()
        self.assertEqual(after["notes"], before["notes"])
        self.assertEqual(after["patients"], before["patients"])
        self.assertEqual([row["version"] for row in self.history("notes", draft["id"])], [1])
        self.assertEqual([row["version"] for row in self.history("notes", original["id"])], [1, 2])

    def test_create_and_search_are_scoped_to_selected_patient(self):
        note = "<script>alert('demo')</script> 100%_literal"
        self.assertEqual(self.save(note).status_code, 303)
        self.assertEqual(self.save("Separate synthetic finding", self.patient_b).status_code, 303)
        first = self.client.get(f"/list?patient_id={self.patient_a}&q=100%25_literal").json
        second = self.client.get(f"/list?patient_id={self.patient_b}&q=100%25_literal").json
        self.assertEqual(first["notes"][0]["note"], note)
        self.assertEqual(second["notes"], [])
        self.assertEqual(first["notes"][0]["author"], "Dr. Morgan Chen")
        self.assertEqual(first["notes"][0]["note_type"], "Progress note")
        self.assertTrue(first["notes"][0]["created_at"])
        response = self.client.get(f"/?patient_id={self.patient_a}")
        self.assertIn(b"&lt;script&gt;", response.data)
        self.assertNotIn(b"<script>alert", response.data)

    def test_migration_preserves_legacy_notes_without_assigning_patients(self):
        self.app.init_db()
        self.app.seed_demo()
        legacy = self.client.get("/list?legacy=1").json
        self.assertEqual(legacy["notes"][0]["id"], 42)
        self.assertEqual(legacy["notes"][0]["note"], "Unassigned original note")
        self.assertFalse(legacy["notes"][0]["created_at"])
        self.assertEqual(len(legacy["patients"]), 3)
        self.assertEqual(self.client.get(f"/list?patient_id={self.patient_a}").json["notes"], [])
        self.assertNotIn(b'action="/add"', self.client.get("/?legacy=1").data)

    def test_validation_post_only_and_patient_integrity(self):
        self.assertEqual(self.save("x" * 4000).status_code, 303)
        self.assertEqual(self.save("診" * 4000).status_code, 303)
        for note in ["", "   ", "x" * 4001, "a\x00b"]:
            self.assertEqual(self.save(note).status_code, 400)
        for fields in [{"patient_id": "999999"}, {"patient_id": ""}, {"author": ""}, {"author": "x" * 81}, {"note_type": "Unknown"}]:
            self.assertEqual(self.save("Synthetic text", fields=fields).status_code, 400)
        self.assertEqual(self.client.get("/add?note=should-not-save").status_code, 405)
        self.assertEqual(self.client.get("/init").status_code, 404)
        self.assertEqual(self.client.get("/list?patient_id=999999").status_code, 400)
        self.assertEqual(self.client.get("/list").json["total_count"], 2)

    def test_failed_note_keeps_patient_and_draft(self):
        response = self.save("Draft for second patient", self.patient_b, fields={"author": ""})
        self.assertEqual(response.status_code, 400)
        self.assertIn(f'name="patient_id" value="{self.patient_b}"'.encode(), response.data)
        self.assertIn(b"Draft for second patient", response.data)

    def test_cross_site_and_missing_token_cannot_write(self):
        self.assertEqual(self.client.post("/add", data={"note": "blocked"}).status_code, 403)
        self.assertEqual(self.save("blocked", headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(self.client.get("/list").json["total_count"], 0)
        self.save("Original synthetic draft")
        stale = self.chart()["notes"][0]
        self.assertEqual(self.edit_note(stale, note="Newer saved draft").status_code, 303)
        current = self.chart()["notes"][0]
        history = self.history("notes", stale["id"])
        for token in ("expired-token", "診" * 43):
            response = self.edit_note(stale, note="Keep my unsaved clinical draft", csrf_token=token)
            self.assertEqual(response.status_code, 403)
            self.assertIn(b"Keep my unsaved clinical draft", response.data)
            self.assertIn(b"Your submitted values are preserved", response.data)
            edit_form = response.data.split(f'action="/notes/{stale["id"]}/edit"'.encode(), 1)[1].split(b"</form>", 1)[0]
            self.assertIn(b'name="version" value="1"', edit_form)
            self.assertEqual(self.chart()["notes"][0], current)
            self.assertEqual(self.history("notes", stale["id"]), history)

    def test_pagination_and_storage_error(self):
        for number in range(8):
            self.save(f"Synthetic finding {number}")
        first, second = self.client.get("/list").json, self.client.get("/list?page=2").json
        self.assertEqual((len(first["notes"]), first["has_next"]), (6, True))
        self.assertEqual((len(second["notes"]), second["has_next"]), (2, False))
        with patch.object(module.sqlite3, "connect", side_effect=sqlite3.OperationalError("private-database-detail")):
            response = self.client.get("/")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b"private-database-detail", response.data)
            failed_save = self.save("Keep this synthetic draft during an outage", self.patient_b)
            self.assertEqual(failed_save.status_code, 503)
            self.assertIn(b"Keep this synthetic draft during an outage", failed_save.data)
            self.assertIn(b"Your submitted values are preserved", failed_save.data)
            self.assertIn(b"readonly", failed_save.data)
            self.assertIn(b"Dr. Morgan Chen", failed_save.data)
            self.assertNotIn(b'action="/add"', failed_save.data)
            self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/").headers["Cache-Control"], "no-store")

    def test_empty_patient_state_is_clear(self):
        empty = module.create_app({"TESTING": True, "HEALTH_CHART_DB": str(Path(self.directory.name) / "empty.sqlite3")})
        response = empty.test_client().get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No patient selected", response.data)
        self.assertIn(b"Patient charts", response.data)
        self.assertNotIn(b'action="/add"', response.data)

    def test_mysql_migration_serializes_ddl_and_preserves_legacy_columns(self):
        credentials = {"host": "synthetic.invalid", "username": "synthetic", "password": "SyntheticOnly", "dbname": "labdb"}
        boto3 = MagicMock()
        boto3.client.return_value.get_secret_value.return_value = {"SecretString": json.dumps(credentials)}
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [{"acquired": 1}, None, None]
        cursor.fetchall.side_effect = [
            [{"Field": "id", "Type": "int"}, {"Field": "note", "Type": "varchar(255)"}],
            [{"Field": "id", "Type": "int"}, {"Field": "name", "Type": "varchar(120)"},
             {"Field": "mrn", "Type": "varchar(40)"}, {"Field": "date_of_birth", "Type": "date"}],
        ]
        with patch.dict("sys.modules", {"boto3": boto3}), patch("pymysql.connect", return_value=connection):
            app = module.create_app({"TESTING": True, "HEALTH_CHART_DB": "", "AWS_REGION": "ap-northeast-1"})
            app.init_db()
        queries = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(queries[0].startswith("SELECT GET_LOCK"))
        self.assertIn("ALTER TABLE notes MODIFY COLUMN note TEXT NOT NULL", queries)
        self.assertIn("ALTER TABLE notes ADD COLUMN patient_id INT NULL", queries)
        self.assertIn("ALTER TABLE notes ADD COLUMN signed_patient TEXT NULL", queries)
        self.assertTrue(any(query.startswith("CREATE TABLE IF NOT EXISTS chart_history") for query in queries))
        self.assertTrue(queries[-1].startswith("SELECT RELEASE_LOCK"))
        self.assertFalse(any("DROP" in query or "DELETE" in query for query in queries))
        boto3.client.assert_called_with("secretsmanager", region_name="ap-northeast-1")


if __name__ == "__main__":
    unittest.main()
