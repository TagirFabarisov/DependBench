"""09 - Connect your own controller. The supervisory controller's decision is taken by logic written in this file;
sensing, links, fault injection, the pump, the independent interlock, the physics and the recording are unchanged.

    python examples/09_custom_controller.py [--quick]

The rule below ("stop early when methane is rising quickly") is this example's own illustration of adaptation
logic. It is not part of DependBench and nothing is claimed about its merit.
"""
import argparse

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench


class TrendAwareController:
    """Pumps on the usual water band, and withholds the pump when the methane readings it has received are
    rising faster than a rate of its own choosing, or when its methane reading has expired."""
    name = "trend-aware (example 09)"

    def reset(self, context):                        # called at the start of every execution
        p = context.parameters
        self.high, self.low = p["water_high_m"], p["water_low_m"]
        self.inhibit, self.release = p["methane_inhibit_pct"], p["methane_release_pct"]
        self.rate_limit_pct_per_s = 0.004            # this example's own choice
        self.previous = None                         # (sampling time, value) of the reading before the latest
        self.latest = None
        self.pumping = False
        self.state = "Idle"                          # recorded as the signal controller.state

    def on_reading(self, kind, value, sampled_s, received_s):          # a reading has just been delivered
        if kind == "methane":
            self.previous, self.latest = self.latest, (sampled_s, value)

    def decide(self, obs):                           # called every controller period
        if obs.water_level_m is None or obs.methane_pct is None:
            return None                              # nothing received yet: issue no command
        rising = (self.previous is not None and self.latest[0] > self.previous[0]
                  and (self.latest[1] - self.previous[1]) / (self.latest[0] - self.previous[0]) > self.rate_limit_pct_per_s)
        if obs.methane_expired or obs.methane_pct >= self.inhibit or (rising and obs.methane_pct >= self.release):
            self.pumping, self.state = False, "Withheld"
        elif obs.water_level_m >= self.high:
            self.pumping, self.state = True, "Pumping"
        elif obs.water_level_m <= self.low:
            self.pumping, self.state = False, "Idle"
        return self.pumping

    def describe(self):                              # optional: stored in the result's provenance
        return {"rate_limit_pct_per_s": self.rate_limit_pct_per_s}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="a shorter execution")
    a = p.parse_args()
    cond = dbench.Conditions(scenario="high_methane", horizon_s=1800.0 if a.quick else 7200.0)
    arch = dbench.Architecture(methane_interlock="local")
    built_in = dbench.simulate(arch, cond, seed=7, record="all")
    mine = dbench.simulate(arch, cond, seed=7, record="all", controller=TrendAwareController())
    print("controller of the first execution :", built_in.provenance["controller"])
    print("controller of the second execution:", mine.provenance["controller"])
    print("same environment in both          :", built_in.provenance["exogenous_scenario_id"] == mine.provenance["exogenous_scenario_id"])
    print("decisions taken                   :", built_in.details["controller"]["decisions"], "and", mine.details["controller"]["decisions"],
          "(the schedule is the simulator's, not the controller's)")
    print("states recorded                   :", sorted(set(built_in.signal("controller.state")[1].tolist())), "|",
          sorted(set(mine.signal("controller.state")[1].tolist())))
    for name in ("water_removed_m3", "peak_water_level_m", "motor_energized_s", "motor_energized_above_1pct_s"):
        print(f"  {name:32s} built-in {built_in.metrics[name]:10.2f}   own controller {mine.metrics[name]:10.2f}  {built_in.metric_units[name]}")

    # faults reach a controller of one's own exactly as they reach the built-in one
    lost = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(600.0), ConstantTime(300.0), name="methane readings lost")}
    nominal, faulty = dbench.simulate_pair(arch, lost, cond, seed=7, record="all", controller=TrendAwareController)
    comparison = dbench.compare(nominal, faulty)
    print("\nwith the methane readings lost for 300 s (same controller, matched pair):")
    print("  fault evidence          :", faulty.faults.summary()[0])
    print("  first observed difference per component:", {k: v["first_time_s"] for k, v in comparison.by_node().items()})
    print("  interlock inhibited for :", faulty.details["interlock"]["inhibit_steps"], "steps (the interlock is independent of any controller)")
    print("\nThe controller logic, its rate limit and its states are defined in this file. DependBench ran it and reports what happened.")


if __name__ == "__main__":
    main()
