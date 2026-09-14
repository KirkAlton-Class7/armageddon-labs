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
        self.assertEqual(legacy["notes"][0]["created_at"], "")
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
            self.assertIn(b"Your unsaved draft", failed_save.data)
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
        cursor.fetchone.side_effect = [{"acquired": 1}, None]
        cursor.fetchall.return_value = [{"Field": "id", "Type": "int"}, {"Field": "note", "Type": "varchar(255)"}]
        with patch.dict("sys.modules", {"boto3": boto3}), patch("pymysql.connect", return_value=connection):
            app = module.create_app({"TESTING": True, "HEALTH_CHART_DB": "", "AWS_REGION": "ap-northeast-1"})
            app.init_db()
        queries = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(queries[0].startswith("SELECT GET_LOCK"))
        self.assertIn("ALTER TABLE notes MODIFY COLUMN note TEXT NOT NULL", queries)
        self.assertIn("ALTER TABLE notes ADD COLUMN patient_id INT NULL", queries)
        self.assertTrue(queries[-1].startswith("SELECT RELEASE_LOCK"))
        self.assertFalse(any("DROP" in query or "DELETE" in query for query in queries))
        boto3.client.assert_called_with("secretsmanager", region_name="ap-northeast-1")


if __name__ == "__main__":
    unittest.main()
