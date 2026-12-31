"""Failed worker cleanup must not orphan the rest of a session or its peers."""

from types import SimpleNamespace
from contextlib import closing
from http.client import HTTPConnection
import threading
import time
import unittest
from unittest.mock import patch

from metropolis import CASES, Case, Local, MapHandler, clean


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

    def test_periodic_failures_are_logged_and_another_client_can_request(self):
        failed = threading.Event()

        def broken_cleanup():
            failed.set()
            raise ExceptionGroup('cleanup', [RuntimeError('worker close failed')])

        server = Local(('127.0.0.1', 0), MapHandler)
        server.last = time.monotonic()
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)

        def health():
            with closing(HTTPConnection(*server.server_address, timeout=10)) as client:
                client.request('GET', '/api/health')
                response = client.getresponse()
                response.read()
                self.assertEqual(response.status, 200)

        with patch('metropolis.clean', side_effect=broken_cleanup), patch(
            'blind_web.housekeeping', side_effect=RuntimeError('housekeeping failed')
        ) as housekeeping, self.assertLogs('metropolis', level='ERROR') as logs:
            thread.start()
            try:
                health()
                server.last = 0.0
                self.assertTrue(failed.wait(10))
                health()
                self.assertTrue(thread.is_alive())
                housekeeping.assert_called()
            finally:
                server.shutdown()
                thread.join(3)
                server.server_close()
        self.assertTrue(any('Periodic session cleanup failed' in row for row in logs.output))
        self.assertTrue(any('Periodic blind housekeeping failed' in row for row in logs.output))


if __name__ == '__main__':
    unittest.main()
