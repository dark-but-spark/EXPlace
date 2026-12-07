import numpy as np
import torch as th
import random
import os
import sys
import time
import argparse
import warnings
from datetime import datetime
import yaml
import pdb
import pickle
import shutil
import ray
warnings.filterwarnings("ignore")
from torch.utils.tensorboard import SummaryWriter
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.dirname(os.path.abspath(__file__))  # src/ directory
DREAMPLACE_PARENT_DIR = os.path.join(ROOT_DIR, "DREAMPlace", "install")
DREAMPLACE_DIR = os.path.join(DREAMPLACE_PARENT_DIR, "dreamplace")
sys.path.extend(
    [SRC_DIR, DREAMPLACE_PARENT_DIR, DREAMPLACE_DIR]
)

from collections import namedtuple
from types import SimpleNamespace
from agent import PPOAgent
from env_utils import init_ray_envs, create_single_env
from experiments.adaptive_reward import apply_reward_opening, build_reward_weight_learner
from problem_instance import ProblemInstance
from async_evaluator import AsyncPhysicalEvaluator
from utils.log_utils import (
    save_runtime, save_best_metrics, save_eval_metrics, save_reward_weights,
    save_physical_evaluation, save_surrogate_observation,
)

CONFIG_DIR = os.path.join(ROOT_DIR, "config")

Transition = namedtuple('Transition',['state', 'action', 'reward', 'action_log_prob', 'done'])


def resolve_device(gpu, use_cuda):
    """Resolve a torch device without changing the caller's GPU environment.

    ``CUDA_VISIBLE_DEVICES`` changes physical GPU ids into logical ids.  A
    launcher may therefore pass a physical id (for example ``1``) while a
    process restricted to that GPU must use ``cuda:0``.  The old startup path
    rewrote ``CUDA_VISIBLE_DEVICES`` from the YAML default, which made an
    inherited scheduler allocation easy to accidentally override.
    """
    if not use_cuda or not th.cuda.is_available():
        return 'cpu'

    visible = os.environ.get('CUDA_VISIBLE_DEVICES')
    if visible:
        visible_ids = [item.strip() for item in visible.split(',') if item.strip()]
        if gpu is None:
            return 'cuda'
        gpu_text = str(gpu)
        if gpu_text in visible_ids:
            return f'cuda:{visible_ids.index(gpu_text)}'
        # When the caller supplies a logical id, preserve it as long as it is
        # valid in the restricted process.  This supports CUDA_VISIBLE_DEVICES
        # values such as ``0,2`` without assuming physical ids are contiguous.
        logical_id = int(gpu)
        if 0 <= logical_id < len(visible_ids):
            return f'cuda:{logical_id}'
        raise ValueError(
            f"GPU {gpu} is not available through CUDA_VISIBLE_DEVICES={visible}"
        )

    if gpu is None:
        return 'cuda'
    gpu_id = int(gpu)
    device_count = th.cuda.device_count()
    if gpu_id < 0 or gpu_id >= device_count:
        raise ValueError(f"GPU {gpu_id} requested, but PyTorch sees {device_count} CUDA device(s)")
    return f'cuda:{gpu_id}'


def print_device_diagnostics(args):
    """Print enough runtime state to distinguish logical and physical GPUs."""
    visible = os.environ.get('CUDA_VISIBLE_DEVICES', '<unset>')
    print(f'CUDA_VISIBLE_DEVICES: {visible}')
    print(f'worker_policy_device: {getattr(args, "worker_policy_device", "cpu")}')
    if args.device == 'cpu' or not th.cuda.is_available():
        print('CUDA runtime diagnostics: unavailable')
        return
    logical_index = th.device(args.device).index
    if logical_index is None:
        logical_index = th.cuda.current_device()
    try:
        th.cuda.set_device(logical_index)
        free_bytes, total_bytes = th.cuda.mem_get_info(logical_index)
        print(
            'CUDA runtime diagnostics: '
            f'logical_device={logical_index} '
            f'name={th.cuda.get_device_name(logical_index)} '
            f'free_mib={free_bytes / 2**20:.0f} '
            f'total_mib={total_bytes / 2**20:.0f}'
        )
    except Exception as error:
        print(f'CUDA runtime diagnostics unavailable: {error}')


