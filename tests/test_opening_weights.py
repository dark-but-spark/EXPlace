"""Unit tests for the opening-weight curve (research/DESIGN_opening_weights.md)."""

import math
import pathlib
import sys
import unittest
from dataclasses import FrozenInstanceError

import numpy as np


SRC_DIR = pathlib.Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from experiments import adaptive_reward as ar  # noqa: E402

from experiments.adaptive_reward import (  # noqa: E402
    OpeningWeights,
    PPACorrelationWeightLearner,
    apply_reward_opening,
    opening_weights,
)

COEFF_TOL = 1e-12


class OpeningWeightsAnchorsTest(unittest.TestCase):
    def test_alpha_one_is_the_e10_champion(self):
        opening = opening_weights(1.0)
        expected = [0.10, 0.20, 0.50, 0.15, 0.05]
        for got, want in zip(opening.as_coeff(), expected):
            self.assertAlmostEqual(got, want, delta=COEFF_TOL)
        self.assertEqual(opening.hier_borrowed, 0.0)
        self.assertEqual(opening.alpha, 1.0)

    def test_alpha_zero_is_the_original_reg_heavy_method(self):
        opening = opening_weights(0.0)
        expected = [0.40, 0.20, 0.20, 0.15, 0.05]
        for got, want in zip(opening.as_coeff(), expected):
            self.assertAlmostEqual(got, want, delta=COEFF_TOL)
        self.assertEqual(opening.hier_borrowed, 0.0)

    def test_alpha_half_is_documented_midpoint(self):
        opening = opening_weights(0.5)
        expected = [0.25, 0.20, 0.35, 0.15, 0.05]
        for got, want in zip(opening.as_coeff(), expected):
            self.assertAlmostEqual(got, want, delta=COEFF_TOL)

    def test_as_dict_uses_fixed_mask_order(self):
        opening = opening_weights(1.0)
        self.assertEqual(
            opening.as_dict(),
            {"reg": 0.10, "hier": 0.20, "df": 0.50, "wire": 0.15, "port": 0.05},
        )


class OpeningWeightsInvariantsTest(unittest.TestCase):
    def test_sweep_keeps_sum_port_and_min_weight(self):
        for step in range(101):
            alpha = step / 100.0
            opening = opening_weights(alpha)
            coeff = opening.as_coeff()
            self.assertEqual(len(coeff), 5)
            self.assertAlmostEqual(sum(coeff), 1.0, delta=COEFF_TOL)
            self.assertAlmostEqual(coeff[4], 0.05, delta=COEFF_TOL)
            for name, value in zip(("reg", "hier", "df", "wire"), coeff[:4]):
                self.assertGreaterEqual(
                    value + COEFF_TOL, 0.02, msg=f"{name} at alpha={alpha}"
                )

    def test_weights_are_monotone_between_the_two_anchors(self):
        previous_df = -math.inf
        for step in range(101):
            coeff = opening_weights(step / 100.0).as_coeff()
            self.assertGreaterEqual(coeff[2], previous_df - COEFF_TOL)
            previous_df = coeff[2]
            self.assertAlmostEqual(coeff[1], 0.20, delta=COEFF_TOL)
            self.assertAlmostEqual(coeff[3], 0.15, delta=COEFF_TOL)

    def test_alpha_is_recorded_verbatim_and_frozen(self):
        opening = opening_weights(0.37)
        self.assertEqual(opening.alpha, 0.37)
        self.assertIsInstance(opening, OpeningWeights)
        with self.assertRaises(FrozenInstanceError):
            opening.df = 0.99

    def test_as_coeff_returns_a_fresh_list(self):
        opening = opening_weights(1.0)
        first = opening.as_coeff()
        first[2] = 0.0
        self.assertAlmostEqual(opening.as_coeff()[2], 0.50, delta=COEFF_TOL)


class OpeningWeightsBorrowingTest(unittest.TestCase):
    def test_reg_floor_borrows_from_hier_and_reports_it(self):
        opening = opening_weights(1.0, hier=0.30)
        self.assertAlmostEqual(opening.reg, 0.10, delta=COEFF_TOL)
        self.assertAlmostEqual(opening.hier, 0.20, delta=COEFF_TOL)
        self.assertAlmostEqual(opening.df, 0.50, delta=COEFF_TOL)
        self.assertAlmostEqual(opening.hier_borrowed, 0.10, delta=COEFF_TOL)
        self.assertAlmostEqual(sum(opening.as_coeff()), 1.0, delta=COEFF_TOL)

    def test_borrowing_past_min_weight_is_rejected(self):
        # df=.60, hier=.05, wire=.25 leaves reg=.05 -> borrow .05 from hier
        # would leave hier=0.0 < min_weight.
        with self.assertRaises(ValueError) as ctx:
            opening_weights(1.0, hier=0.05, wire=0.25, df_hi=0.60)
        self.assertIn("min_weight", str(ctx.exception))

    def test_borrowing_exactly_down_to_min_weight_is_allowed(self):
        # df=.60, hier=.07, wire=.23 leaves reg=.05 -> borrow .05 -> hier=.02.
        opening = opening_weights(1.0, hier=0.07, wire=0.23, df_hi=0.60)
        self.assertAlmostEqual(opening.hier, 0.02, delta=COEFF_TOL)
        self.assertAlmostEqual(opening.reg, 0.10, delta=COEFF_TOL)
        self.assertAlmostEqual(opening.hier_borrowed, 0.05, delta=COEFF_TOL)
        self.assertAlmostEqual(sum(opening.as_coeff()), 1.0, delta=COEFF_TOL)

    def test_no_borrow_when_reg_is_above_the_floor(self):
        opening = opening_weights(0.0, hier=0.20)
        self.assertEqual(opening.hier_borrowed, 0.0)
        self.assertAlmostEqual(opening.reg, 0.40, delta=COEFF_TOL)


