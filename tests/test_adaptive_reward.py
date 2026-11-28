import pathlib
import sys
import unittest

import numpy as np


SRC_DIR = pathlib.Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from experiments.adaptive_reward import PPACorrelationWeightLearner


class PPACorrelationWeightLearnerTest(unittest.TestCase):
    def make_learner(self, **overrides):
        params = {
            "mask_names": ["reg", "hier", "df", "wire", "port"],
            "initial_weights": [0.45, 0.2, 0.15, 0.15, 0.05],
            "learnable_masks": ["reg", "hier", "df", "wire"],
            "min_observations": 3,
            "update_rate": 1.0,
            "temperature": 0.2,
            "prior_strength": 0.0,
            "min_weight": 0.02,
            "tns_weight": 0.0,
            "wns_weight": 0.0,
        }
        params.update(overrides)
        return PPACorrelationWeightLearner(**params)

    def test_waits_for_minimum_number_of_ppa_observations(self):
        learner = self.make_learner()
        initial = learner.weights.copy()
        result = learner.observe(
            {"reg": 1, "hier": 2, "df": 3, "wire": 4, "port": 5},
            gp_hpwl=10,
        )
        self.assertFalse(result.updated)
        np.testing.assert_allclose(learner.weights, initial)

    def test_increases_weight_of_proxy_correlated_with_bad_ppa(self):
        learner = self.make_learner()
        observations = [
            ({"reg": 1, "hier": 3, "df": 1, "wire": 2, "port": 5}, 10),
            ({"reg": 2, "hier": 2, "df": 1, "wire": 3, "port": 5}, 20),
            ({"reg": 3, "hier": 1, "df": 1, "wire": 1, "port": 5}, 30),
        ]
        for costs, hpwl in observations:
            result = learner.observe(costs, gp_hpwl=hpwl)

        self.assertTrue(result.updated)
        self.assertGreater(result.weights["reg"], result.weights["hier"])
        self.assertAlmostEqual(result.weights["port"], 0.05)
        self.assertAlmostEqual(sum(result.weights.values()), 1.0)

    def test_prior_annealing_releases_a_fully_anchored_prior(self):
        # 解 D2：prior_strength 固定时先验拉力永不消失；anneal 到 episode 后应完全放开。
        observations = [
            ({"reg": 1, "hier": 3, "df": 1, "wire": 2, "port": 5}, 10),
            ({"reg": 2, "hier": 2, "df": 1, "wire": 3, "port": 5}, 20),
            ({"reg": 3, "hier": 1, "df": 1, "wire": 1, "port": 5}, 30),
        ]
        frozen = self.make_learner(prior_strength=1.0)
        released = self.make_learner(prior_strength=1.0, prior_anneal_episodes=30)
        for costs, hpwl in observations:
            frozen.observe(costs, gp_hpwl=hpwl, episode=30)
            released.observe(costs, gp_hpwl=hpwl, episode=30)

        # prior_strength=1 且不衰减 → 学到的方向完全不进入
        self.assertAlmostEqual(frozen.weights[0], frozen.prior[0] * 0.87 + 0.02, places=6)
        # episode == anneal_episodes → 先验项归零，与 penalty 同向的 reg 应明显上升
        self.assertGreater(released.weights[0], frozen.weights[0] + 0.05)

    def test_temperature_annealing_softens_the_opening(self):
        # 解 D6：temperature=0.05 时 early corr 直接 one-hot；从高温开始应更平缓。
        observations = [
            ({"reg": 1, "hier": 3, "df": 1, "wire": 2, "port": 5}, 10),
            ({"reg": 2, "hier": 2, "df": 1, "wire": 3, "port": 5}, 20),
            ({"reg": 3, "hier": 1, "df": 1, "wire": 1, "port": 5}, 30),
        ]
        steep = self.make_learner(temperature=0.05)
        annealed = self.make_learner(
            temperature=0.05, temperature_start=2.0, temperature_anneal_episodes=100
        )
        for costs, hpwl in observations:
            steep.observe(costs, gp_hpwl=hpwl, episode=0)
            annealed.observe(costs, gp_hpwl=hpwl, episode=0)
        self.assertGreater(steep.weights[0], annealed.weights[0])

    def test_episode_none_keeps_the_static_schedule(self):
        # 不传 episode 时，两个退火开关都不能改变原来（静态）的行为
        static = self.make_learner(prior_strength=1.0)
        with_schedule = self.make_learner(
            prior_strength=1.0, prior_anneal_episodes=10,
            temperature_start=2.0, temperature_anneal_episodes=10,
        )
        costs = {"reg": 3, "hier": 1, "df": 1, "wire": 1, "port": 5}
        for hpwl in (10, 20, 30):
            static.observe(costs, gp_hpwl=hpwl)
            with_schedule.observe(costs, gp_hpwl=hpwl)
        np.testing.assert_allclose(static.weights, with_schedule.weights)

    def test_rejects_unknown_learnable_mask(self):
        with self.assertRaisesRegex(ValueError, "unknown learnable masks"):
            self.make_learner(learnable_masks=["timing"])

    def test_tied_rank_values_do_not_get_arbitrary_order(self):
        ranks = PPACorrelationWeightLearner._rank_with_ties([2, 1, 2, 3])
        np.testing.assert_allclose(ranks, [1.5, 0.0, 1.5, 3.0])

    def test_rank_penalty_is_invariant_to_metric_rescaling(self):
        # GP-HPWL (~1e8), TNS (~1e1) and WNS (~1e0) live on wildly different
        # scales. A rank-based penalty must not depend on those scales: any
        # monotonic rescaling of a single metric leaves the penalty identical.
        base = self.make_learner(
            penalty_normalization="rank", tns_weight=1.0, wns_weight=1.0
        )
        rescaled = self.make_learner(
            penalty_normalization="rank", tns_weight=1.0, wns_weight=1.0
        )
        costs = {"reg": 1, "hier": 1, "df": 1, "wire": 1, "port": 1}
        for gp, tns, wns in [(100.0, -10.0, -1.0), (300.0, -30.0, -3.0), (200.0, -20.0, -2.0)]:
            base.observe(costs, gp_hpwl=gp, tns=tns, wns=wns)
            rescaled.observe(costs, gp_hpwl=gp * 1e6, tns=tns * 100.0, wns=wns * 10.0)
        np.testing.assert_allclose(
            base._penalty_series(), rescaled._penalty_series()
        )

    def test_raw_penalty_reproduces_legacy_logsum(self):
        learner = self.make_learner(
            penalty_normalization="raw", tns_weight=1.0, wns_weight=1.0
        )
        learner.observe({"reg": 1, "hier": 1, "df": 1, "wire": 1, "port": 1},
                        gp_hpwl=2.0e8, tns=-190.0, wns=-28.0)
        expected = (
            np.log1p(2.0e8) + np.log1p(190.0) + np.log1p(28.0)
        )
        self.assertAlmostEqual(learner._penalty_series()[-1], expected)

    def test_rejects_unknown_penalty_normalization(self):
        with self.assertRaisesRegex(ValueError, "penalty_normalization"):
            self.make_learner(penalty_normalization="zscore")


if __name__ == "__main__":
    unittest.main()