def process_args():
    """Load config from YAML file and override with command line arguments"""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='RL Training and Inference for Macro Placement')
    parser.add_argument('--config', type=str, default='or', help='Config file name (without .yaml)')
    parser.add_argument('--benchmark', type=str, required=True, help='Design benchmark name')
    parser.add_argument('--seed', type=int, help='Random seed (overrides config)')
    parser.add_argument('--gpu', type=int, help='GPU device ID (overrides config; otherwise use inherited allocation)')
    parser.add_argument('--test', action='store_true', default=False, help='Enable test mode')
    parser.add_argument('--debug', action='store_true', default=False, help='Enable debug mode')
    parser.add_argument('--model_path', type=str, default=None, help='Path to trained model for test (e.g. best_model_ep1500.pt)')
    parser.add_argument('--visualize', action='store_true', default=False, help='Visualize step-by-step decisions during test (saves to log_dir/visulization_steps/)')
    parser.add_argument('--reward-weight-mode', choices=['fixed', 'ppa_correlation'], help='Override reward weight experiment mode')
    parser.add_argument('--reward-granularity', choices=['step', 'global'], help='Override step-wise or terminal global reward')
    parser.add_argument('--log-dir', type=str, help='Override the root directory for run outputs')
    parser.add_argument('--amp-dtype', choices=['float16', 'bfloat16'], help='AMP autocast dtype')
    # BooleanOptionalAction provides paired --foo/--no-foo switches for
    # reproducible performance ablations without editing YAML files.
    for option in (
        'compact_transition', 'worker_rollout', 'mixed_precision',
        'async_evaluation', 'mask_cache', 'vectorized_occupancy',
        'batch_device_copy', 'policy_mask_fp32',
    ):
        parser.add_argument(
            f'--{option.replace("_", "-")}',
            action=argparse.BooleanOptionalAction,
            default=None,
        )
    cmd_args = parser.parse_args()
    
    # Load config from YAML file
    config_path = os.path.join(CONFIG_DIR, f"{cmd_args.config}.yaml")
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config_dict = yaml.load(f, Loader=yaml.FullLoader)
    
    # Override config with command line arguments
    if cmd_args.seed is not None:
        config_dict['seed'] = cmd_args.seed
    if cmd_args.gpu is not None:
        config_dict['gpu'] = cmd_args.gpu
    config_dict['test'] = cmd_args.test
    config_dict['debug'] = cmd_args.debug
    config_dict['benchmark'] = cmd_args.benchmark
    config_dict['config'] = cmd_args.config
    if cmd_args.model_path is not None:
        config_dict['model_path'] = cmd_args.model_path
    if cmd_args.visualize:
        config_dict['visualize_flag'] = True
    if cmd_args.reward_weight_mode is not None:
        config_dict['reward_weight_mode'] = cmd_args.reward_weight_mode
    if cmd_args.reward_granularity is not None:
        config_dict['reward_granularity'] = cmd_args.reward_granularity
    if cmd_args.log_dir is not None:
        config_dict['log_dir'] = cmd_args.log_dir
    if cmd_args.amp_dtype is not None:
        config_dict['amp_dtype'] = cmd_args.amp_dtype
    for option in (
        'compact_transition', 'worker_rollout', 'mixed_precision',
        'async_evaluation', 'mask_cache', 'vectorized_occupancy',
        'batch_device_copy', 'policy_mask_fp32',
    ):
        value = getattr(cmd_args, option)
        if value is not None:
            config_dict[option] = value

    # New experiment options are opt-in so historical configs keep their behavior.
    config_dict.setdefault('reward_weight_mode', 'fixed')
    config_dict.setdefault('reward_granularity', 'step')
    config_dict.setdefault('evaluation_interval', 100)
    # 可选：显式的评估 episode 列表（非均匀调度）。缺省 None = 用固定间隔，行为不变。
    config_dict.setdefault('evaluation_schedule', None)
    # OpenTimer can segfault on a pathological placement; a SIGSEGV cannot be
    # caught in Python. opentimer_isolated runs the timing evaluation in a forked
    # child so the crash only invalidates that one evaluation -- but MEASURED
    # 2026-11-30: the child hangs after CUDA init, so this is experimental only.
    # Practical mitigations: use another seed, or run with async_evaluation: 1.
    # 触发式评估（QUEUE E8 的 D 臂）：只有代理指标动得够多才评，且受 min/max 间隔约束。
    config_dict.setdefault('evaluation_trigger', None)
    _trig = config_dict['evaluation_trigger']
    if _trig is not None:
        if not isinstance(_trig, dict):
            raise ValueError("evaluation_trigger must be a mapping or null")
        _rel = float(_trig.get('rel_change', 0.03))
        _min = int(_trig.get('min_gap', 200))
        _max = int(_trig.get('max_gap', 600))
        if not 0 < _rel < 1:
            raise ValueError("evaluation_trigger.rel_change must be in (0, 1)")
        if _min <= 0 or _max < _min or _max > int(config_dict['episode']):
            raise ValueError("evaluation_trigger needs 0 < min_gap <= max_gap <= episode")
        _trig['rel_change'], _trig['min_gap'], _trig['max_gap'] = _rel, _min, _max
        # 可选：surrogate 触发模式（script/fit_surrogate_coef.py 拟合的线性模型）。
        # 用预测的 gp_hpwl 代替裸 scaled_reward 判断"有没有改善"；改进方向为值下降。
        _sur = _trig.get('surrogate')
        if _sur is not None:
            if not isinstance(_sur, dict):
                raise ValueError("evaluation_trigger.surrogate must be a mapping")
            coef = [float(x) for x in _sur.get('coef', [])]
            if len(coef) != 6:
                raise ValueError(
                    "evaluation_trigger.surrogate.coef must be 6 values "
                    "[reg, hier, df, wire, port, episode_frac]"
                )
            intercept = float(_sur.get('intercept', 0.0))
            _trig['surrogate'] = {'coef': coef, 'intercept': intercept}
        config_dict['evaluation_trigger'] = _trig

    # 宏放置顺序（默认 maskplace = 历史行为；见 research/DESIGNS/macro_order.md）
    config_dict.setdefault('macro_order', 'maskplace')
    config_dict.setdefault('macro_order_cluster', True)
    config_dict.setdefault('macro_order_seed', 0)
    config_dict.setdefault('macro_order_score', [0.5, 0.5])
    config_dict.setdefault('macro_order_net_cap', 50)
    config_dict.setdefault('macro_order_damping', 0.85)
    config_dict.setdefault('macro_order_teleport', 'uniform')   # uniform | area
    config_dict.setdefault('macro_order_teleport_pow', 1.0)
    config_dict.setdefault('macro_order_file', None)

    # 步级功劳分配（research/DESIGN_credit_assignment.md）：
    # gae_lambda=None（默认）⇒ 走原 MC 回报路径，历史 run 逐字节可比；
    # 打开后 gamma 不变（global 粒度下 = global_reward_gamma），只用 lambda 控制信用视野。
    config_dict.setdefault('gae_lambda', None)
    config_dict.setdefault('adv_norm', True)
    _gae = config_dict['gae_lambda']
    if _gae is not None:
        _gae = float(_gae)
        if not 0.0 <= _gae <= 1.0:
            raise ValueError("gae_lambda must be in [0, 1] or null")
        config_dict['gae_lambda'] = _gae

    config_dict.setdefault('opentimer_isolated', False)
    config_dict.setdefault('opentimer_timeout_s', 300.0)
    if config_dict['opentimer_isolated']:
        print(
            "[WARNING] opentimer_isolated is EXPERIMENTAL: the forked child hangs "
            "after CUDA init (measured 2026-11-30) and turns every evaluation into "
            "valid=0. Use another seed or async_evaluation: 1 instead.",
            file=sys.stderr,
        )
    # Performance-oriented defaults: expensive artifacts are opt-in. Existing
    # configs that explicitly set these keys retain their historical behavior.
    config_dict.setdefault('evaluate_best_reward_with_dmp', False)
    config_dict.setdefault('visualization_interval', 0)
    config_dict.setdefault('visualize_prototype', False)
    config_dict.setdefault('mixed_precision', False)
    config_dict.setdefault('amp_dtype', 'float16')
    config_dict.setdefault('compact_transition', True)
    config_dict.setdefault('worker_rollout', True)
    config_dict.setdefault('async_evaluation', True)
    config_dict.setdefault('worker_policy_device', 'cpu')
    config_dict.setdefault('mask_cache', True)
    config_dict.setdefault('vectorized_occupancy', True)
    config_dict.setdefault('batch_device_copy', True)
    # Observation-only info channels (see state_parsing/place_env info_masks).
    config_dict.setdefault('info_masks', [])
    config_dict.setdefault('congestion_sigma', 5.0)
    _INFO_MASKS = {'congestion'}
    unknown_info = [m for m in config_dict['info_masks'] if m not in _INFO_MASKS]
    if unknown_info:
        raise NotImplementedError(
            f"info_masks {unknown_info} not implemented; supported: {sorted(_INFO_MASKS)}"
        )
    dup_info = set(config_dict['info_masks']) & set(config_dict['used_masks'])
    if dup_info:
        raise ValueError(f"info_masks {sorted(dup_info)} duplicate reward masks in used_masks")
    # Surrogate 预测混入终局奖励（默认 0 = 关，零副作用；>0 是实验臂，外层须 fixed）。
    config_dict.setdefault('reward_surrogate_mix', 0.0)
    config_dict.setdefault('reward_surrogate_coef', None)
    surr_mix = float(config_dict['reward_surrogate_mix'])
    if not 0.0 <= surr_mix <= 1.0:
        raise ValueError("reward_surrogate_mix must be in [0, 1]")
    if surr_mix > 0.0:
        coef = config_dict['reward_surrogate_coef']
        if not isinstance(coef, (list, tuple)) or len(coef) != len(config_dict['used_masks']):
            raise ValueError(
                "reward_surrogate_mix>0 requires reward_surrogate_coef with "
                f"{len(config_dict['used_masks'])} values "
                f"({len(config_dict['used_masks']) - 1} proxy coefs + 1 intercept)")
    # Keep the historical FP64 mask decoder unless an optimization config
    # explicitly opts into the CUDA-friendly FP32 boundary.
    config_dict.setdefault('policy_mask_fp32', False)
    if config_dict['amp_dtype'] not in ('float16', 'bfloat16'):
        raise ValueError("amp_dtype must be 'float16' or 'bfloat16'")
    if not config_dict.get('used_masks') or config_dict['used_masks'][-1] != 'pos':
        raise ValueError("used_masks must end with the hard position mask 'pos'")
    # Optional opening book (research/DESIGN_opening_weights.md): one scalar
    # alpha replaces the hand-written trade_off_coeff. Default None keeps every
    # existing config bit-for-bit identical.
    config_dict.setdefault('reward_opening', None)
    # df 掩码的 schema 守卫。DAS-MP 的"四类连接 + cell cluster"尚未实现；
    # 这里先只允许 single（= 现状：macro-macro dataflow_mat），其它取值直接报错，
    # 避免有人写了 df_mask_mode 却被静默忽略。接口约定见 research/DESIGN_dasmp.md。
    config_dict.setdefault('df_mask_mode', 'single')
    _DF_MASK_MODES = {'single'}
    if config_dict['df_mask_mode'] not in _DF_MASK_MODES:
        raise NotImplementedError(
            "df_mask_mode="
            f"{config_dict['df_mask_mode']!r} is not implemented; supported: "
            f"{sorted(_DF_MASK_MODES)} (see research/DESIGN_dasmp.md)"
        )
    # reg 符号翻转实验（R42：corr(reg) 在 sb7 为 -0.253）。默认 +1 = 历史行为。
    config_dict.setdefault('regularity_sign', 1.0)
    if float(config_dict['regularity_sign']) not in (1.0, -1.0):
        raise ValueError("regularity_sign must be +1.0 or -1.0")
    opening = apply_reward_opening(config_dict)
    if opening is not None:
        print(
            f"[reward_opening] alpha={opening.alpha} "
            f"hier_borrowed={opening.hier_borrowed} "
            f"trade_off_coeff={opening.as_coeff()}"
        )
    if len(config_dict.get('trade_off_coeff', [])) != len(config_dict['used_masks']) - 1:
        raise ValueError("trade_off_coeff must contain one value per non-position mask")
    if config_dict['evaluation_interval'] <= 0:
        raise ValueError("evaluation_interval must be positive")
    schedule = config_dict.get('evaluation_schedule')
    if schedule is not None:
        if not isinstance(schedule, (list, tuple)) or not schedule:
            raise ValueError("evaluation_schedule must be a non-empty list of episodes")
        episodes = [int(x) for x in schedule]
        if episodes != sorted(episodes) or len(episodes) != len(set(episodes)):
            raise ValueError("evaluation_schedule must be strictly increasing")
        if episodes[0] <= 0 or episodes[-1] > int(config_dict['episode']):
            raise ValueError(
                "evaluation_schedule entries must be in (0, episode]"
            )
        config_dict['evaluation_schedule'] = episodes
    if config_dict['reward_weight_mode'] == 'ppa_correlation' and not config_dict.get('use_dmp_for_evaluation'):
        raise ValueError("ppa_correlation requires use_dmp_for_evaluation: True")
    
    # Convert to SimpleNamespace
    args = SimpleNamespace(**config_dict)
    
    # Set runtime attributes
    args.design_name = args.benchmark
    print(f"benchmark:\t{args.design_name}")
    
    args.device = resolve_device(getattr(args, 'gpu', None), args.use_cuda)
    if args.device == 'cpu':
        args.use_cuda = False
    print(f'using device: {args.device}')
    print_device_diagnostics(args)
    
    args.unique_token = f"seed_{args.seed}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
    assert args.grid % 32 == 0, 'grid should be a multiple of 32'
    
    return args, config_path

