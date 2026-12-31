"""A valid subset of hashes cannot stand in for a complete development bundle."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify_development import MANIFEST, RUNTIME_OUTPUTS, verify


class DevelopmentManifestTests(unittest.TestCase):
    def setUp(self):
        work = Path(__file__).resolve().parents[1] / ".work"
        work.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=work)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(work.resolve()))
        self.addCleanup(self.temp.cleanup)
        self.files = {"one.txt": b"one", "sub/two.txt": b"two"}
        for name, data in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.write_manifest(self.files)

    def write_manifest(self, files):
        (self.root / MANIFEST).write_text("".join(hashlib.sha256(data).hexdigest() + "  " + name + "\n"
                                                  for name, data in files.items()), encoding="utf8")

    def test_complete_manifest_and_documented_runtime_outputs(self):
        for name in RUNTIME_OUTPUTS:
            path = self.root / name
            path.mkdir()
            (path / "local-session.json").write_text("runtime output")
        self.assertEqual(verify(self.root), 2)

    def test_extra_file_is_rejected(self):
        (self.root / "extra.txt").write_text("not packaged")
        with self.assertRaisesRegex(ValueError, "file set differs"):
            verify(self.root)

    def test_removed_manifest_entry_with_file_present_is_rejected(self):
        self.write_manifest({"one.txt": b"one"})
        with self.assertRaisesRegex(ValueError, "file set differs"):
            verify(self.root)

    def test_missing_and_changed_files_are_rejected(self):
        (self.root / "one.txt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed development file"):
            verify(self.root)
        (self.root / "one.txt").unlink()
        with self.assertRaisesRegex(ValueError, "Invalid development entry"):
            verify(self.root)

    def test_empty_manifest_is_rejected(self):
        self.write_manifest({})
        with self.assertRaisesRegex(ValueError, "Empty development manifest"):
            verify(self.root)

    def test_runtime_output_does_not_hide_nested_extra_files(self):
        (self.root / "sub/.run").mkdir()
        (self.root / "sub/.run/extra.txt").write_text("unlisted")
        with self.assertRaisesRegex(ValueError, "file set differs"):
            verify(self.root)


if __name__ == "__main__":
    unittest.main()