class OpeningWeightsValidationTest(unittest.TestCase):
    def assert_rejects(self, **kwargs):
        with self.assertRaises(ValueError):
            opening_weights(**kwargs)

    def test_alpha_out_of_range(self):
        for alpha in (-1e-9, -0.1, 1.0000001, 1.1, float("nan"), float("inf")):
            with self.subTest(alpha=alpha):
                self.assert_rejects(alpha=alpha)

    def test_bad_df_bounds(self):
        self.assert_rejects(alpha=1.0, df_lo=0.0)
        self.assert_rejects(alpha=1.0, df_lo=-0.1)
        self.assert_rejects(alpha=1.0, df_lo=0.50, df_hi=0.40)
        self.assert_rejects(alpha=1.0, df_hi=0.96)

    def test_bad_port_and_wire(self):
        self.assert_rejects(alpha=1.0, port=0.0)
        self.assert_rejects(alpha=1.0, port=-0.05)
        self.assert_rejects(alpha=1.0, wire=0.0)
        self.assert_rejects(alpha=1.0, wire=-0.15)

    def test_hier_below_min_weight(self):
        self.assert_rejects(alpha=1.0, hier=0.001)
        self.assert_rejects(alpha=1.0, hier=0.01, min_weight=0.02)

    def test_reg_floor_below_min_weight(self):
        self.assert_rejects(alpha=1.0, reg_floor=0.01, min_weight=0.02)

    def test_min_weight_too_large_for_budget(self):
        self.assert_rejects(alpha=1.0, min_weight=0.30)

    def test_negative_min_weight(self):
        self.assert_rejects(alpha=1.0, min_weight=-0.02)

    def test_error_messages_carry_the_value(self):
        with self.assertRaises(ValueError) as ctx:
            opening_weights(1.5)
        self.assertIn("1.5", str(ctx.exception))


class OpeningWeightsLearnerIntegrationTest(unittest.TestCase):
    def test_learnable_budget_and_prior_stay_normalized(self):
        order = ["reg", "hier", "df", "wire", "port"]
        coeff = opening_weights(1.0, hier=0.30).as_coeff()
        learner = PPACorrelationWeightLearner(
            mask_names=order,
            initial_weights=coeff,
            learnable_masks=["reg", "hier", "df", "wire"],
            min_observations=3,
        )
        self.assertAlmostEqual(learner.learnable_budget, 0.95, delta=COEFF_TOL)
        self.assertAlmostEqual(float(np.sum(learner.prior)), 1.0, delta=COEFF_TOL)
        self.assertEqual(learner.initial_weights.tolist(), coeff)


class OpeningWeightsMatchesE10GridTest(unittest.TestCase):
    """alpha = k/3 must reproduce the real E10 grid configs in config/e10_grid/."""

    # Values copied from config/e10_grid/e10_fixed_df{20,30,40,50}_hier20.yaml.
    E10_DF20_H20 = [0.40, 0.20, 0.20, 0.15, 0.05]
    E10_DF30_H20 = [0.30, 0.20, 0.30, 0.15, 0.05]
    E10_DF40_H20 = [0.20, 0.20, 0.40, 0.15, 0.05]
    E10_DF50_H20 = [0.10, 0.20, 0.50, 0.15, 0.05]

    def test_alpha_thirds_recover_the_grid(self):
        cases = [
            (0.0, self.E10_DF20_H20),
            (1.0 / 3.0, self.E10_DF30_H20),
            (2.0 / 3.0, self.E10_DF40_H20),
            (1.0, self.E10_DF50_H20),
        ]
        for alpha, expected in cases:
            with self.subTest(alpha=alpha):
                coeff = opening_weights(alpha).as_coeff()
                for got, want in zip(coeff, expected):
                    self.assertAlmostEqual(got, want, delta=COEFF_TOL)