def seed_torch(seed):
    random.seed(seed)
    np.random.seed(seed)
    os.environ['PYTHONHASHSEED'] = str(seed)
    th.manual_seed(seed)
    th.cuda.manual_seed(seed)
    th.manual_seed(seed)
    th.backends.cudnn.deterministic = True
    th.backends.cudnn.benchmark = False

def main(args, config_path):
    args.i_episode = 0
    seed_torch(args.seed)

    # Log files
    log_name = "rl_logs"
    log_dir = os.path.join(args.log_dir, log_name, "{}".format(args.design_name)) 
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    args.log_dir = os.path.join(log_dir, f"{timestamp}")
    args.model_dir = os.path.join(args.log_dir, "model")
    args.placement_dir = os.path.join(args.log_dir, "placement")
    args.visualization_dir = os.path.join(args.log_dir, "visualization")
    if not args.debug:
        os.makedirs(args.log_dir, exist_ok=True)
        # Save config file
        shutil.copy(config_path, args.log_dir)
        with open(os.path.join(args.log_dir, 'resolved_config.yaml'), 'w') as f:
            yaml.safe_dump(vars(args), f, sort_keys=True)
        os.makedirs(args.model_dir, exist_ok=True)
        os.makedirs(args.placement_dir, exist_ok=True)
        os.makedirs(args.visualization_dir, exist_ok=True)

    # Initialize TensorBoard writer
    writer = SummaryWriter(log_dir=args.log_dir)

    # Loading PlaceDB/NonLinearPlace is expensive and unnecessary for pure RL
    # experiments backed by cached environment data.
    needs_physical_evaluation = (
        args.use_dmp_for_evaluation or args.evaluate_best_reward_with_dmp
    )
    test_problem = (
        ProblemInstance(args, args.design_name, init=False)
        if needs_physical_evaluation
        else None
    )
    # Debug mode
    if args.debug:
        env = create_single_env(args, test_problem)
        agent = PPOAgent(args=args)
        run_single_env(env, agent, args, reward_scaling_flag=True)
        run_single_env(env, agent, args, reward_scaling_flag=False)
        pdb.set_trace()

    # Initialize ray environments - each worker creates its own environment
    print(f"Initializing Ray environments, number of processes: {args.rollout_batch_size}")
    ray_envs = init_ray_envs(args, args.rollout_batch_size, test_problem)
    test_env = create_single_env(args, test_problem)

    # Initialize environment and agent
    agent = PPOAgent(args=args)
    if getattr(args, 'compact_transition', False):
        agent.set_state_rebuilder(test_env.rebuild_state)
    agent.train()
    seed_torch(args.seed)
    reward_weight_learner = build_reward_weight_learner(args)
    reward_weights_path = os.path.join(args.log_dir, 'reward_weights.csv')
    if reward_weight_learner is not None and not args.debug:
        save_reward_weights(
            reward_weights_path,
            episode=0,
            weights=reward_weight_learner.weight_dict,
        )

    # Reward scaling
    if args.use_reward_scaling:
        _, _ = run(
            ray_envs,
            agent,
            args,
            reward_scaling_flag=True,
            store_transitions=False,
        )

    # Visualize prototype
    if args.visualize_prototype:
        ray.get(ray_envs[0].visualize_prototype.remote())

    # Training loop
    num_batches = args.episode // args.rollout_batch_size
    t_0 = time.time()
    best_reward = float('-inf')
    best_reward_info = None
    episode_counter = 0
    best_tns = float('-inf')
    best_gp_hpwl = float('inf')  # lower is better
    best_metrics_path = os.path.join(args.log_dir, 'best_metrics.csv')
    runtime_path = os.path.join(args.log_dir, 'runtime.csv')
    async_evaluator = (
        AsyncPhysicalEvaluator.remote(args, args.design_name)
        if args.use_dmp_for_evaluation and getattr(args, 'async_evaluation', True)
        else None
    )
    pending_eval = None
    pending_context = None
    last_metrics = (0.0, 0.0, 0.0)
    # 触发式评估的状态：上次评估的 episode 与当时的代理指标
    trigger_state = {'episode': 0, 'proxy': None}

    def trigger_proxy(reward_info):
        """The signal the evaluation trigger watches.

        Default: raw scaled_reward. With evaluation_trigger.surrogate set:
        the linear surrogate's predicted gp_hpwl from the current proxy costs
        and episode fraction (lower = better).
        """
        trig = getattr(args, 'evaluation_trigger', None) or {}
        sur = trig.get('surrogate') if isinstance(trig, dict) else None
        if sur:
            feats = [float(reward_info.get(k, 0.0)) for k in ('reg', 'hier', 'df', 'wire', 'port')]
            feats.append(episode_counter / max(int(args.episode), 1))
            return float(sur['intercept'] + sum(c * f for c, f in zip(sur['coef'], feats)))
        return float(reward_info.get('scaled_reward', 0.0))

    def update_reward_weights(trajectory, metrics, eval_episode):
        """Observe the evaluated placement in both sync and async modes."""
        if reward_weight_learner is None:
            return
        gp_hpwl, tns, wns = metrics
        weight_update = reward_weight_learner.observe(
            trajectory, gp_hpwl=gp_hpwl, tns=tns, wns=wns, episode=eval_episode
        )
        new_weights = [weight_update.weights[name] for name in args.used_masks[:-1]]
        sync_reward_weights(args, agent, test_env, ray_envs, new_weights)
        if not args.debug:
            save_reward_weights(
                reward_weights_path, episode=eval_episode,
                weights=weight_update.weights,
                ppa_penalty=weight_update.ppa_penalty,
                correlations=weight_update.correlations,
                updated=weight_update.updated,
            )
        for name, value in weight_update.weights.items():
            writer.add_scalar(f'reward_weight/{name}', value, eval_episode)
        print(f"Adaptive reward weights: {weight_update.weights}")

    def restart_async_evaluator(reason):
        """A dead Ray actor cannot be reused; build a fresh one."""
        nonlocal async_evaluator
        print(f"[evaluator] worker died ({reason}); restarting a fresh actor",
              file=sys.stderr)
        try:
            if async_evaluator is not None:
                ray.kill(async_evaluator, no_restart=True)
        except Exception:
            pass
        async_evaluator = AsyncPhysicalEvaluator.remote(args, args.design_name)

    def _is_worker_crash(error):
        text = f"{type(error).__name__}: {error}"
        return any(key in text for key in
                   ("RayActorError", "WorkerCrashed", "worker died", "RaySystemError"))

    def async_get(future, what="evaluate"):
        """ray.get that survives an evaluator crash.

        Returns (ok, value). A crashed actor (e.g. OpenTimer segfault) is logged,
        the actor is restarted, and ok=False so the caller can record the
        evaluation as invalid instead of killing the whole run.
        """
        try:
            return True, ray.get(future)
        except Exception as error:                      # noqa: BLE001
            if _is_worker_crash(error):
                restart_async_evaluator(f"{what}: {str(error)[:200]}")
                return False, None
            raise

    def consume_async_eval(block=False):
        nonlocal pending_eval, pending_context, last_metrics, best_tns, best_gp_hpwl
        if pending_eval is None:
            return False
        ready, _ = ray.wait(
            [pending_eval], timeout=None if block else 0
        )
        if not ready:
            return False
        ok, result = async_get(ready[0], what="evaluate")
        context = pending_context
        pending_eval = None
        pending_context = None
        if not ok:
            # The evaluator process died (e.g. OpenTimer segfault). Keep training:
            # record the evaluation as invalid and re-queue nothing.
            episode = context.get('episode')
            if (episode is not None and not args.debug
                    and context.get('kind') == 'periodic'):
                save_physical_evaluation(
                    os.path.join(args.log_dir, 'physical_evaluations.csv'),
                    episode, 'periodic', *last_metrics,
                    valid=False, failure_reason='evaluator_worker_crashed',
                )
            print(f"Physical evaluation dropped at episode {episode}: "
                  f"evaluator worker crashed", file=sys.stderr)
            return True
        gp_hpwl, tns, wns = result['metrics']
        eval_episode = result['episode']
        valid = bool(result.get('valid', True))
        failure_reason = result.get('failure_reason', '')
        if not args.debug and context.get('kind') == 'periodic':
            save_physical_evaluation(
                os.path.join(args.log_dir, 'physical_evaluations.csv'),
                eval_episode, 'periodic', gp_hpwl, tns, wns,
                valid=valid, failure_reason=failure_reason,
            )
        if not valid:
            print(
                f"Physical evaluation rejected at episode {eval_episode}: "
                f"{failure_reason or 'invalid placement'}"
            )
            return True
        last_metrics = (gp_hpwl, tns, wns)
        trajectory = context['trajectory']
        if context.get('kind') == 'best_reward':
            async_get(async_evaluator.save_placement.remote(os.path.join(args.placement_dir, 'best_reward.def')), what="save_placement")
            async_get(async_evaluator.plot.remote(gp_hpwl, os.path.join(args.visualization_dir, 'best_reward.png')), what="plot")
            return True
        if args.use_timer_for_evaluation and tns > best_tns:
            best_tns = tns
            th.save(trajectory['macro_pos'], os.path.join(args.placement_dir, 'best_tns_macro_pos.pt'))
            async_get(async_evaluator.save_placement.remote(os.path.join(args.placement_dir, 'best_tns.def')), what="save_placement")
            async_get(async_evaluator.plot.remote(gp_hpwl, os.path.join(args.visualization_dir, 'best_tns.png')), what="plot")
            agent.save_model(episode=eval_episode, path=args.model_dir, filename='best_tns_model.pt')
            save_best_metrics(best_metrics_path, eval_episode, 'tns', tns, gp_hpwl, wns,
                              context['reward_info'], context['actor_loss'], context['critic_loss'])
            print(f"Best TNS updated - TNS: {tns}, WNS: {wns}, GP-HPWL: {gp_hpwl}")
        if gp_hpwl < best_gp_hpwl:
            best_gp_hpwl = gp_hpwl
            th.save(trajectory['macro_pos'], os.path.join(args.placement_dir, 'best_gp_hpwl_macro_pos.pt'))
            async_get(async_evaluator.save_placement.remote(os.path.join(args.placement_dir, 'best_gp_hpwl.def')), what="save_placement")
            async_get(async_evaluator.plot.remote(gp_hpwl, os.path.join(args.visualization_dir, 'best_gp_hpwl.png')), what="plot")
            agent.save_model(episode=eval_episode, path=args.model_dir, filename='best_gp_hpwl_model.pt')
            save_best_metrics(best_metrics_path, eval_episode, 'gp_hpwl', tns, gp_hpwl, wns,
                              context['reward_info'], context['actor_loss'], context['critic_loss'])
            print(f"Best GP-HPWL updated - GP-HPWL: {gp_hpwl}, TNS: {tns}, WNS: {wns}")
        agent.train()
        update_reward_weights(trajectory, last_metrics, eval_episode)
        return True

    for batch_idx in range(1, num_batches + 1):
        episode_counter += args.rollout_batch_size
        t_start = time.time()
        reward_info, _ = run(ray_envs, agent, args)
        t_rollout = time.time() - t_start
        t_update_start = time.time()
        _, actor_loss, critic_loss = agent.update(episode=episode_counter)
        t_train = time.time() - t_update_start

        # Record runtime every 10 episodes
        if episode_counter % 10 == 0 and not args.debug:
            save_runtime(runtime_path, episode_counter, t_rollout, t_train)

        # Consume at most one completed physical evaluation without blocking.
        consume_async_eval()
        gp_hpwl, tns, wns = last_metrics
        eval_schedule = getattr(args, 'evaluation_schedule', None)
        trigger = getattr(args, 'evaluation_trigger', None)
        if trigger:
            # 触发式：代理指标相对上次评估变化超过 rel_change 才评；
            # 两次评估至少隔 min_gap、最长隔 max_gap。
            # surrogate 模式下信号是预测 gp_hpwl（越低越好），
            # 只有"改善幅度 ≥ rel_change"才触发，恶化不触发（等 max_gap）。
            _proxy = trigger_proxy(reward_info)
            _gap = episode_counter - trigger_state['episode']
            if trigger_state['proxy'] is None:
                eval_due = True
            elif _gap >= trigger['max_gap']:
                eval_due = True
            elif _gap < trigger['min_gap']:
                eval_due = False
            elif trigger.get('surrogate'):
                _denom = max(abs(trigger_state['proxy']), 1e-8)
                eval_due = (trigger_state['proxy'] - _proxy) / _denom >= trigger['rel_change']
            else:
                _denom = max(abs(trigger_state['proxy']), 1e-8)
                eval_due = abs(_proxy - trigger_state['proxy']) / _denom >= trigger['rel_change']
        elif eval_schedule:
            eval_due = episode_counter in eval_schedule
        else:
            eval_due = episode_counter % args.evaluation_interval == 0
        if eval_due and args.use_dmp_for_evaluation:
            if async_evaluator is not None:
                if pending_eval is None:
                    trajectory = inference(args, model_path=None, agent=agent, test_env=test_env)
                    pending_context = {
                        'trajectory': trajectory,
                        'reward_info': reward_info,
                        'actor_loss': actor_loss,
                        'critic_loss': critic_loss,
                        'kind': 'periodic',
                        'episode': episode_counter,
                    }
                    pending_eval = async_evaluator.evaluate.remote(
                        episode_counter, trajectory['macro_pos']
                    )
                    if trigger:
                        trigger_state['episode'] = episode_counter
                        trigger_state['proxy'] = trigger_proxy(reward_info)
                    print(f"Submitted asynchronous physical evaluation for episode {episode_counter}")
                else:
                    print("Physical evaluation pending; skipping stale submission")
            else:
                trajectory = inference(args, model_path=None, agent=agent, test_env=test_env)
                if trigger:
                    trigger_state['episode'] = episode_counter
                    trigger_state['proxy'] = trigger_proxy(reward_info)
                gp_hpwl, tns, wns = test_problem.evaluate(trajectory['macro_pos'])
                valid_value = getattr(test_problem, 'last_evaluation_valid', True)
                valid = valid_value if isinstance(valid_value, bool) else True
                reason_value = getattr(test_problem, 'last_evaluation_failure', '')
                failure_reason = reason_value if isinstance(reason_value, str) else ''
                if not args.debug:
                    save_physical_evaluation(
                        os.path.join(args.log_dir, 'physical_evaluations.csv'),
                        episode_counter, 'periodic', gp_hpwl, tns, wns,
                        valid=valid, failure_reason=failure_reason,
                    )
                if not valid:
                    print(
                        f"Physical evaluation rejected at episode {episode_counter}: "
                        f"{failure_reason or 'invalid placement'}"
                    )
                    gp_hpwl, tns, wns = last_metrics
                else:
                    last_metrics = (gp_hpwl, tns, wns)
                    if not args.debug:
                        save_surrogate_observation(
                            os.path.join(args.log_dir, 'surrogate_observations.csv'),
                            episode_counter, trajectory, gp_hpwl, tns, wns,
                        )
                if valid and args.use_timer_for_evaluation and tns > best_tns:
                    best_tns = tns
                    th.save(trajectory['macro_pos'], os.path.join(args.placement_dir, 'best_tns_macro_pos.pt'))
                    test_problem.save_placement(os.path.join(args.placement_dir, 'best_tns.def'))
                    test_problem.plot(gp_hpwl, os.path.join(args.visualization_dir, 'best_tns.png'))
                    agent.save_model(episode=episode_counter, path=args.model_dir, filename='best_tns_model.pt')
                if valid and gp_hpwl < best_gp_hpwl:
                    best_gp_hpwl = gp_hpwl
                    th.save(trajectory['macro_pos'], os.path.join(args.placement_dir, 'best_gp_hpwl_macro_pos.pt'))
                    test_problem.save_placement(os.path.join(args.placement_dir, 'best_gp_hpwl.def'))
                    test_problem.plot(gp_hpwl, os.path.join(args.visualization_dir, 'best_gp_hpwl.png'))
                    agent.save_model(episode=episode_counter, path=args.model_dir, filename='best_gp_hpwl_model.pt')
                agent.train()
                if valid:
                    update_reward_weights(trajectory, last_metrics, episode_counter)

        if not args.debug:
            save_eval_metrics(
                path=os.path.join(args.log_dir, 'eval_metrics.csv'),
                writer=writer,
                episode=episode_counter,
                hpwl=reward_info.get('wire', 0),
                hierarchy_cost=reward_info.get('hier', 0),
                regularity=reward_info.get('reg', 0),
                displacement_cost=reward_info.get('displacement', 0),
                port_cost=reward_info.get('port', 0),
                df_cost=reward_info.get('df', 0),
                scaled_reward=reward_info.get('scaled_reward', 0),
                tns=tns,
                wns=wns,
                gp_hpwl=gp_hpwl,
                actor_loss=actor_loss,
                critic_loss=critic_loss,
            )

        # Switch to corner at late stage
        if not args.corner_flag and episode_counter + args.late_stage_episode >= args.episode:
            args.corner_flag = True
            print(f"Switch to corner at late stage")

        # Keep the best total_reward info across all batches
        current_reward = reward_info.get('scaled_reward', float('-inf'))
        if current_reward > best_reward:
            best_reward = current_reward
            best_reward_info = reward_info.copy()
            if (
                (macro_pos := reward_info.get('macro_pos'))
                and not args.debug
                and args.evaluate_best_reward_with_dmp
            ):
                if async_evaluator is not None and pending_eval is None:
                    pending_context = {
                        'trajectory': reward_info.copy(),
                        'reward_info': reward_info,
                        'actor_loss': actor_loss,
                        'critic_loss': critic_loss,
                        'kind': 'best_reward',
                        'episode': episode_counter,
                    }
                    pending_eval = async_evaluator.evaluate.remote(episode_counter, macro_pos)
                elif async_evaluator is None:
                    gp_hpwl, _, _ = test_problem.evaluate(macro_pos)
                    if getattr(test_problem, 'last_evaluation_valid', True):
                        test_problem.save_placement(os.path.join(args.placement_dir, 'best_reward.def'))
                        test_problem.plot(gp_hpwl, os.path.join(args.visualization_dir, 'best_reward.png'))

        # Current time step model checkpoint (single file, overwrite each batch)
        if not args.debug:
            agent.save_model(episode=episode_counter, path=args.model_dir, filename='current_model.pt')
        # Visualize placement for the best env in this batch -> save to visualization dir (via args.visualization_dir in env)
        if (
            args.visualization_interval > 0
            and episode_counter % args.visualization_interval == 0
        ):
            ray.get(ray_envs[reward_info['batch_best_idx']].visualize_placement.remote(episode_counter))

        # Print best episode info
        best_info_no_macro = best_reward_info.copy()
        if 'macro_pos' in best_info_no_macro:
            del best_info_no_macro['macro_pos']
        print(
            f"Batch {batch_idx}/{num_batches} (Episode {episode_counter}) - "
            f"Time: {time.time() - t_start:.2f}s "
            f"(rollout: {t_rollout:.2f}s, PPO: {t_train:.2f}s)"
        )
        print(f"Best scaled_reward: {best_reward}")
        print(f"Best episode info: {best_info_no_macro}")

    if async_evaluator is not None:
        if pending_eval is not None:
            consume_async_eval(block=True)
        ray.kill(async_evaluator)
    # Total runtime
    print(f"Training completed. Time: {time.time() - t_0:.2f}s")
    writer.close()  # Close TensorBoard writer
    
    # Clean up Ray resources
    ray.shutdown()
    return


