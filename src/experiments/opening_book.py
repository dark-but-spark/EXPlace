"""Debug / inspection helpers for the reward opening book.

Two audiences:

* **Operator** — "what coefficients does alpha=0.4 give me?", "what does this
  config actually resolve to?":
      python -m src.experiments.opening_book --alpha 0.4
      python -m src.experiments.opening_book --sweep 5
      python -m src.experiments.opening_book --config config/op_df50h20_17.yaml
      python -m src.experiments.opening_book --sweep 5 --json

* **Tests** — the same helpers are importable, so a run does not need to be
  launched just to check a coefficient vector.

Deliberately dependency-light: only ``adaptive_reward`` (numpy) and, for
``--config``, PyYAML. No torch, no placement environment.
"""

import argparse
import json
import sys

from experiments.adaptive_reward import (
    OPENING_MASK_ORDER,
    apply_reward_opening,
    opening_weights,
)


def render(alpha, **kwargs):
    """Return the coefficient list for one ``alpha`` (thin wrapper)."""
    return opening_weights(alpha, **kwargs).as_coeff()


def sweep(points, **kwargs):
    """Evenly spaced alphas in [0, 1] with their coefficients and metadata."""
    if points < 2:
        raise ValueError("--sweep needs at least 2 points")
    rows = []
    for i in range(points):
        alpha = round(i / (points - 1), 6)
        ow = opening_weights(alpha, **kwargs)
        rows.append({
            "alpha": alpha,
            "coeff": ow.as_coeff(),
            "hier_borrowed": ow.hier_borrowed,
            "sum": round(sum(ow.as_coeff()), 12),
        })
    return rows


def resolve_config(path):
    """Load a YAML config and report what ``reward_opening`` resolves to.

    Returns a dict; raises if the config asks for both ``reward_opening`` and
    ``trade_off_coeff`` (that combination is rejected by ``process_args`` too).
    """
    try:
        import yaml
    except ImportError as error:                      # pragma: no cover
        raise RuntimeError("PyYAML is required for --config") from error

    with open(path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    coeff_before = config.get("trade_off_coeff")
    try:
        opening = apply_reward_opening(config)
    except ValueError as error:
        return {"config": path, "ok": False, "error": str(error)}
    if opening is None:
        return {"config": path, "ok": True, "reward_opening": None,
                "trade_off_coeff": coeff_before,
                "note": "no reward_opening key: coefficients are used verbatim"}
    return {"config": path, "ok": True,
            "reward_opening": dict(zip(OPENING_MASK_ORDER, opening.as_coeff())),
            "alpha": opening.alpha, "hier_borrowed": opening.hier_borrowed,
            "trade_off_coeff": opening.as_coeff(),
            "overrode": coeff_before}


def _print_table(rows):
    header = f"{'alpha':>6}  " + "  ".join(f"{m:>6}" for m in OPENING_MASK_ORDER) \
             + f"  {'sum':>6}  {'borrow':>6}"
    print(header)
    print("-" * len(header))
    for row in rows:
        cells = "  ".join(f"{v:6.3f}" for v in row["coeff"])
        print(f"{row['alpha']:6.3f}  {cells}  {row['sum']:6.3f}  "
              f"{row['hier_borrowed']:6.3f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--alpha", type=float, help="resolve one alpha in [0,1]")
    group.add_argument("--sweep", type=int, metavar="N",
                       help="print N evenly spaced alphas (2..21)")
    group.add_argument("--config", help="inspect a YAML config's reward_opening")
    ap.add_argument("--path", choices=("df", "uniform"), default="df",
                    help="df = 原来标定的路径；uniform = 从无偏向的 uniform 锚点插值")
    ap.add_argument("--hier", type=float, default=0.20)
    ap.add_argument("--wire", type=float, default=0.15)
    ap.add_argument("--reg-floor", type=float, default=0.10)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    kwargs = {"path": args.path, "hier": args.hier, "wire": args.wire,
              "reg_floor": args.reg_floor}
    try:
        if args.alpha is not None:
            ow = opening_weights(args.alpha, **kwargs)
            payload = {"alpha": args.alpha, "path": args.path,
                       "coeff": dict(zip(OPENING_MASK_ORDER, ow.as_coeff())),
                       "hier_borrowed": ow.hier_borrowed}
            if args.json:
                print(json.dumps(payload, indent=2))
            else:
                _print_table([{"alpha": args.alpha, "coeff": ow.as_coeff(),
                               "sum": sum(ow.as_coeff()),
                               "hier_borrowed": ow.hier_borrowed}])
        elif args.sweep is not None:
            rows = sweep(args.sweep, **kwargs)
            print(json.dumps(rows, indent=2) if args.json else "", end="" if args.json else "\n")
            if not args.json:
                _print_table(rows)
        else:
            payload = resolve_config(args.config)
            print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json
                  else "\n".join(f"{k}: {v}" for k, v in payload.items()))
            if not payload["ok"]:
                return 2
    except (ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
