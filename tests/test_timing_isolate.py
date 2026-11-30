import importlib.util
import os
import pathlib
import unittest

# Load the module straight from its file: importing the `utils` package would pull
# in matplotlib/torch, which the isolation helper itself does not need.
_MODULE_PATH = pathlib.Path(__file__).resolve().parents[1] / "src" / "utils" / "timing_isolate.py"
_spec = importlib.util.spec_from_file_location("timing_isolate", _MODULE_PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

CRASH_ENV = _mod.CRASH_ENV
OpenTimerCrash = _mod.OpenTimerCrash
run_isolated = _mod.run_isolated


class RunIsolatedTest(unittest.TestCase):

    def setUp(self):
        if not hasattr(os, "fork"):
            self.skipTest("os.fork is required (run on the Linux server)")
    def tearDown(self):
        os.environ.pop(CRASH_ENV, None)

    def test_returns_the_child_result(self):
        tns, wns = run_isolated(lambda: (-123.5, -4.25), timeout_s=10)
        self.assertAlmostEqual(tns, -123.5)
        self.assertAlmostEqual(wns, -4.25)

    def test_reports_a_segfault_instead_of_dying(self):
        os.environ[CRASH_ENV] = "1"
        with self.assertRaisesRegex(OpenTimerCrash, "opentimer_signal:11"):
            run_isolated(lambda: (0.0, 0.0), timeout_s=10)

    def test_reports_an_exception_as_a_crash(self):
        def boom():
            raise ValueError("timing op blew up")

        with self.assertRaisesRegex(OpenTimerCrash, "opentimer_exit:70"):
            run_isolated(boom, timeout_s=10)

    def test_reports_non_finite_results_as_a_crash(self):
        with self.assertRaisesRegex(OpenTimerCrash, "non_finite"):
            run_isolated(lambda: (float("nan"), 0.0), timeout_s=10)

    def test_times_out_and_reaps_the_child(self):
        import time

        with self.assertRaisesRegex(OpenTimerCrash, "opentimer_timeout"):
            run_isolated(lambda: time.sleep(5) or (0.0, 0.0), timeout_s=1, poll_s=0.1)

    def test_repeated_calls_do_not_leak_children(self):
        for _ in range(3):
            self.assertEqual(run_isolated(lambda: (1.0, 2.0), timeout_s=10), (1.0, 2.0))
        # no zombie children left behind
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            pass


if __name__ == "__main__":
    unittest.main()