def sync_reward_weights(args, agent, test_env, ray_envs, weights):
    """Apply an outer-loop weight update between complete rollouts."""
    args.trade_off_coeff = list(weights)
    agent.set_reward_weights(weights)
    test_env.set_reward_weights(weights)
    ray.get([env.set_reward_weights.remote(weights) for env in ray_envs])

def run(ray_envs, agent, args, reward_scaling_flag=False, store_transitions=True):
    """
    Run one episode in parallel environments, return the reward_info with the best total_reward among all envs.
    Returns:
        reward_info: dict, info for this episode (best total_reward among all envs), with 'batch_best_idx' field
    """
    if getattr(args, 'worker_rollout', False):
        return run_worker_rollouts(
            ray_envs, agent, args,
            reward_scaling_flag=reward_scaling_flag,
            store_transitions=store_transitions,
        )
    # Reset all environments in parallel
    visualize_flag = getattr(args, 'visualize_flag', False)
    if getattr(args, 'compact_transition', False):
        reset_results = ray.get([
            env.reset_compact.remote(reward_scaling_flag, args.corner_flag, visualize_flag)
            for env in ray_envs
        ])
        states, snapshots = zip(*reset_results)
        states, snapshots = list(states), list(snapshots)
    else:
        states = ray.get([env.reset.remote(reward_scaling_flag, args.corner_flag, visualize_flag) for env in ray_envs])
        snapshots = [None] * args.rollout_batch_size
    dones = False
    episode_infos = [None] * args.rollout_batch_size
    episode_rewards = [float('-inf')] * args.rollout_batch_size
    
    # Collect transitions only for training rollouts. Scaling warm-up needs
    # actions and costs but not multi-megabyte state copies.
    env_transitions = (
        [[] for _ in range(args.rollout_batch_size)]
        if store_transitions
        else None
    )
    
    while not dones:
        # Batch states for agent
        batch_state = np.concatenate(states, axis=0)
        # Agent selects actions
        actions, action_log_probs = agent.select_action(batch_state)
        # Step all environments in parallel
        if getattr(args, 'compact_transition', False):
            results = ray.get([env.step_compact.remote(a) for env, a in zip(ray_envs, actions)])
            next_states, rewards, dones_list, infos, next_snapshots = zip(*results)
            next_snapshots = list(next_snapshots)
        else:
            results = ray.get([env.step.remote(a) for env, a in zip(ray_envs, actions)])
            next_states, rewards, dones_list, infos = zip(*results)
            next_snapshots = [None] * args.rollout_batch_size
        
        # Collect transitions for each environment (don't store yet)
        for idx in range(args.rollout_batch_size):
            if store_transitions:
                trans = Transition(
                    # Compact transitions use snapshots and are rebuilt by PPO.
                    # The non-compact branch is the historical baseline and
                    # must retain its original FP32 transition representation.
                    state=snapshots[idx] if getattr(args, 'compact_transition', False)
                    else np.asarray(states[idx], dtype=np.float32).copy(),
                    action=actions[idx],
                    reward=th.tensor(rewards[idx]) / 200.0,
                    action_log_prob=action_log_probs[idx],
                    done=dones_list[idx],
                )
                env_transitions[idx].append(trans)
            
            if dones_list[idx]:
                episode_infos[idx] = infos[idx]
                episode_rewards[idx] = infos[idx].get('scaled_reward', float('-inf'))
        
        states = next_states
        snapshots = next_snapshots
        dones = dones_list[0]
    
    # Scaling warm-up episodes calibrate min/max only and must not displace the
    # first real training batch in the fixed-capacity PPO buffer.
    if store_transitions:
        for env_idx in range(args.rollout_batch_size):
            for trans in env_transitions[env_idx]:
                agent.store_transition(trans)
    
    # Find the best reward_info in this batch
    best_idx = int(np.argmax(episode_rewards))
    best_reward_info = episode_infos[best_idx]
    if best_reward_info is not None:
        best_reward_info = best_reward_info.copy()
        best_reward_info['batch_best_idx'] = best_idx
    return best_reward_info, episode_infos


