"""Failed worker cleanup must not orphan the rest of a session or its peers."""

from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

from metropolis import CASES, Case, clean


class CleanupTests(unittest.TestCase):
    def task(self, name, calls, fail=False):
        def close():
            calls.append(name)
            if fail:
                raise RuntimeError(name)
        return SimpleNamespace(close=close, touched=0)

    def test_case_attempts_every_cleanup_and_discards_forecast_after_failure(self):
        calls = []
        case = Case.__new__(Case)
        case.lock = threading.RLock()
        case.closed = False
        case.plan = object()
        case.audit = self.task('audit', calls, fail=True)
        case.job = self.task('inspection', calls, fail=True)
        case.review = self.task('review', calls)
        with self.assertRaises(ExceptionGroup) as failures:
            case.close()
        self.assertEqual(calls, ['audit', 'inspection', 'review'])
        self.assertTrue(case.closed)
        self.assertIsNone(case.plan)
        self.assertEqual([str(error) for error in failures.exception.exceptions], ['audit', 'inspection'])

    def test_sweeper_attempts_all_removed_sessions_after_one_close_fails(self):
        calls = []
        old = self.task('old', calls, fail=True)
        later = self.task('later', calls)
        with patch.dict(CASES, {'old': old, 'later': later}, clear=True):
            with self.assertRaises(ExceptionGroup) as failures:
                clean(force=True)
            self.assertEqual(calls, ['old', 'later'])
            self.assertFalse(CASES)
            self.assertEqual([str(error) for error in failures.exception.exceptions], ['old'])


if __name__ == '__main__':
    unittest.main()
