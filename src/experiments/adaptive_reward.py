"""PPA-guided reward-weight adaptation for EXPlace experiments.

This module deliberately has no dependency on the placement environment or
PyTorch so the outer-loop optimizer can be tested in isolation.
"""

from dataclasses import dataclass

import numpy as np

# Opening-book constants. The order of the learnable masks is fixed by
# ``used_masks`` (minus the hard ``pos`` mask): [reg, hier, df, wire, port].
OPENING_MASK_ORDER = ("reg", "hier", "df", "wire", "port")
_OPENING_ROUND_DP = 6
_OPENING_EPS = 1e-12


@dataclass(frozen=True)
class OpeningWeights:
    """Resolved opening reward weights for one ``alpha``.

    ``alpha`` is the only knob: it expresses trust in the df-heavy direction.
    ``alpha = 0`` reproduces the reg-heavy original method and ``alpha = 1``
    reproduces the E10 grid winner (df=.50, reg=.10). Intermediate values are
    *not* a verified dose-response curve (see research/DESIGN_opening_weights.md
    and LEDGER R21/R25), so the default and only validated setting is 1.0.

    ``hier_borrowed`` records how much was moved out of ``hier`` to satisfy
    ``reg_floor``; it is 0.0 when nothing moved, and the move is never silent.
    """

    reg: float
    hier: float
    df: float
    wire: float
    port: float
    alpha: float
    hier_borrowed: float

    def as_coeff(self):
        """Return ``[reg, hier, df, wire, port]`` with ``sum == 1.0``."""
        return [self.reg, self.hier, self.df, self.wire, self.port]

    def as_dict(self):
        return dict(zip(OPENING_MASK_ORDER, self.as_coeff()))


OPENING_PATHS = ("df", "uniform")


def uniform_coefficients(port=0.05):
    """Unbiased anchor: equal mass on the four learnable masks.

    This is the scientific control used in the write-ups
    ``[0.2375, 0.2375, 0.2375, 0.2375, 0.05]``: it carries no prior about which
    proxy matters.
    """
    port = float(port)
    if not 0.0 < port < 1.0:
        raise ValueError(f"port must be in (0, 1), got {port!r}")
    each = round((1.0 - port) / 4.0, _OPENING_ROUND_DP)
    values = [each, each, each, each, port]
    residual = 1.0 - sum(values)
    if abs(residual) > _OPENING_EPS:
        values[0] = round(values[0] + residual, _OPENING_ROUND_DP)
    return values


def _finalize_opening(raw_values, alpha, hier_borrowed, min_weight, reg_floor):
    """Round to 6 dp, absorb the rounding residual, and validate the simplex."""
    reg, hier, df, wire, port = [float(v) for v in raw_values]
    values = [round(v, _OPENING_ROUND_DP) for v in (reg, hier, df, wire, port)]
    residual = 1.0 - sum(values)
    if abs(residual) > _OPENING_EPS:
        floors = (max(min_weight, reg_floor), min_weight, min_weight, min_weight)
        for idx in sorted(range(4), key=lambda i: values[i], reverse=True):
            if values[idx] + residual >= floors[idx] - _OPENING_EPS:
                values[idx] += residual
                break
        else:
            raise ValueError(
                "could not absorb the rounding residual without violating a "
                f"weight floor; values={values!r}, residual={residual!r}"
            )

    total = sum(values)
    if abs(total - 1.0) > _OPENING_EPS:
        raise ValueError(
            f"opening weights must sum to 1.0, got {total!r} from {values!r}")
    for name, value in zip(OPENING_MASK_ORDER[:4], values[:4]):
        if value < min_weight - _OPENING_EPS:
            raise ValueError(
                f"{name} weight {value!r} is below min_weight {min_weight!r}")
    if values[0] < reg_floor - _OPENING_EPS:
        raise ValueError(f"reg weight {values[0]!r} is below reg_floor {reg_floor!r}")

    return OpeningWeights(
        reg=values[0], hier=values[1], df=values[2], wire=values[3], port=values[4],
        alpha=float(alpha),
        hier_borrowed=round(max(0.0, float(hier_borrowed)), _OPENING_ROUND_DP),
    )


