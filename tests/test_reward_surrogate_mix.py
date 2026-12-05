import pathlib
import sys
import unittest
from types import SimpleNamespace

import numpy as np


SRC_DIR = pathlib.Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from place_env.place_env import PlaceEnv


def make_env(mix=0.0, coef=None):
    args = SimpleNamespace(
        grid=32,
        n_macro=2,
        ratio_x=1.0,
        ratio_y=1.0,
        ratio_sum=2.0,
        used_masks=["displacement", "pos"],
        trade_off_coeff=[1.0],
        dataflow_cutoff=0.0,
        corner_flag=False,
        visualize_flag=False,
        core_area_block=0,
        regulator_flag=False,
        reward_granularity="global",
        use_reward_scaling=False,
        prototype_flag=False,
        soft_coefficient=1.0,
        regularity_mode="corner_regular",
        log_dir="/tmp",
        mask_cache=True,
        vectorized_occupancy=True,
        reward_surrogate_mix=mix,
        reward_surrogate_coef=coef,
    )
    env_params = {
        "macro_pos": {0: (0, 0, 1, 1), 1: (2, 2, 1, 1)},
        "node_id_to_name": [0, 1],
        "ratio_x": 1.0,
        "ratio_y": 1.0,
        "port_pos": [],
        "pin_blocking_rectangles": [],
        "macro_clusters": [],
        "node_to_net_dict": {0: [], 1: []},
        "net_info": {},
        "node_info": {},
        "port_to_net_dict": {},
        "port_info": {},
    }
    return PlaceEnv(args, env_params)


def run_episode(env, actions):
    env.reset()
    rewards = []
    done = False
    for action in actions:
        _, reward, done, _ = env.step(action)
        rewards.append(reward)
    assert done
    return rewards[-1]


class RewardSurrogateMixTest(unittest.TestCase):
    ACTIONS = [10 * 32 + 10, 20 * 32 + 20]

    def test_beta_zero_is_side_effect_free(self):
        env_a = make_env(mix=0.0)
        env_b = make_env(mix=0.0, coef=[1.0, 5.0])
        ra = run_episode(env_a, self.ACTIONS)
        rb = run_episode(env_b, self.ACTIONS)
        self.assertAlmostEqual(ra, rb, places=12)

    def test_mix_requires_coef(self):
        env = make_env(mix=0.3, coef=None)
        with self.assertRaises(ValueError):
            run_episode(env, self.ACTIONS)

    def test_mix_changes_terminal_reward_only_when_beta_positive(self):
        base = run_episode(make_env(mix=0.0), self.ACTIONS)
        mixed = run_episode(make_env(mix=0.5, coef=[1.0, 0.0]), self.ACTIONS)
        self.assertIsInstance(mixed, float)
        self.assertNotAlmostEqual(base, mixed, places=9)

    def test_beta_one_uses_only_surrogate_rank(self):
        # β=1：reward = −norm(pred)。第一个 episode 的 pred_norm 必为 0（min=max）。
        env = make_env(mix=1.0, coef=[1.0, 0.0])
        r1 = run_episode(env, self.ACTIONS)
        self.assertAlmostEqual(r1, 0.0, places=12)


if __name__ == "__main__":
    unittest.main()
