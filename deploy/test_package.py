"""Exercise the production allowlist without reading repositories or credentials."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import package

LOCK = "asyncpg==1\ncertifi==2\nfastapi==3\nopenai==4\nalembic==5\n"


class Packaging(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.api, self.web, self.out = root / "server", root / "dist", root / "out"
        for name in ("api/index.py", "app/main.py", "app/distributed.py",
                     "app/safety/helplines.json", ".python-version", ".env", "tests/test_private.py"):
            target = self.api / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text({".python-version": "3.13", "app/safety/helplines.json": "[]"}.get(name, ""))
        (self.web / "chat").mkdir(parents=True)
        for name in ("index.html", "chat/index.html"):
            (self.web / name).write_text("Cloudflare Workers AI")

    def build(self, locked=LOCK):
        with patch.object(package.subprocess, "check_output", return_value=locked):
            return package.build(self.api, self.web, self.out)

    def test_release_isolates_server_files_and_pins_dependencies(self):
        release = self.build()
        self.assertEqual({p.relative_to(self.out).as_posix() for p in self.out.rglob("*") if p.is_file()},
                         {"api/index.py", "app/main.py", "app/distributed.py", "app/safety/helplines.json",
                          "public/index.html", "public/chat/index.html", ".python-version",
                          "vercel.json", "requirements.txt"})
        self.assertEqual((self.out / "requirements.txt").read_text(), LOCK.split("alembic")[0])
        config = json.loads((self.out / "vercel.json").read_bytes())
        self.assertIn({"key": "X-Liora-Release", "value": release}, config["headers"][0]["headers"])
        with self.assertRaises(ValueError):
            self.build()
        self.out = self.out.with_name("second")
        self.assertEqual(release, self.build())
        (self.api / "app/main.py").write_text("version = 2")
        self.out = self.out.with_name("third")
        self.assertNotEqual(release, self.build())

    def test_unexpected_web_assets_fail_before_writing(self):
        for name in (".env", "chat/.hidden.js", "app/config.js", "api/index.js", "test.py", "bundle.map"):
            with self.subTest(name=name):
                path = self.web / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
                with self.assertRaises(ValueError):
                    self.build()
                self.assertFalse(self.out.exists())
                path.unlink()

    def test_rejects_stale_disclosure_or_host(self):
        for text in ("Old provider", "Cloudflare Workers AI https://example.duckdns.org/"):
            (self.web / "chat/index.html").write_text(text)
            with self.assertRaises(ValueError):
                self.build()
            self.assertFalse(self.out.exists())

    def test_rejects_unpinned_local_and_remote_packages(self):
        for dependency in ("openai>=3", "-e ../other", "example @ https://example.org/file.whl"):
            with self.assertRaises(ValueError):
                self.build(LOCK + dependency)
            self.assertFalse(self.out.exists())