def opening_weights(
    alpha,
    *,
    path="df",
    hier=0.20,
    wire=0.15,
    port=0.05,
    df_lo=0.20,
    df_hi=0.50,
    reg_floor=0.10,
    min_weight=0.02,
):
    """Map one scalar ``alpha`` in [0, 1] onto the five reward coefficients.

    Two parameterizations ("paths") are implemented; both are affine in
    ``alpha`` on the weight simplex, so ``sum(coeff) == 1.0`` for every value.

    ``path="df"`` (default, the original calibration)
        ``df`` walks from ``df_lo`` to ``df_hi``, ``reg`` is the residual:
        ``alpha=0`` -> ``[0.40, 0.20, 0.20, 0.15, 0.05]`` (reg-heavy),
        ``alpha=1`` -> ``[0.10, 0.20, 0.50, 0.15, 0.05]`` (E10 grid winner).

    ``path="uniform"`` (scientific control)
        Interpolates from the **unbiased uniform anchor**
        ``[0.2375, 0.2375, 0.2375, 0.2375, 0.05]`` (``alpha=0``) to the same
        champion (``alpha=1``). Use this when the comparison is "how much is a
        *direction* worth", because a uniform opening carries no prior.

    ``hier``/``wire``/``port`` are held fixed on the ``df`` path; if the residual
    would push ``reg`` below ``reg_floor`` the shortfall is taken from ``hier``
    and reported in ``hier_borrowed`` (never silently). A combination that would
    take ``hier`` below ``min_weight`` is rejected.

    Deliberately **not** implemented (do not extend without new evidence):
    predicting ``alpha`` from circuit features (2 designs only, and the probe
    attribution was refuted by LEDGER R25), online adaptation of the opening, or
    computing the opening from proxy correlations (= the probe again).
    """
    alpha = float(alpha)
    hier = float(hier)
    wire = float(wire)
    port = float(port)
    df_lo = float(df_lo)
    df_hi = float(df_hi)
    reg_floor = float(reg_floor)
    min_weight = float(min_weight)

    if path not in OPENING_PATHS:
        raise ValueError(f"path must be one of {OPENING_PATHS}, got {path!r}")
    if not 0.0 <= alpha <= 1.0:
        raise ValueError(f"alpha must be in [0, 1], got {alpha!r}")
    if df_lo <= 0.0:
        raise ValueError(f"df_lo must be > 0, got {df_lo!r}")
    if df_hi < df_lo:
        raise ValueError(f"df_hi ({df_hi!r}) must be >= df_lo ({df_lo!r})")
    if df_hi > 0.95:
        raise ValueError(f"df_hi must be <= 0.95 (learnable budget), got {df_hi!r}")
    if port <= 0.0:
        raise ValueError(f"port must be > 0, got {port!r}")
    if wire <= 0.0:
        raise ValueError(f"wire must be > 0, got {wire!r}")
    if min_weight < 0.0:
        raise ValueError(f"min_weight must be >= 0, got {min_weight!r}")
    if hier < min_weight:
        raise ValueError(f"hier ({hier!r}) must be >= min_weight ({min_weight!r})")
    if reg_floor < min_weight:
        raise ValueError(
            f"reg_floor ({reg_floor!r}) must be >= min_weight ({min_weight!r})")

    budget = 1.0 - port
    if 4.0 * min_weight > budget:
        raise ValueError(
            f"min_weight ({min_weight!r}) is too large for learnable budget "
            f"{budget!r} (4 * min_weight must fit)")

    if path == "uniform":
        anchor = uniform_coefficients(port)
        champion = opening_weights(1.0, path="df", hier=hier, wire=wire, port=port,
                                   df_lo=df_lo, df_hi=df_hi, reg_floor=reg_floor,
                                   min_weight=min_weight)
        champ = champion.as_coeff()
        raw = [(1.0 - alpha) * anchor[i] + alpha * champ[i] for i in range(5)]
        return _finalize_opening(raw, alpha, alpha * champion.hier_borrowed,
                                 min_weight, reg_floor)

    df = df_lo + alpha * (df_hi - df_lo)
    reg = budget - df - hier - wire

    hier_borrowed = 0.0
    if reg < reg_floor - _OPENING_EPS:
        hier_borrowed = reg_floor - reg
        hier = hier - hier_borrowed
        reg = reg_floor
        if hier < min_weight - _OPENING_EPS:
            raise ValueError(
                f"alpha={alpha!r} with hier={hier + hier_borrowed!r} needs "
                f"{hier_borrowed!r} borrowed from hier to keep reg >= "
                f"reg_floor={reg_floor!r}, leaving hier={hier!r} < "
                f"min_weight={min_weight!r}")

    return _finalize_opening((reg, hier, df, wire, port), alpha,
                             hier_borrowed, min_weight, reg_floor)


