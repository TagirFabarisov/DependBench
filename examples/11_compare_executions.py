"""11 - Compare a matched pair of executions: when the fault was active, when it modified a value, where and when
the behaviour was observed to differ, and what the structure of the architecture makes reachable.

    python examples/11_compare_executions.py [--quick]

These four kinds of information are reported separately. An observed difference is an observation about two
traces and reachability is a property of the wiring; neither is presented as proof of cause.
"""
import argparse

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="a shorter execution")
    a = p.parse_args()
    onset, duration = (600.0, 300.0) if a.quick else (2400.0, 600.0)
    cond = dbench.Conditions(scenario="high_methane", horizon_s=1800.0 if a.quick else 7200.0)
    arch = dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(onset), ConstantTime(duration), name="readings lost")}
    nominal, faulty = dbench.simulate_pair(arch, faults, cond, seed=23, record="all")
    c = dbench.compare(nominal, faulty)
    print(c)
    print("matched on:", {k: v for k, v in c.matched.items()})

    f = c.faults["readings lost"]
    print("\n1. fault activation      :", f["intervals"], "s, at point", f["point"], f"({f['source_node']} -> {f['destination_node']})")
    print("2. direct modification   :", f["modified_count"], "values, first at", f["first_modified_s"], "s; the fault's tag reached", f["tag_reached_nodes"])

    print("\n3. observed difference between the two executions (first time per signal):")
    for s in c.diverging():
        extra = []
        if s.missing_in_b:
            extra.append(f"{len(s.missing_in_b)} samples absent in the faulty execution")
        if s.changed_samples:
            extra.append(f"{len(s.changed_samples)} samples with another value")
        if s.max_abs_difference is not None:
            extra.append(f"largest difference {s.max_abs_difference:.3g} {s.unit or ''}".strip())
        print(f"   {s.first_time_s:8.1f} s  {s.name:32s} [{s.node}]  {'; '.join(extra)}")
    print("   signals that do not differ:", len(c.identical()), "e.g.", c.identical()[:4])
    print("   per component:", {k: v["first_time_s"] for k, v in c.by_node().items()})

    print("\n4. structural connectivity from the injection point (connections on the shortest directed path):")
    for row in c.structure("readings lost")["nodes"]:
        reach = "not reachable" if not row["reachable"] else f"{row['connections_from_point']} connection(s)"
        seen = "no difference observed" if row["divergence_first_time_s"] is None else f"differs from {row['divergence_first_time_s']:.1f} s"
        print(f"   {row['node']:26s} {reach:18s} {seen}")

    # the held value of an event-sampled signal: what the controller was holding, how old it was, whether it was new
    cols = dbench.aligned(faulty, ["controller.methane_input_pct"], status=True)
    i = int((onset + duration / 2) - 1)
    print(f"\nat t = {cols['time_s'][i]:.0f} s the controller holds a methane reading of {cols['controller.methane_input_pct'][i]:.3f} %, "
          f"{cols['controller.methane_input_pct.age_s'][i]:.1f} s old, newly delivered: {bool(cols['controller.methane_input_pct.new'][i])}")
    tolerant = dbench.compare(nominal, faulty, tolerances={"sump.level_m": (0.5, 0.0)})
    print("with a tolerance of 0.5 m on the water level, sump.level_m differs:", tolerant.signals["sump.level_m"].differs)
    print("\nThe comparison describes two traces and the wiring. Deciding what caused what, and whether it matters, is the user's.")


if __name__ == "__main__":
    main()
