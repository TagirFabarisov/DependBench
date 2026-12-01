"""The experiments of the paper, stage by stage. Running the same command again continues where it stopped.

    python paper/run_all.py [--workers 10]            the complete campaign (stages implemented so far)
    python paper/run_all.py --smoke [--workers 4]     the same stages with a very small budget (about one minute)

Stages: (1) the two searches, side by side, each with half of the workers; (2) selection of representative
architectures and their re-evaluation on independent seeds; (3) controlled comparisons and additional fault
investigations; (4) matched executions with complete signals; (5) performance measurements (run alone on the
machine); (6) tables and (7) figures from the stored data. Nothing already computed is computed again; a finished
stage is skipped. The transfer to Simulink is a separate step (it needs MATLAB).
Logs and a status file are written to paper/data/[smoke/]logs/.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    data = HERE / "data" / ("smoke" if args.smoke else "")
    logs = data / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    status_file = logs / "status.json"
    extra = ["--smoke"] if args.smoke else []
    status = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "stages": {}}

    def note(stage, state, **more):
        status["stages"][stage] = {"state": state, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **more}
        status_file.write_text(json.dumps(status, indent=1))
        print(f"{time.strftime('%H:%M:%S')}  {stage}: {state}", flush=True)

    def run(stage, commands, finished=()):
        # a stage whose final files exist is not run again (its logs keep the timings of the run that produced them)
        if finished and all((data / f).exists() for f in finished):
            note(stage, "done earlier")
            return
        note(stage, "running")
        started = time.perf_counter()
        procs = [(name, subprocess.Popen(cmd, stdout=open(logs / f"{name}.log", "a"), stderr=subprocess.STDOUT)) for name, cmd in commands]
        codes = {name: p.wait() for name, p in procs}
        ok = all(c == 0 for c in codes.values())
        note(stage, "done" if ok else "FAILED", seconds=time.perf_counter() - started, exit_codes=codes)
        if not ok:
            sys.exit(f"stage {stage} failed; see the logs in {logs}")

    half = max(1, args.workers // 2)
    search = str(HERE / "experiments" / "run_search.py")
    run("1 exploration", [(m, [sys.executable, search, "--method", m, "--workers", str(half), *extra]) for m in ("optuna", "ppo")],
        finished=["exploration/optuna_summary.json", "exploration/ppo_summary.json"])
    run("2 selection and re-evaluation", [("reevaluation", [sys.executable, str(HERE / "experiments" / "run_reevaluation.py"), "--workers", str(args.workers), *extra])],
        finished=["reevaluation/reevaluation_summary.json"])
    run("3 controlled comparisons and additional faults", [("comparisons", [sys.executable, str(HERE / "experiments" / "run_comparisons.py"), "--workers", str(args.workers), *extra])],
        finished=["additional_faults/additional_faults.json"])
    exp = HERE / "experiments"
    run("4 matched executions", [("matched", [sys.executable, str(exp / "run_matched.py"), *extra])], finished=["matched_executions/matched_executions.json"])
    run("5 performance", [("performance", [sys.executable, str(exp / "run_performance.py"), *extra])], finished=["performance/performance.json"])
    run("6 tables", [("tables", [sys.executable, str(HERE / "analysis" / "build_tables.py"), *extra])])
    if not args.smoke:
        run("7 figures", [("figures", [sys.executable, str(HERE / "figures" / "scripts" / "make_figures.py")])])
    note("all implemented stages", "done")


if __name__ == "__main__":
    main()
