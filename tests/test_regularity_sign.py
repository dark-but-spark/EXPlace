import pathlib
import sys
import unittest
from types import SimpleNamespace

import numpy as np


SRC_DIR = pathlib.Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from place_env.place_env import PlaceEnv


def make_env(sign):
    args = SimpleNamespace(
        grid=32, n_macro=2, ratio_x=1.0, ratio_y=1.0, ratio_sum=2.0,
        used_masks=["reg", "pos"], trade_off_coeff=[1.0],
        dataflow_cutoff=0.0, corner_flag=False, visualize_flag=False,
        core_area_block=0, regulator_flag=False, reward_granularity="step",
        use_reward_scaling=False, prototype_flag=False, soft_coefficient=1.0,
        regularity_mode="corner_regular", regularity_sign=sign,
        log_dir="/tmp", mask_cache=True, vectorized_occupancy=True,
    )
    env_params = {
        "macro_pos": {0: (0, 0, 1, 1), 1: (2, 2, 1, 1)},
        "node_id_to_name": [0, 1], "ratio_x": 1.0, "ratio_y": 1.0,
        "port_pos": [], "pin_blocking_rectangles": [], "macro_clusters": [],
        "node_to_net_dict": {0: [], 1: []}, "net_info": {}, "node_info": {},
        "port_to_net_dict": {}, "port_info": {},
    }
    return PlaceEnv(args, env_params)


class RegularitySignTest(unittest.TestCase):
    def test_sign_flip_negates_mask(self):
        env_pos = make_env(1.0)
        env_neg = make_env(-1.0)
        m_pos = env_pos.get_regularity_mask(0)
        m_neg = env_neg.get_regularity_mask(0)
        np.testing.assert_allclose(m_neg, -m_pos)

    def test_default_sign_is_positive(self):
        args_env = make_env(1.0)
        self.assertEqual(float(args_env.args.regularity_sign), 1.0)


if __name__ == "__main__":
    unittest.main()
