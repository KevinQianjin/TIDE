"""Archive publication must recover cleanly from interrupted or failed builds."""
import hashlib
import json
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
        self.repo = patch.object(builder, "ROOT", self.root)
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

    def publish(self, output=None):
        return builder.publish_development(self.release, output or self.output, {}, {}, 'test-commit')

    def test_zip_and_report_are_both_published(self):
        result = self.publish()
        self.assertEqual(json.loads(self.output.with_suffix('.json').read_text()), result)
        self.assertEqual(result['sha256'], hashlib.sha256(self.output.read_bytes()).hexdigest())
        self.assert_no_pending()

    def test_json_destination_is_rejected_without_creating_outputs(self):
        wrong = self.output.with_suffix('.json')
        with self.assertRaisesRegex(ValueError, '.zip suffix'):
            self.publish(wrong)
        self.assertFalse(wrong.exists())
        self.assertFalse(self.output.exists())

    def test_existing_report_is_preserved_and_zip_not_published(self):
        self.output.parent.mkdir()
        report = self.output.with_suffix('.json')
        report.write_bytes(b'previous report')
        with self.assertRaises(FileExistsError):
            self.publish()
        self.assertEqual(report.read_bytes(), b'previous report')
        self.assertFalse(self.output.exists())
        self.assert_no_pending()

    def test_concurrent_report_creation_is_preserved(self):
        publish = builder._publish_archive
        report = self.output.with_suffix('.json')

        def competitor(pending, target):
            if target == report:
                target.write_bytes(b'concurrent report')
            publish(pending, target)

        with patch.object(builder, '_publish_archive', side_effect=competitor):
            with self.assertRaises(FileExistsError):
                self.publish()
        self.assertEqual(report.read_bytes(), b'concurrent report')
        self.assertFalse(self.output.exists())
        self.assert_no_pending()

    def test_concurrent_zip_creation_rolls_back_only_own_report(self):
        publish = builder._publish_archive

        def competitor(pending, target):
            if target == self.output:
                target.write_bytes(b'concurrent ZIP')
            publish(pending, target)

        with patch.object(builder, '_publish_archive', side_effect=competitor):
            with self.assertRaises(FileExistsError):
                self.publish()
        self.assertEqual(self.output.read_bytes(), b'concurrent ZIP')
        self.assertFalse(self.output.with_suffix('.json').exists())
        self.assert_no_pending()

    def test_changed_report_is_preserved_when_zip_loses_a_race(self):
        publish = builder._publish_archive
        report = self.output.with_suffix('.json')

        def competitor(pending, target):
            if target == self.output:
                report.write_bytes(b'edited by another process')
                target.write_bytes(b'concurrent ZIP')
            publish(pending, target)

        with patch.object(builder, '_publish_archive', side_effect=competitor):
            with self.assertRaises(FileExistsError):
                self.publish()
        self.assertEqual(report.read_bytes(), b'edited by another process')
        self.assert_no_pending()

    def test_v6_overlay_excludes_v9_and_other_editions(self):
        overlays = builder.select_overlays([
            'hong-kong/v6/app/example.py', 'hong-kong/v6/tools/example.py',
            'hong-kong/v9/app/example.py', 'hong-kong/app/legacy.py',
            'hong-kong/v6/v9/other.py', 'virtual-city/app/example.py',
            'hong-kong/v6/README.md',
        ])
        self.assertEqual(set(overlays), {'app/example.py', 'tools/example.py'})
        self.assertTrue(all(path.is_relative_to(self.root) for path in overlays.values()))


if __name__ == "__main__":
    unittest.main()