_OPENING_CONFIG_KEYS = frozenset(
    {"alpha", "path", "hier", "wire", "port", "df_lo", "df_hi",
     "reg_floor", "min_weight"}
)
_OPENING_EXPECTED_MASKS = list(OPENING_MASK_ORDER)
_OPENING_MASKS_PLUS_POS = _OPENING_EXPECTED_MASKS + ["pos"]


def apply_reward_opening(config):
    """Resolve ``reward_opening`` in a raw config dict into ``trade_off_coeff``.

    Mutates ``config`` in place and returns the resolved :class:`OpeningWeights`,
    or ``None`` when the key is absent/``None``. A missing key never changes
    ``trade_off_coeff``, so historical configs stay bit-for-bit identical.

    Raises ``ValueError`` when both ``reward_opening`` and ``trade_off_coeff``
    are given (choose one), when the mask order is not the documented
    ``[reg, hier, df, wire, port, pos]``, or when ``opening_weights`` rejects
    the arguments.
    """
    opening_config = config.get("reward_opening")
    if opening_config is None:
        return None
    if config.get("trade_off_coeff") is not None:
        raise ValueError(
            "reward_opening and trade_off_coeff are mutually exclusive; "
            "remove trade_off_coeff when using reward_opening"
        )
    if not isinstance(opening_config, dict):
        raise ValueError(
            f"reward_opening must be a mapping or null, got {type(opening_config).__name__}"
        )
    unknown = set(opening_config) - _OPENING_CONFIG_KEYS
    if unknown:
        raise ValueError(f"unknown reward_opening keys: {sorted(unknown)}")
    if list(config.get("used_masks", [])) != _OPENING_MASKS_PLUS_POS:
        raise ValueError(
            "reward_opening is only defined for mask schema v1 "
            f"(used_masks == {_OPENING_MASKS_PLUS_POS!r}), got "
            f"{config.get('used_masks')!r}. A different mask set (e.g. DAS-MP "
            "df_mask_mode) needs its own opening book and its own calibration "
            "-- see research/DESIGN_dasmp.md."
        )
    opening = opening_weights(**opening_config)
    config["trade_off_coeff"] = opening.as_coeff()
    return opening


@dataclass(frozen=True)
class RewardWeightUpdate:
    """One observation made by the reward-weight learner."""

    observation_count: int
    ppa_penalty: float
    updated: bool
    correlations: dict
    weights: dict