class ApplyRewardOpeningTest(unittest.TestCase):
    def base_config(self, **overrides):
        config = {
            "used_masks": ["reg", "hier", "df", "wire", "port", "pos"],
            "reward_opening": {"alpha": 1.0},
        }
        config.update(overrides)
        return config

    def test_absent_key_leaves_config_untouched(self):
        config = {"used_masks": ["reg", "hier", "df", "wire", "port", "pos"],
                  "trade_off_coeff": [0.45, 0.20, 0.15, 0.15, 0.05]}
        before = list(config["trade_off_coeff"])
        self.assertIsNone(apply_reward_opening(config))
        self.assertEqual(config["trade_off_coeff"], before)

    def test_explicit_none_leaves_config_untouched(self):
        config = self.base_config(reward_opening=None)
        config["trade_off_coeff"] = [0.45, 0.20, 0.15, 0.15, 0.05]
        self.assertIsNone(apply_reward_opening(config))
        self.assertEqual(config["trade_off_coeff"], [0.45, 0.20, 0.15, 0.15, 0.05])

    def test_alpha_one_replaces_the_coeff(self):
        config = self.base_config()
        opening = apply_reward_opening(config)
        self.assertIsInstance(opening, OpeningWeights)
        for got, want in zip(config["trade_off_coeff"], [0.10, 0.20, 0.50, 0.15, 0.05]):
            self.assertAlmostEqual(got, want, delta=COEFF_TOL)

    def test_conflict_with_explicit_coeff_raises(self):
        config = self.base_config(trade_off_coeff=[0.45, 0.20, 0.15, 0.15, 0.05])
        with self.assertRaises(ValueError) as ctx:
            apply_reward_opening(config)
        self.assertIn("mutually exclusive", str(ctx.exception))

    def test_unknown_keys_raise(self):
        config = self.base_config(reward_opening={"alpha": 1.0, "tmp": 0.1})
        with self.assertRaises(ValueError) as ctx:
            apply_reward_opening(config)
        self.assertIn("tmp", str(ctx.exception))

    def test_non_mapping_raises(self):
        config = self.base_config(reward_opening=[1.0])
        with self.assertRaises(ValueError):
            apply_reward_opening(config)

    def test_mask_order_must_match(self):
        config = self.base_config()
        config["used_masks"] = ["df", "reg", "hier", "wire", "port", "pos"]
        with self.assertRaises(ValueError) as ctx:
            apply_reward_opening(config)
        self.assertIn("used_masks", str(ctx.exception))

    def test_invalid_alpha_propagates_with_value(self):
        config = self.base_config(reward_opening={"alpha": 2.0})
        with self.assertRaises(ValueError) as ctx:
            apply_reward_opening(config)
        self.assertIn("2.0", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

class OpeningUniformPathTest(unittest.TestCase):
    """path="uniform"：从"无偏向的 uniform 锚点"插值到 E10 冠军点。"""

    def test_anchor_is_the_unbiased_uniform_vector(self):
        self.assertEqual(ar.uniform_coefficients(),
                         [0.2375, 0.2375, 0.2375, 0.2375, 0.05])
        ow = ar.opening_weights(0.0, path="uniform")
        self.assertEqual(ow.as_coeff(), [0.2375, 0.2375, 0.2375, 0.2375, 0.05])
        self.assertEqual(ow.hier_borrowed, 0.0)

    def test_champion_endpoint_matches_the_df_path(self):
        self.assertEqual(ar.opening_weights(1.0, path="uniform").as_coeff(),
                         ar.opening_weights(1.0, path="df").as_coeff())

    def test_midpoint_is_the_simplex_average(self):
        ow = ar.opening_weights(0.5, path="uniform")
        self.assertEqual(ow.as_coeff(), [0.16875, 0.21875, 0.36875, 0.19375, 0.05])

    def test_every_point_sums_to_one_and_keeps_port(self):
        for i in range(11):
            ow = ar.opening_weights(i / 10.0, path="uniform")
            coeff = ow.as_coeff()
            self.assertAlmostEqual(sum(coeff), 1.0, places=12)
            self.assertAlmostEqual(coeff[4], 0.05, places=12)
            self.assertTrue(all(v >= 0.02 - 1e-12 for v in coeff[:4]))

    def test_uniform_path_is_monotone_in_df(self):
        dfs = [ar.opening_weights(i / 10.0, path="uniform").df for i in range(11)]
        self.assertEqual(dfs, sorted(dfs))

    def test_rejects_unknown_path(self):
        with self.assertRaisesRegex(ValueError, "path must be one of"):
            ar.opening_weights(0.5, path="cluster")

    def test_apply_reward_opening_accepts_the_path_key(self):
        config = {"used_masks": ["reg", "hier", "df", "wire", "port", "pos"],
                  "reward_opening": {"alpha": 0.0, "path": "uniform"}}
        opening = ar.apply_reward_opening(config)
        self.assertEqual(config["trade_off_coeff"],
                         [0.2375, 0.2375, 0.2375, 0.2375, 0.05])
        self.assertEqual(opening.alpha, 0.0)
