"""One of the two search procedures over the design space, both using evaluation.evaluate unchanged.

    python paper/experiments/run_search.py --method optuna [--workers 5] [--smoke]
    python paper/experiments/run_search.py --method ppo    [--workers 5] [--smoke]

Running the same command again continues an interrupted search: the procedure starts from its seed again, and every
architecture already evaluated is read from the store instead of being simulated, so the sequence of proposals is the
one an uninterrupted run would have produced. This demonstrates the integration with two libraries; it is not a
comparison of the two methods.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402


class Recorder:
    """Evaluates each proposal with the shared procedure and writes one line per proposal."""

    def __init__(self, method, cfg, workers):
        self.method, self.cfg, self.workers = method, cfg, workers
        self.dir = ev.data_dir(cfg, "exploration")
        self.store = self.dir / "evaluations"
        self.store.mkdir(exist_ok=True)
        self.seeds = ev.seeds_of(cfg["exploration"]["seeds"])
        self.lines, self.seen, self.started = [], {}, time.perf_counter()
        self.log = self.dir / f"{method}_proposals.jsonl"

    def __call__(self, decisions, extra=None):
        index = len(self.lines)
        out = ev.evaluate(decisions, self.cfg, self.seeds, self.store, self.workers, by=self.method)
        repeated = out["architecture_id"] in self.seen if out["valid"] else False
        if out["valid"]:
            self.seen.setdefault(out["architecture_id"], index)
        line = {"proposal": index, "method": self.method, "valid": out["valid"], "violations": out["violations"],
                "architecture_id": out["architecture_id"], "decisions": out["decisions"], "source": out["source"],
                "repeated_within_this_search": repeated, "evaluation_seconds": out["seconds"],
                "elapsed_seconds": time.perf_counter() - self.started, **(extra or {}), **out["summary"]}
        self.lines.append(line)
        with open(self.log, "w") as f:                 # rewritten whole: a continued search replays from the start
            f.writelines(json.dumps(x) + "\n" for x in self.lines)
        print(f"[{self.method}] proposal {index + 1:3d}/{self.cfg['exploration']['budget_per_method']}  "
              f"{'J = %.5f' % line['J'] if out['valid'] else 'invalid: ' + '; '.join(out['violations'])}  ({out['source']}, {out['seconds']:.1f} s)", flush=True)
        return line["J"]

    def finish(self, extra=None):
        valid = [x for x in self.lines if x["valid"]]
        simulated_here = 0
        for arch_id in self.seen:
            stored = ev.read_store(self.store / f"{arch_id}.json.gz")
            if stored["evaluated_by"] == self.method:
                simulated_here += len(stored["table"]["seed"])
        best = min(valid, key=lambda x: x["J"]) if valid else None
        summary = {"method": self.method, "proposals": len(self.lines), "valid_proposals": len(valid), "invalid_proposals": len(self.lines) - len(valid),
                   "unique_architectures": len(self.seen), "repeated_proposals": sum(x["repeated_within_this_search"] for x in self.lines),
                   "read_from_store_in_this_run": sum(x["source"] == "store" for x in self.lines),
                   "simulation_executions_attributed_to_this_method": simulated_here,
                   "executions_per_architecture": len(self.cfg["conditions"]) * len(self.cfg["fault_scenarios"]) * len(self.seeds),
                   "elapsed_seconds_of_this_run": time.perf_counter() - self.started, "workers": self.workers,
                   "best": {k: best[k] for k in ("proposal", "architecture_id", "decisions", "J", "z_m", "z_f", "z_e")} if best else None,
                   "provenance": ev.provenance(), "config": self.cfg, **(extra or {})}
        (self.dir / f"{self.method}_summary.json").write_text(json.dumps(summary, indent=1))
        print(f"[{self.method}] finished: {summary['proposals']} proposals, {summary['valid_proposals']} valid, "
              f"{summary['unique_architectures']} architectures, best J = {best['J'] if best else None}", flush=True)


def run_optuna(cfg, workers):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    rec = Recorder("optuna", cfg, workers)

    def objective(trial):
        d = {}
        for v in ev.ENCODING.variables:                 # a decision that does not apply is not asked for
            if not ev.ENCODING.applicable(v["name"], d):
                continue
            d[v["name"]] = (trial.suggest_categorical(v["name"], v["options"]) if v["kind"] == "categorical"
                            else trial.suggest_float(v["name"], v["low"], v["high"]))
        return rec(d, {"asked": sorted(d)})

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=cfg["exploration"]["optuna"]["seed"]))
    study.optimize(objective, n_trials=cfg["exploration"]["budget_per_method"])
    rec.finish({"method_specific": "TPE sampler; conditional decisions are asked only when they apply; an invalid proposal is "
                                   "reported to the sampler with the largest value of J"})


def run_ppo(cfg, workers):
    import gymnasium as gym
    import numpy as np
    import torch
    from stable_baselines3 import PPO
    torch.set_num_threads(1)
    rec = Recorder("ppo", cfg, workers)
    n = len(ev.ENCODING.variables)

    class DesignSelection(gym.Env):
        """One step = one complete architecture: the action is a point of [-1, 1]^16, mapped to [0, 1]^16 and decoded
        by the design encoding of DependBench; the reward is -J from the shared evaluation; every episode has one step."""
        observation_space = gym.spaces.Box(0.0, 1.0, (1,), np.float32)
        action_space = gym.spaces.Box(-1.0, 1.0, (n,), np.float32)

        def reset(self, seed=None, options=None):
            super().reset(seed=seed)
            return np.zeros(1, np.float32), {}

        def step(self, action):
            x = np.clip((np.asarray(action, float) + 1.0) / 2.0, 0.0, 1.0)
            J = rec(ev.ENCODING.decode(x.tolist()), {"action": [float(a) for a in action]})
            return np.zeros(1, np.float32), -J, True, False, {}

    p = cfg["exploration"]["ppo"]
    model = PPO("MlpPolicy", DesignSelection(), n_steps=p["n_steps"], batch_size=p["batch_size"], seed=p["seed"], device="cpu", verbose=0)
    model.learn(total_timesteps=cfg["exploration"]["budget_per_method"])
    rec.finish({"method_specific": "PPO with a Gaussian policy over [-1, 1]^16 (actions clipped to the box), one-step episodes, a constant "
                                   "observation; a decision that does not apply is ignored when the action is decoded; an invalid "
                                   "proposal receives the reward -J with the largest value of J"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--method", choices=["optuna", "ppo"], required=True)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    {"optuna": run_optuna, "ppo": run_ppo}[args.method](ev.load_config(args.smoke), args.workers)
