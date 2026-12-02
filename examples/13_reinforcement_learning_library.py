"""13 - A reinforcement-learning library (Stable-Baselines3) connected to the design-selection environment.

    python examples/13_reinforcement_learning_library.py [--quick]

What this example shows: the standard training loop of an established library runs end to end on
``dependbench.adapters.gym.DesignEnv``. (a) Gymnasium's own checker accepts the environment; (b) a standard algorithm
(PPO) is trained for a very small number of steps; (c) the trained policy can be asked for an action, and the
environment's ``info`` gives the run identifiers of the executions behind every step.

What it does not show: this is design-time selection (one action = one architecture, one step = its executions),
not run-time control of the pump. No claim is made about the quality of what is learned: the budget is tiny and the
numbers are illustrative. The reward is defined in this file; DependBench defines none. Replace it with your own.

Needs the optional packages Gymnasium and Stable-Baselines3 (which brings PyTorch):
    pip install gymnasium stable-baselines3
"""
import argparse
import platform
import re
import warnings

import numpy as np

try:
    import gymnasium
    import stable_baselines3
    import torch
    from gymnasium.utils.env_checker import check_env
    from gymnasium.wrappers import RescaleAction
    from stable_baselines3 import PPO
    from stable_baselines3.common.callbacks import BaseCallback
except ImportError:
    print("This example needs the optional packages Gymnasium and Stable-Baselines3: pip install gymnasium stable-baselines3")
    raise SystemExit(0)

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

from dependbench.adapters.gym import DesignEnv

HORIZON_S = 1200.0

# ----------------------------------------------- defined in this file; replace it with your own (not part of DependBench)
PRICE_PER_SECOND = 0.1          # this example's choice: what one second of an energized motor at >= 1 % methane "costs", in m3


def my_reward(results, info) -> float:
    """ILLUSTRATIVE reward of this example only: water removed [m3], minus ``PRICE_PER_SECOND`` for every second the
    motor was energized at or above 1 % methane, averaged over the executions of the step."""
    return sum(r.metrics["water_removed_m3"] - PRICE_PER_SECOND * r.metrics["motor_energized_above_1pct_s"] for r in results) / len(results)


# What the learning method is shown of each evaluated architecture, and the interval each quantity is confined to.
# The bounds are this example's choice as well: learning libraries expect a bounded observation.
MY_OBSERVED = {"water_removed_m3": (0.0, 100.0), "peak_water_level_m": (0.0, 5.0), "peak_methane_pct": (0.0, 5.0),
               "motor_energized_above_1pct_s": (0.0, HORIZON_S)}
# ---------------------------------------------------------------------------------------------------------------------


class RunLog(BaseCallback):
    """Collects, from inside the library's training loop, what the environment reports in ``info`` at every step."""

    def __init__(self):
        super().__init__()
        self.run_ids, self.rejected, self.rewards = [], 0, []

    def _on_step(self) -> bool:
        for info, reward in zip(self.locals["infos"], self.locals["rewards"]):
            self.run_ids.extend(info["run_ids"])
            self.rejected += info["invalid_action"] is not None
            self.rewards.append(float(reward))
        return True


def make_env(action_form: str = "flat"):
    """The design-selection environment of this example. The architectures are evaluated in a gassy scenario in which
    the methane readings stop reaching the controller from 300 s on (an ordinary FIBlock fault, as in the other
    examples). The fault is placed at a point that exists in every architecture of the design space: a point that
    exists only for some choices (``methane_link.message`` is absent when ``comm_topology="shared"``) would stop the
    environment with ``UnavailableInjectionPoint`` as soon as such an architecture is selected."""
    faults = {"controller.methane_input_pct": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(HORIZON_S), name="readings lost")}
    return DesignEnv(objective=my_reward, conditions={"scenario": "high_methane", "horizon_s": HORIZON_S}, faults=faults,
                     executions_per_step=1, budget=8, action_form=action_form,
                     observed_metrics=tuple(MY_OBSERVED), metric_bounds=MY_OBSERVED)


def main(quick: bool = False):
    print(f"versions: stable-baselines3 {stable_baselines3.__version__}, torch {torch.__version__}, gymnasium {gymnasium.__version__}, "
          f"Python {platform.python_version()}")

    # (a) Gymnasium's checker: spaces, reset, step, seeding and the types of everything returned. It raises an error
    # when something is wrong; its recommendations (warnings) are collected and printed rather than hidden.
    for form in ("dict", "flat"):
        with warnings.catch_warnings(record=True) as remarks:
            warnings.simplefilter("always")
            check_env(make_env(form), skip_render_check=True)
        print(f"gymnasium check_env passed for DesignEnv(action_form={form!r})")
        for text in sorted({re.sub(r"\x1b\[[0-9;]*m", "", str(w.message)).replace("WARN: ", "") for w in remarks}):
            print(f"  recommendation of the checker: {text.split(' See ')[0]}")

    # (b) the library's standard training loop. The flat action form is a box [0, 1]^n with one coordinate per free
    # decision; Stable-Baselines3 recommends a box that is symmetric around zero, which Gymnasium's standard
    # wrapper provides without touching the environment.
    design_env = make_env("flat")
    env = RescaleAction(design_env, min_action=np.float32(-1.0), max_action=np.float32(1.0))
    steps = 32 if quick else 256                       # design evaluations in total: deliberately tiny
    rollout = 16 if quick else 64
    model = PPO("MlpPolicy", env, n_steps=rollout, batch_size=rollout // 2, n_epochs=2, seed=0, verbose=0, device="cpu")
    log = RunLog()
    model.learn(total_timesteps=steps, callback=log)
    print(f"\ntraining loop finished: PPO, {len(log.rewards)} steps = {len(log.rewards)} selected architectures "
          f"({design_env.action_space.shape[0]} free decisions, episodes of {design_env.budget} steps, horizon {HORIZON_S:.0f} s)")
    print(f"  executions run: {len(log.run_ids)}; combinations rejected as invalid before any execution: {log.rejected}")
    print(f"  run identifiers seen through info during training, e.g. {log.run_ids[:3]}")
    print(f"  reward of this example over the steps: min {min(log.rewards):.2f}, max {max(log.rewards):.2f} (illustrative numbers)")

    # (c) the trained policy can be queried, and its answer is an ordinary action of the environment
    observation, info = env.reset(seed=1)
    action, _ = model.predict(observation, deterministic=True)
    observation, reward, terminated, truncated, info = env.step(action)
    print("\nquerying the policy after training: one action for the observation at the start of an episode")
    if info["invalid_action"]:
        print(f"  the action is not a valid architecture, nothing was executed: {info['invalid_action'][:90]}")
    else:
        choices = info["architecture"]["choices"]
        print(f"  selected architecture {info['architecture']['architecture_id']}: interlock={choices['methane_interlock']}, "
              f"pump={choices['pump']}, methane_stale_policy={choices['methane_stale_policy']}, ...")
        print(f"  run identifiers from info: {info['run_ids']} (seeds {info['seeds']}); reward of this example {reward:.2f}")
    named = dict(zip(design_env.observation_schema(), observation))        # the observation vector, entry by entry
    print(f"  observed quantities in the next observation: { {k: round(float(v), 2) for k, v in named.items() if k.startswith('metric.')} }")

    print("\nThis is design-time selection of an architecture, not run-time control of the pump. With this budget nothing can be")
    print("said about the quality of the learned policy; the example shows only that the library's training loop works end to end.")
    print("The reward (my_reward) and the observation bounds are defined in this file; replace them with your own. DependBench defines none.")
    return log


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="a few dozen design evaluations, for tests")
    main(p.parse_args().quick)