def run_worker_rollouts(ray_envs, agent, args, reward_scaling_flag=False,
                        store_transitions=True):
    """Run complete policy-controlled episodes inside Ray workers.

    The driver transfers actor weights once per worker and receives one compact
    rollout object, eliminating per-step Ray observation traffic.
    """
    actor_state = {
        name: value.detach().cpu()
        for name, value in agent.actor.state_dict().items()
    }
    requests = [
        env.rollout.remote(
            actor_state,
            list(args.trade_off_coeff),
            reward_scaling_flag,
            args.corner_flag,
            False,
            getattr(args, 'compact_transition', True),
        )
        for env in ray_envs
    ]
    results = ray.get(requests)
    episode_infos = [info for _, info in results]
    episode_rewards = [info.get('scaled_reward', float('-inf')) for info in episode_infos]
    if store_transitions:
        for rollout, _ in results:
            for state, action, reward, log_prob, done in rollout:
                agent.store_transition(Transition(
                    # Keep the baseline worker protocol in FP32.  Only the
                    # compact protocol stores a reduced snapshot object.
                    state=state,
                    action=action,
                    reward=th.tensor(reward) / 200.0,
                    action_log_prob=log_prob,
                    done=done,
                ))
    best_idx = int(np.argmax(episode_rewards))
    best_reward_info = episode_infos[best_idx].copy()
    best_reward_info['batch_best_idx'] = best_idx
    return best_reward_info, episode_infos

