import queue
import threading
import unittest

from app.operations import Budget, Stopped


class BudgetTests(unittest.TestCase):
    def test_worker_exception_is_not_confused_with_result_queue_timeout(self):
        def fail():
            raise queue.Empty("worker error")

        with self.assertRaises(queue.Empty):
            Budget(threading.Event(), 0.03).call(fail, 0.03)

    def test_cancelled_or_expired_operation_never_starts_a_worker(self):
        called = []
        event = threading.Event()
        event.set()
        budget = Budget(event, 1)
        with self.assertRaises(Stopped):
            budget.call(lambda: called.append(True), 1)
        event.clear()
        budget = Budget(event, 0)
        with self.assertRaises(Stopped):
            budget.call(lambda: called.append(True), 1)
        self.assertEqual(called, [])

    def test_abandoned_worker_remains_pending_until_it_finishes(self):
        release = threading.Event()
        budget = Budget(threading.Event(), 0.02)
        try:
            with self.assertRaises(Stopped):
                budget.call(lambda: release.wait(1), 0.02)
            self.assertFalse(budget.pending[0].is_set())
        finally:
            release.set()
        self.assertTrue(budget.pending[0].wait(1))
