import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "install_focal_pg_debs"
VERSION = "16.16-1.pgdg20.04+1"


class CustomPostgresPackagesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.debs = self.root / "debs"
        self.debs.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        query = self.bin / "dpkg-query"
        query.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "versions = json.loads(os.environ['INSTALLED_VERSIONS'])\n"
            "print('install ok installed ' + versions[sys.argv[-1]])\n"
        )
        query.chmod(0o755)
        self.versions = {}
        for package in (
            "postgresql-16",
            "postgresql-client-16",
            "postgresql-server-dev-16",
        ):
            self.package(package)

    def package(self, name, version=VERSION, suffix=""):
        directory = self.root / (name + suffix)
        control = directory / "DEBIAN"
        control.mkdir(parents=True)
        (control / "control").write_text(
            f"Package: {name}\nVersion: {version}\n"
            "Architecture: all\nMaintainer: Test <test@example.invalid>\n"
            "Description: Custom PostgreSQL test fixture\n"
        )
        subprocess.run(
            ["dpkg-deb", "--build", str(directory), str(self.debs / (name + suffix + ".deb"))],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        self.versions[name] = version

    def verify(self):
        env = {
            **os.environ,
            "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
            "PG_DEBS_DIR": str(self.debs),
            "PG_VERSIONS": "16",
            "INSTALLED_VERSIONS": json.dumps(self.versions),
        }
        # Keep verification unprivileged and independent of host PostgreSQL.
        return subprocess.run(
            [
                "bash", "-c",
                "function /usr/lib/postgresql/16/bin/pg_config() { echo 'PostgreSQL 16.16'; }\n"
                'source "$1" verify',
                "test", str(SCRIPT),
            ],
            env=env,
            text=True,
            capture_output=True,
        )

    def test_exact_package_versions(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Verified PG16: " + VERSION, result.stdout)

    def test_missing_development_package(self):
        (self.debs / "postgresql-server-dev-16.deb").unlink()
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing postgresql-server-dev-16", result.stderr)

    def test_mismatched_development_package(self):
        (self.debs / "postgresql-server-dev-16.deb").unlink()
        self.package("postgresql-server-dev-16", "16.15-1.pgdg20.04+1", "-old")
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match the PG16 server version", result.stderr)

    def test_duplicate_package(self):
        self.package("postgresql-16", suffix="-duplicate")
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate PostgreSQL package postgresql-16", result.stderr)

    def test_replaced_installed_package(self):
        self.versions["postgresql-server-dev-16"] = "16.9-1.pgdg20.04+1"
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected " + VERSION, result.stderr)

    def test_empty_artifact(self):
        for deb in self.debs.iterdir():
            deb.unlink()
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no PostgreSQL packages", result.stderr)


if __name__ == "__main__":
    unittest.main()
