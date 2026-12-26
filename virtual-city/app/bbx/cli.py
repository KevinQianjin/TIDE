"""`bbx` command line. Owner: codex-a.

    uv run bbx verify                          contracts + module status        (works)
    uv run bbx demo --scenario mini --budget 6 closed-loop episode + trace     (R-06)
    uv run bbx eval --n-worlds 50 --budget 8 --out scratch/quick.md   baselines    (R-07)
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .verify import verify


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bbx")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("verify", help="contract self-check + module status")

    p_demo = sub.add_parser("demo", help="run one closed-loop episode")
    p_demo.add_argument("--scenario", default="mini")
    p_demo.add_argument("--budget", type=int, default=None)
    p_demo.add_argument("--seed", type=int, default=0)
    p_demo.add_argument("--serve", action="store_true", help="serve replay or --scenario all judge UI")
    p_demo.add_argument("--lan", action="store_true", help="bind the demo server to the LAN for a judge phone")
    p_demo.add_argument("--trace", type=Path, help="EpisodeTrace JSON for --serve")

    p_eval = sub.add_parser("eval", help="run baselines and write docs/RESULTS.md")
    p_eval.add_argument("--n-worlds", type=int, default=50)
    p_eval.add_argument("--budget", type=int, default=8)
    p_eval.add_argument("--seed", type=int, default=0)
    p_eval.add_argument("--out", default="scratch/quick.md")
    p_eval.add_argument("--all", action="store_true", help="include forecast ablations")
    p_eval.add_argument("--domain", choices=("board", "resistors"), default="board")
    p_adv = sub.add_parser("advise", help="rank extra launches that split an ambiguous class (R-12)")
    p_adv.add_argument("--scenario", default="ambig")
    check = sub.add_parser("report-check", help="compare Brief evidence with generated results")
    check.add_argument("--brief", type=Path, default=Path("docs/00-BRIEF.md"))
    check.add_argument("--results", type=Path, default=Path("docs/RESULTS.md"))
    reproduce = sub.add_parser("reproduce", help="regenerate and byte-compare the published results")
    reproduce.add_argument("--results", type=Path, default=Path("docs/RESULTS.md"))

    args = ap.parse_args(argv)
    if args.cmd == "verify":
        return verify()
    if args.cmd == "demo":
        budget = args.budget if args.budget is not None else (
            {"change": 8, "control": 8, "all": 4}.get(args.scenario, 6)
        )
        if args.trace:
            if not args.serve:
                p_demo.error("--trace requires --serve")
            from .contracts import EpisodeTrace, check_parallel_batches

            try:
                trace = EpisodeTrace.from_json(args.trace.read_text(encoding="utf8"))
                check_parallel_batches(trace)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                p_demo.error(f"cannot load trace: {exc}")
        elif args.scenario == "all":
            if args.seed < 0 or budget < 1:
                p_demo.error("judge mode requires a nonnegative seed and positive budget")
            trace = None
        else:
            import numpy as np

            from .family import enumerate_family, sample_family
            from .loop import run_episode
            from .selectors import ExpectedInfoGainSelector
            from .sim import BoardSimulator

            if args.scenario not in ("mini", "change", "control", "parallel", "ambig"):
                p_demo.error("use --scenario mini, change, control, parallel, ambig or all")
            if args.seed < 0 or budget < 0:
                p_demo.error("seed and budget must be nonnegative")
            if args.scenario == "parallel":
                if budget % 2:
                    p_demo.error("parallel mode requires an even launch budget")
                if budget and not hasattr(BoardSimulator, "run_parallel"):
                    p_demo.error("parallel mode requires BoardSimulator.run_parallel")
            if args.scenario == "ambig":
                from .contracts import ProbeSpace
                from .identify import equivalence_classes, sensor_advisor

                family = enumerate_family()
                probes = ProbeSpace().probes()
                sim = BoardSimulator()
                groups = equivalence_classes(family, probes, sim.simulate_grid)
                cls = next((g for g in groups if len(g) == 2), None)
                if cls is None:
                    p_demo.error("the default family has no two-world ambiguous class")
                trace = run_episode(
                    family[cls[0]], sim, ExpectedInfoGainSelector(),
                    family=[family[i] for i in cls], budget=budget, seed=args.seed,
                    scenario="ambig", stop_on_unidentifiable=True,
                )
                print(f"NO PROBE IN PROBE SPACE SEPARATES {len(cls)} WORLDS")
                print(f"constructed prior restricted to default-family worlds {cls}; stopped_for_ambiguity={trace.meta['stopped_for_ambiguity']}")
                advice = sensor_advisor(family, probes, sim.simulate_grid, cls)
                if advice:
                    print(f"first added launch: {advice[0]['where']} · info_bits {advice[0]['info_bits']:.3f}")
            elif args.scenario in ("change", "control"):
                from .changes import make_change

                family = enumerate_family()
                hidden = family[0]
                event = (
                    make_change(hidden, 4, np.random.default_rng(3))
                    if args.scenario == "change" else None
                )
                trace = run_episode(
                    hidden, BoardSimulator(), ExpectedInfoGainSelector(),
                    family=family, budget=budget, seed=args.seed,
                    change=event, scenario=args.scenario,
                )
            else:
                hidden = sample_family(1, rng=np.random.default_rng(args.seed))[0]
                trace = run_episode(
                    hidden, BoardSimulator(), ExpectedInfoGainSelector(),
                    family=enumerate_family(), budget=budget, seed=args.seed, scenario=args.scenario,
                )
        if args.serve or trace is None:
            import uvicorn

            from .ui import create_app

            app = create_app(trace, seed=args.seed, budget=budget)
            uvicorn.run(app, host="0.0.0.0" if args.lan else "127.0.0.1", port=8000)
        else:
            print(trace.to_json())
        return 0
    if args.cmd == "eval":
        from .evals import run_eval

        partial = args.domain == "resistors" or not args.all
        if partial and Path(args.out).resolve() == Path("docs/RESULTS.md").resolve():
            p_eval.error("a partial eval must not overwrite docs/RESULTS.md — use --all for the full "
                         "report, or --out to a scratch file")
        try:
            run_eval(n_worlds=args.n_worlds, budget=args.budget, seed=args.seed, out=args.out,
                     all_models=args.all, domain=args.domain)
        except ValueError as exc:
            p_eval.error(str(exc))
        return 0
    if args.cmd == "advise":
        from .contracts import ProbeSpace
        from .family import enumerate_family
        from .identify import equivalence_classes, sensor_advisor
        from .sim import BoardSimulator

        family = enumerate_family()
        probes = ProbeSpace().probes()
        sim = BoardSimulator()
        groups = equivalence_classes(family, probes, sim.simulate_grid)
        cls = next((g for g in groups if len(g) > 1), None)
        if cls is None:
            print("no ambiguous class in the default family")
            return 1
        ranked = sensor_advisor(family, probes, sim.simulate_grid, cls)
        print(f"ambiguous class: {len(cls)} worlds {cls[:8]}{' …' if len(cls) > 8 else ''}")
        for i, item in enumerate(ranked, 1):
            print(f"{i}. {item['where']} — info_bits {item['info_bits']:.3f} · cost {item['cost']:.1f}")
        if ranked:
            if ranked[0]["info_bits"] >= math.log2(len(cls)) - 1e-9:
                print(f"one extra launch {ranked[0]['where']} separates this class in noiseless predictions")
            else:
                print(f"one extra launch {ranked[0]['where']} narrows this class but does not uniquely identify its world")
        else:
            print("no extra launch in the candidate set separates this class")
        return 0
    if args.cmd == "report-check":
        from .evals import check_report

        try:
            check_report(args.brief, args.results)
        except (ValueError, OSError) as exc:
            print(f"report-check failed: {exc}", file=sys.stderr)
            return 1
        print("report-check OK: generated results and Brief evidence agree")
        return 0
    if args.cmd == "reproduce":
        try:
            initial = args.results.read_bytes()
        except OSError as exc:
            print(f"reproduce failed: {exc}", file=sys.stderr)
            return 1
        protocol = re.search(rb"seed=(\d+)  N=(\d+)  B=(\d+)", initial)
        if protocol is None:
            print("reproduce failed: missing seed, N or B in results", file=sys.stderr)
            return 1
        seed, n_worlds, budget = (value.decode("ascii") for value in protocol.groups())
        with tempfile.TemporaryDirectory(prefix="bbx-reproduce-") as directory:
            generated = Path(directory) / "RESULTS.md"
            command = [sys.executable, "-m", "bbx.cli", "eval", "--n-worlds", n_worlds,
                       "--budget", budget, "--seed", seed, "--all", "--out", str(generated)]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode:
                print(result.stderr or result.stdout or "reproduce failed: eval did not complete",
                      file=sys.stderr)
                return result.returncode
            actual = generated.read_bytes()
        try:
            published = args.results.read_bytes()
        except OSError as exc:
            print(f"reproduce failed: {exc}", file=sys.stderr)
            return 1
        if actual == published:
            print(f"reproduce OK: {args.results} matches regenerated eval --all byte for byte")
            return 0
        first = next((i for i, pair in enumerate(zip(actual, published)) if pair[0] != pair[1]),
                     min(len(actual), len(published)))
        print(f"reproduce failed: {args.results} differs from regenerated eval --all "
              f"at byte {first} (published {len(published)} bytes, generated {len(actual)} bytes)",
              file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
