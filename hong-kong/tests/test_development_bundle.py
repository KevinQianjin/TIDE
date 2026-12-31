"""Archive publication must recover cleanly from interrupted or failed builds."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import development_bundle as builder


class DevelopmentBundleTests(unittest.TestCase):
    def setUp(self):
        work = Path(__file__).resolve().parents[1] / ".work"
        work.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=work)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(work.resolve()))
        self.addCleanup(self.temp.cleanup)
        self.repo = patch.object(builder, "REPO", self.root)
        self.repo.start()
        self.addCleanup(self.repo.stop)
        self.release = self.root / "release.zip"
        self.output = self.root / "output/demo.zip"
        with ZipFile(self.release, "w") as archive:
            archive.writestr("TIDE-HK-v6/app/example.py", b"old source")
            archive.writestr("TIDE-HK-v6/SHA256SUMS.txt", b"original manifest")

    def assert_no_pending(self):
        self.assertEqual(list(self.output.parent.glob("*.pending")), [])

    def test_verified_source_overlay_and_manifest_are_published(self):
        source = self.root / "source.py"
        source.write_bytes(b"new source")
        count = builder.assemble_archive(self.release, self.output, {"app/example.py": source}, {})
        with ZipFile(self.output) as archive:
            self.assertEqual(count, len(archive.namelist()))
            self.assertEqual(archive.read(builder.PREFIX + "app/example.py"), b"new source")
            self.assertEqual(archive.read(builder.PREFIX + "RELEASE-SHA256SUMS.txt"), b"original manifest")
            for line in archive.read(builder.PREFIX + "DEVELOPMENT-SHA256SUMS.txt").decode().splitlines():
                expected, name = line.split("  ", 1)
                self.assertEqual(hashlib.sha256(archive.read(builder.PREFIX + name)).hexdigest(), expected)
        self.assert_no_pending()

    def test_write_failure_leaves_no_final_zip_and_retry_succeeds(self):
        missing = self.root / "missing.py"
        with self.assertRaises(FileNotFoundError):
            builder.assemble_archive(self.release, self.output, {"app/z-missing.py": missing}, {})
        self.assertFalse(self.output.exists())
        self.assert_no_pending()
        missing.write_bytes(b"recovered")
        builder.assemble_archive(self.release, self.output, {"app/z-missing.py": missing}, {})
        self.assertTrue(self.output.exists())
        self.assert_no_pending()

    def test_failed_readback_never_publishes(self):
        with patch.object(builder.hashlib, "file_digest", side_effect=OSError("readback interrupted")):
            with self.assertRaisesRegex(OSError, "readback interrupted"):
                builder.assemble_archive(self.release, self.output, {}, {})
        self.assertFalse(self.output.exists())
        self.assert_no_pending()

    def test_existing_output_is_preserved(self):
        self.output.parent.mkdir()
        self.output.write_bytes(b"previous demo")
        with self.assertRaises(FileExistsError):
            builder.assemble_archive(self.release, self.output, {}, {})
        self.assertEqual(self.output.read_bytes(), b"previous demo")
        self.assert_no_pending()

    def test_concurrent_output_is_preserved(self):
        publish = builder._publish_archive

        def competitor(pending, target):
            target.write_bytes(b"another build won")
            publish(pending, target)

        with patch.object(builder, "_publish_archive", side_effect=competitor):
            with self.assertRaises(FileExistsError):
                builder.assemble_archive(self.release, self.output, {}, {})
        self.assertEqual(self.output.read_bytes(), b"another build won")
        self.assert_no_pending()


if __name__ == "__main__":
    unittest.main()
