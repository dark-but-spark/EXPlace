import importlib.util
import os
import pathlib
import sys
import unittest

SRC_DIR = pathlib.Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

# adaptive_reward imports numpy only, so this stays usable without torch.
from experiments import adaptive_reward as ar  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "opening_book", SRC_DIR / "experiments" / "opening_book.py")
_book = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_book)


_HAS_YAML = importlib.util.find_spec("yaml") is not None


class OpeningBookCliTest(unittest.TestCase):
    def test_render_matches_the_function(self):
        self.assertEqual(_book.render(1.0), ar.opening_weights(1.0).as_coeff())
        self.assertEqual(_book.render(0.0), [0.40, 0.20, 0.20, 0.15, 0.05])

    def test_sweep_endpoints_and_invariants(self):
        rows = _book.sweep(5)
        self.assertEqual(rows[0]["alpha"], 0.0)
        self.assertEqual(rows[-1]["alpha"], 1.0)
        for row in rows:
            self.assertAlmostEqual(row["sum"], 1.0, places=12)
            self.assertAlmostEqual(row["coeff"][4], 0.05, places=12)   # port
            self.assertTrue(all(v >= 0.02 - 1e-12 for v in row["coeff"][:4]))

    def test_sweep_is_monotone_in_df(self):
        dfs = [row["coeff"][2] for row in _book.sweep(7)]
        self.assertEqual(dfs, sorted(dfs))

    def test_sweep_rejects_a_single_point(self):
        with self.assertRaises(ValueError):
            _book.sweep(1)

    @unittest.skipUnless(_HAS_YAML, 'PyYAML not installed')
    def test_resolve_config_without_the_key_is_verbatim(self):
        tmp = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "ob_no_key.yaml"
        tmp.write_text(
            "name: t\nused_masks: ['reg','hier','df','wire','port','pos']\n"
            "trade_off_coeff: [0.45, 0.20, 0.15, 0.15, 0.05]\n", encoding="utf-8")
        payload = _book.resolve_config(tmp)
        self.assertTrue(payload["ok"])
        self.assertIsNone(payload["reward_opening"])
        self.assertEqual(payload["trade_off_coeff"], [0.45, 0.20, 0.15, 0.15, 0.05])

    @unittest.skipUnless(_HAS_YAML, 'PyYAML not installed')
    def test_resolve_config_with_the_key_reports_alpha(self):
        tmp = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "ob_alpha.yaml"
        tmp.write_text(
            "name: t\nused_masks: ['reg','hier','df','wire','port','pos']\n"
            "reward_opening: {alpha: 1.0}\n", encoding="utf-8")
        payload = _book.resolve_config(tmp)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["alpha"], 1.0)
        self.assertEqual(payload["trade_off_coeff"], [0.1, 0.2, 0.5, 0.15, 0.05])

    @unittest.skipUnless(_HAS_YAML, 'PyYAML not installed')
    def test_resolve_config_flags_mutual_exclusion(self):
        tmp = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "ob_both.yaml"
        tmp.write_text(
            "name: t\nused_masks: ['reg','hier','df','wire','port','pos']\n"
            "trade_off_coeff: [0.45, 0.20, 0.15, 0.15, 0.05]\n"
            "reward_opening: {alpha: 1.0}\n", encoding="utf-8")
        payload = _book.resolve_config(tmp)
        self.assertFalse(payload["ok"])
        self.assertIn("mutually exclusive", payload["error"])

    def test_cli_exit_codes(self):
        self.assertEqual(_book.main(["--alpha", "0.5"]), 0)
        self.assertEqual(_book.main(["--sweep", "3"]), 0)
        self.assertEqual(_book.main(["--alpha", "1.5"]), 2)   # out of range


if __name__ == "__main__":
    unittest.main()
