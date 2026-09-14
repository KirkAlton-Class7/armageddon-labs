"""Offline check that the Golden AMI builder and Terraform identify the same release."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1]
BUILDER = (MODULE / "templates/health-chart-golden-image.sh.tpl").read_text()
COPY_PROGRAM = BUILDER.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]


class ApplicationPackagingTests(unittest.TestCase):
    def test_manifest_matches_terraform_and_excludes_local_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, target = root / "source", root / "baked"
            for name, content in {
                "app.py": "# synthetic application\n",
                "requirements.txt": "Flask>=3.1,<4\n",
                "templates/index.html": "<h1>Example</h1>\n",
                "templates/chart/sign.html": "<button>Sign</button>\n",
                "static/style.css": "body{color:teal}\n",
                "static/icons/chart.svg": "<svg/>\n",
                "README.md": "Do not deploy documentation\n",
                ".env": "SYNTHETIC_SECRET=not-a-key\n",
                "charts.sqlite3": "not a runtime asset\n",
                "static/.private.css": "not a runtime asset\n",
                "static/__pycache__/unused.css": "not a runtime asset\n",
            }.items():
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            built = subprocess.run([sys.executable, "-", str(source), str(target)],
                                   input=COPY_PROGRAM, text=True, capture_output=True, check=True).stdout.strip()
            locals_text = (MODULE / "locals.tf").read_text()
            declarations = locals_text.split("  app_source_dir =", 1)[1].split("  # EC2 user data", 1)[0]
            declarations = "  app_source_dir =" + declarations
            declarations = declarations.replace('"${path.module}/../../../app"', json.dumps(str(source)), 1)
            (root / "main.tf").write_text("locals {\n" + declarations + "\n}\n")
            result = subprocess.run(["terraform", "console", "-no-color"], input="local.app_source_sha256\n",
                                    cwd=root, text=True, capture_output=True, check=True)
            self.assertEqual(built, json.loads(result.stdout))
            self.assertEqual(sorted(str(path.relative_to(target)) for path in target.rglob("*") if path.is_file()),
                             ["app.py", "requirements.txt", "static/icons/chart.svg", "static/style.css", "templates/chart/sign.html", "templates/index.html"])
            (source / "templates/chart/sign.html").write_text("<button>Sign this chart</button>\n")
            changed = subprocess.run(["terraform", "console", "-no-color"], input="local.app_source_sha256\n",
                                     cwd=root, text=True, capture_output=True, check=True)
            self.assertNotEqual(built, json.loads(changed.stdout))
            (source / "linked.py").symlink_to(source / "app.py")
            rejected = subprocess.run([sys.executable, "-", str(source), str(root / "rejected")],
                                      input=COPY_PROGRAM, text=True, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("regular file", rejected.stderr)

    def test_boot_rejects_stale_release_before_schema_setup(self):
        template = (MODULE / "templates/health-chart-user-data.sh.tpl").read_text()
        verification = template.split("test -x /opt/health-chart/venv/bin/gunicorn", 1)[0]
        self.assertNotIn("--init-db", verification)
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "source-sha256"
            script = verification.replace("/opt/health-chart/.source-sha256", str(marker)).replace("${source_sha256}", "expected-release")
            marker.write_text("older-release\n")
            stale = subprocess.run(["bash"], input=script, text=True, capture_output=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("AMI/source mismatch", stale.stderr)
            marker.write_text("expected-release\n")
            current = subprocess.run(["bash"], input=script, text=True, capture_output=True)
            self.assertEqual(current.returncode, 0)


if __name__ == "__main__":
    unittest.main()