class PPACorrelationWeightLearner:
    """Adapt proxy-reward weights using their correlation with measured PPA.

    A lower PPA penalty is better. A proxy cost receives more weight when its
    historical values are positively correlated with the downstream penalty.
    Negative correlations are clipped because optimizing such a proxy in the
    current direction would be misleading. Updates are smoothed and mixed with
    the initial prior to avoid unstable weight collapse on short histories.
    """

    def __init__(
        self,
        mask_names,
        initial_weights,
        learnable_masks,
        min_observations=4,
        update_rate=0.25,
        temperature=0.25,
        prior_strength=0.25,
        prior_anneal_episodes=0,
        temperature_start=None,
        temperature_anneal_episodes=0,
        min_weight=0.02,
        penalty_normalization="rank",
        hpwl_weight=1.0,
        tns_weight=1.0,
        wns_weight=1.0,
    ):
        self.mask_names = list(mask_names)
        initial_weights = np.asarray(initial_weights, dtype=np.float64)
        if len(self.mask_names) != len(initial_weights):
            raise ValueError("mask_names and initial_weights must have equal length")
        if np.any(initial_weights < 0) or initial_weights.sum() <= 0:
            raise ValueError("initial_weights must be non-negative with a positive sum")

        unknown = set(learnable_masks) - set(self.mask_names)
        if unknown:
            raise ValueError(f"unknown learnable masks: {sorted(unknown)}")
        self.learnable_indices = [
            idx for idx, name in enumerate(self.mask_names) if name in learnable_masks
        ]
        if not self.learnable_indices:
            raise ValueError("at least one reward mask must be learnable")
        if min_observations < 2:
            raise ValueError("min_observations must be at least 2")
        if not 0 < update_rate <= 1:
            raise ValueError("update_rate must be in (0, 1]")
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        if not 0 <= prior_strength <= 1:
            raise ValueError("prior_strength must be in [0, 1]")
        if prior_anneal_episodes < 0:
            raise ValueError("prior_anneal_episodes must be non-negative")
        if temperature_start is not None and temperature_start <= 0:
            raise ValueError("temperature_start must be positive")
        if temperature_anneal_episodes < 0:
            raise ValueError("temperature_anneal_episodes must be non-negative")
        if min_weight < 0:
            raise ValueError("min_weight must be non-negative")
        if penalty_normalization not in ("rank", "raw"):
            raise ValueError(
                f"penalty_normalization must be 'rank' or 'raw', got {penalty_normalization!r}"
            )

        self.weights = initial_weights.copy()
        self.initial_weights = initial_weights.copy()
        self.learnable_budget = float(initial_weights[self.learnable_indices].sum())
        if min_weight * len(self.learnable_indices) > self.learnable_budget:
            raise ValueError("min_weight is too large for the learnable weight budget")
        self.prior = initial_weights[self.learnable_indices] / self.learnable_budget
        self.min_observations = min_observations
        self.update_rate = update_rate
        self.temperature = temperature
        self.prior_strength = prior_strength
        # 可选退火：两个系数都随 episode 线性过渡到"终值"，用来解 D2（先验永不衰减）
        # 与 D6（temperature=0.25 太陡，早期一个 proxy 就 one-hot）。默认 0/None = 完全不改行为。
        self.prior_anneal_episodes = int(prior_anneal_episodes)
        self.temperature_start = temperature_start
        self.temperature_anneal_episodes = int(temperature_anneal_episodes)
        self.min_weight = min_weight
        self.penalty_normalization = penalty_normalization
        self.hpwl_weight = hpwl_weight
        self.tns_weight = tns_weight
        self.wns_weight = wns_weight
        self.cost_history = []
        self.metric_history = []
        self.last_correlations = np.zeros(len(self.learnable_indices), dtype=np.float64)

    def observe(self, costs, gp_hpwl, tns=0.0, wns=0.0, episode=None):
        """Add one downstream evaluation and possibly update reward weights.

        ``episode`` drives the two optional anneal schedules: ``prior_strength``
        decays linearly to 0 over ``prior_anneal_episodes``; ``temperature``
        moves from ``temperature_start`` to ``temperature`` over
        ``temperature_anneal_episodes``. Defaults (0 / None / 0) or
        ``episode=None`` reproduce the previous behaviour exactly.
        """
        cost_vector = np.asarray(
            [float(costs[name]) for name in self.mask_names], dtype=np.float64
        )
        if not np.all(np.isfinite(cost_vector)):
            raise ValueError("all proxy costs must be finite")

        metrics = np.asarray([gp_hpwl, tns, wns], dtype=np.float64)
        if not np.all(np.isfinite(metrics)):
            raise ValueError("PPA metrics must be finite")

        self.metric_history.append((float(gp_hpwl), float(tns), float(wns)))
        self.cost_history.append(cost_vector)
        penalty_series = self._penalty_series()
        ppa_penalty = float(penalty_series[-1])
        updated = len(self.metric_history) >= self.min_observations

        if updated:
            anneal = 1.0
            if episode is not None and self.prior_anneal_episodes > 0:
                anneal = max(0.0, 1.0 - float(episode) / self.prior_anneal_episodes)
            effective_prior_strength = self.prior_strength * anneal

            effective_temperature = self.temperature
            if (self.temperature_start is not None
                    and self.temperature_anneal_episodes > 0
                    and episode is not None):
                t_anneal = max(
                    0.0, 1.0 - float(episode) / self.temperature_anneal_episodes
                )
                effective_temperature = (
                    self.temperature
                    + (self.temperature_start - self.temperature) * t_anneal
                )

            costs_array = np.asarray(self.cost_history)[:, self.learnable_indices]
            penalty_array = penalty_series
            correlations = np.asarray(
                [self._rank_correlation(costs_array[:, idx], penalty_array)
                 for idx in range(costs_array.shape[1])]
            )
            self.last_correlations = correlations
            useful = np.clip(correlations, 0.0, None)
            if np.allclose(useful, 0.0):
                learned_distribution = self.prior.copy()
            else:
                logits = useful / effective_temperature
                logits -= logits.max()
                learned_distribution = np.exp(logits)
                learned_distribution /= learned_distribution.sum()

            distribution = (
                (1.0 - effective_prior_strength) * learned_distribution
                + effective_prior_strength * self.prior
            )
            remaining_budget = (
                self.learnable_budget - self.min_weight * len(self.learnable_indices)
            )
            target = self.min_weight + remaining_budget * distribution
            current = self.weights[self.learnable_indices]
            new_weights = (1.0 - self.update_rate) * current + self.update_rate * target
            # Correct floating-point drift while preserving fixed-mask weights.
            new_weights *= self.learnable_budget / new_weights.sum()
            self.weights[self.learnable_indices] = new_weights

        return RewardWeightUpdate(
            observation_count=len(self.metric_history),
            ppa_penalty=ppa_penalty,
            updated=updated,
            correlations=dict(zip(self.learnable_names, self.last_correlations.tolist())),
            weights=self.weight_dict,
        )

    @property
    def learnable_names(self):
        return [self.mask_names[idx] for idx in self.learnable_indices]

    @property
    def weight_dict(self):
        return dict(zip(self.mask_names, self.weights.tolist()))

    def _penalty_series(self):
        """Return the PPA penalty for every observation so far.

        GP-HPWL (~1e8) and TNS/WNS (~1e1-1e2) differ by many orders of
        magnitude, so a plain log-sum is dominated by GP-HPWL and the
        correlation signal collapses to "which proxy tracks HPWL". With the
        default ``rank`` normalization each metric is ranked across history
        (higher rank = worse) and the penalty is the weighted sum of ranks,
        so all three metrics contribute comparably to the downstream rank
        correlation. ``raw`` keeps the legacy log1p-sum for reproducibility.
        """
        if not self.metric_history:
            return np.zeros(0, dtype=np.float64)
        metrics = np.asarray(self.metric_history, dtype=np.float64)  # (n, 3)
        # "worse is larger" for every metric.
        worse = np.column_stack(
            [metrics[:, 0], -metrics[:, 1], -metrics[:, 2]]
        )
        weights = np.asarray(
            [self.hpwl_weight, self.tns_weight, self.wns_weight], dtype=np.float64
        )
        if self.penalty_normalization == "raw":
            return np.log1p(np.maximum(worse, 0.0)) @ weights
        ranks = np.column_stack(
            [self._rank_with_ties(worse[:, c]) for c in range(3)]
        )
        return ranks @ weights

    @staticmethod
    def _rank_correlation(values, targets):
        """Spearman-style correlation without requiring SciPy."""
        if np.ptp(values) <= 1e-12 or np.ptp(targets) <= 1e-12:
            return 0.0
        value_ranks = PPACorrelationWeightLearner._rank_with_ties(values)
        target_ranks = PPACorrelationWeightLearner._rank_with_ties(targets)
        correlation = np.corrcoef(value_ranks, target_ranks)[0, 1]
        return float(correlation) if np.isfinite(correlation) else 0.0

    @staticmethod
    def _rank_with_ties(values):
        """Return zero-based average ranks so tied observations stay neutral."""
        values = np.asarray(values)
        order = np.argsort(values, kind="mergesort")
        sorted_values = values[order]
        ranks = np.empty(len(values), dtype=np.float64)
        start = 0
        while start < len(values):
            end = start + 1
            while end < len(values) and sorted_values[end] == sorted_values[start]:
                end += 1
            ranks[order[start:end]] = (start + end - 1) / 2.0
            start = end
        return ranks