def run_single_env(env, agent, args, reward_scaling_flag=False):
    """
    Run one episode in a single environment, return the reward_info with the best total_reward.
    """
    visualize_flag = getattr(args, 'visualize_flag', False)
    state = env.reset(reward_scaling_flag=reward_scaling_flag, visualize_flag=visualize_flag)
    done = False
    while not done:
        state = np.concatenate([state], axis=0)
        action, _ = agent.select_action(state)
        next_state, reward, done, info = env.step(action[0])
        state = next_state
        done = done or info.get('done', False)
    return info


def inference(args, model_path=None, agent=None, test_env=None):
    """
    Load trained model and perform inference
    
    Args:
        args: Configuration parameters
        model_path (str): Model file path, usually 'best_model.pt'
        agent: Optional pre-initialized agent
        test_env: Optional pre-initialized environment
    
    Returns:
        dict: Information of the inference result, including reward, macro_pos, etc.
    """
    if model_path is not None:
        print(f"Starting model test: {model_path}")
        args.log_dir = os.path.dirname(model_path)
        # Initialize agent and load model
        agent = PPOAgent(args=args, inference_only=True)
        agent.load_model(model_path)
        test_problem = ProblemInstance(args, args.benchmark, init=False)
    else:
        test_problem = None

    agent.eval()  # Set to evaluation mode

    if test_env is None:
        # Create single environment
        env = create_single_env(args, test_problem)
    else:
        env = test_env
        args.use_reward_scaling = False

    # Run single inference
    reward_info = run_single_env(env, agent, args)
    
    if reward_info is not None:
        current_reward = reward_info.get('scaled_reward', 0)
        print(f"Inference reward: {current_reward:.4f}")
        
        if model_path is not None and test_problem is not None:
            gp_hpwl, tns, wns = test_problem.evaluate(reward_info['macro_pos'])
            if getattr(test_problem, 'last_evaluation_valid', True):
                test_problem.save_placement(os.path.join(args.log_dir, 'test_dmp.def'))
                test_problem.plot(gp_hpwl, os.path.join(args.log_dir, 'test_dmp.png'))
                print(f"Timing results - GP_HPWL: {gp_hpwl}, TNS: {tns}, WNS: {wns}")
                # log timing results only for a valid physical placement.
                log_file = "rl_logs/test_results.csv"
                with open(log_file, 'a') as f:
                    f.write(f"{args.benchmark}, {gp_hpwl}, {tns}, {wns}\n")
            else:
                print(
                    "Test physical evaluation rejected: "
                    f"{getattr(test_problem, 'last_evaluation_failure', 'invalid placement')}"
                )
        
        env.visualize_placement(10000, test_mode=True)
    
    args.use_reward_scaling = True
    return reward_info

if __name__ == '__main__':
    args, config_path = process_args()
    args.model_path = getattr(args, 'model_path', None)
    # Check if there are test parameters
    if args.test:
        if args.model_path is None or not os.path.isfile(args.model_path):
            print("Test mode requires a valid --model_path (e.g. rl_logs/superblue3/<run>/model/best_model_ep1500.pt)")
            sys.exit(1)
        print(f"Test parameters:")
        print(f"  Model path: {args.model_path}")
        print(f"  Design name: {args.benchmark}")
        if getattr(args, 'visualize_flag', False):
            print(f"  Step visualization: enabled -> log_dir/visulization_steps/step_*.jpg")
        result = inference(args=args, model_path=args.model_path)
    else:
        # Normal training mode
        main(args, config_path)
    
