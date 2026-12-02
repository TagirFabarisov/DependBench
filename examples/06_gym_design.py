"""06 - Gymnasium design selection: one action chooses an architecture, one step evaluates it.
This is not runtime control of the pump, and no learning is shown: actions are random.
Needs the optional package: pip install "dependbench[gym]".

    python examples/06_gym_design.py [--quick]
"""
import argparse

from dependbench.adapters.gym import DesignEnv


def my_objective(results, info) -> float:
    """The reward of this example, defined here by the user of the environment: mean water removed per execution, in m3.
    It is only an illustration; DependBench defines no objective."""
    return sum(r.metrics["water_removed_m3"] for r in results) / len(results)


def main(quick: bool = False):
    env = DesignEnv(objective=my_objective,
                    conditions={"scenario": "nominal", "horizon_s": 600.0 if quick else 3600.0},
                    executions_per_step=2, budget=3 if quick else 6, invalid_action="penalty", invalid_reward=0.0)
    print(f"action space      : {len(env.action_space.spaces)} entries, e.g. {list(env.action_space.spaces)[:4]} ...")
    print(f"observation schema: {len(env.observation_schema())} entries, e.g. {env.observation_schema()[:3]} ... {env.observation_schema()[-1]}")
    obs, info = env.reset(seed=0)
    env.action_space.seed(0)
    total, truncated, step = 0.0, False, 0
    while not truncated:
        step += 1
        obs, reward, terminated, truncated, info = env.step(env.action_space.sample())
        total += reward
        if info["invalid_action"]:
            print(f"  step {step}: invalid action, nothing simulated ({info['invalid_action'][:70]}...)")
        else:
            print(f"  step {step}: architecture {info['architecture']['architecture_id']} runs {info['run_ids']} reward {reward:.2f} "
                  f"(executions so far: {info['total_executions']})")
    print(f"\nepisode ended by budget (truncated={truncated}, terminated={terminated}); sum of rewards {total:.2f}")
    print("The reward above is this example's own objective (my_objective), supplied by the user of the environment.")
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="few short steps, for tests")
    main(p.parse_args().quick)