def build_reward_weight_learner(args):
    """Construct the configured learner, or return None for the baseline."""
    mode = getattr(args, "reward_weight_mode", "fixed")
    if mode == "fixed":
        return None
    if mode != "ppa_correlation":
        raise ValueError(f"unsupported reward_weight_mode: {mode}")

    mask_names = list(args.used_masks[:-1])
    return PPACorrelationWeightLearner(
        mask_names=mask_names,
        initial_weights=args.trade_off_coeff,
        learnable_masks=getattr(args, "learnable_masks", mask_names),
        min_observations=getattr(args, "reward_weight_min_observations", 4),
        update_rate=getattr(args, "reward_weight_update_rate", 0.25),
        temperature=getattr(args, "reward_weight_temperature", 0.25),
        prior_strength=getattr(args, "reward_weight_prior_strength", 0.25),
        prior_anneal_episodes=getattr(args, "reward_weight_prior_anneal_episodes", 0),
        temperature_start=getattr(args, "reward_weight_temperature_start", None),
        temperature_anneal_episodes=getattr(
            args, "reward_weight_temperature_anneal_episodes", 0
        ),
        min_weight=getattr(args, "reward_weight_min", 0.02),
        penalty_normalization=getattr(args, "ppa_penalty_normalization", "rank"),
        hpwl_weight=getattr(args, "ppa_hpwl_weight", 1.0),
        tns_weight=getattr(args, "ppa_tns_weight", 1.0),
        wns_weight=getattr(args, "ppa_wns_weight", 1.0),
    )
