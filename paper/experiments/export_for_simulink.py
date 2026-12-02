"""Write the transfer files for the Simulink implementation (specification section 14).

    python paper/experiments/export_for_simulink.py

Three architectures from the campaign: the lowest objective found (A2), the representative without an interlock
(A5) and one with an interlock and independent sensing links (A3). Condition high_methane, seeds 1001 to 1016 (the
environment of each seed is written into the file, so Simulink runs exactly the environments Python generated).
Files: fault-free; loss of pump commands (F2); loss of sensing communication (F1, one file per architecture, because
the affected link depends on the topology); and one noise-free fault-free execution per architecture (seed 1001).
Each file also carries what the Python implementation obtained for the same architectures, environments and faults.
Then, in MATLAB:  run('paper/experiments/run_simulink_transfer.m')
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402
from dependbench.adapters.simulink import export_transfer  # noqa: E402

QUIET = {"water_sensor.noise_std_m": 0.0, "methane_sensor.noise_std_pct": 0.0, "interlock_sensor.noise_std_pct": 0.0}
CHOSEN = {"A2": "lowest objective found in the exploration", "A5": "representative architecture without a local methane interlock",
          "A3": "architecture with a local methane interlock and independent sensing links"}

if __name__ == "__main__":
    cfg = ev.load_config()
    out = ev.data_dir(cfg, "simulink")
    selected = {e["label"]: e for e in json.loads((ev.data_dir(cfg, "reevaluation") / "selection.json").read_text())["selected"]}
    archs = {label: ev.architecture(selected[label]["decisions"], cfg) for label in CHOSEN}
    conditions = {"scenario": "high_methane", "horizon_s": cfg["horizon_s"]}
    seeds = list(range(1001, 1017))
    w = cfg["fault_window"]

    def common(point, name):
        return {"schema": "dependbench-common-faults-1", "faults": [{"name": name, "point": point, "kind": "absent", "start_s": w["start_s"], "duration_s": w["duration_s"]}]}
    files = {"F0": export_transfer(out / "transfer_F0.json", archs, conditions, seeds, None, reference=True),
             "F2": export_transfer(out / "transfer_F2.json", archs, conditions, seeds, common("command_link.message", "F2"), reference=True)}
    for label, arch in archs.items():
        point = cfg["fault_scenarios"]["F1"]["faults"][0]["point"][arch.comm_topology]
        files[f"F1_{label}"] = export_transfer(out / f"transfer_F1_{label}.json", {label: arch}, conditions, seeds, common(point, "F1"), reference=True)
    files["noise_free"] = export_transfer(out / "transfer_noise_free.json", {label: arch.replace(overrides=QUIET) for label, arch in archs.items()},
                                          conditions, [1001], None, reference=True)
    (out / "transfer_manifest.json").write_text(json.dumps({
        "architectures": {label: {"why": CHOSEN[label], "architecture_id": archs[label].architecture_id, "decisions": selected[label]["decisions"]} for label in CHOSEN},
        "condition": conditions, "seeds": seeds, "fault_window": w, "noise_free_overrides": QUIET,
        "files": {k: Path(v).name for k, v in files.items()}, "provenance": ev.provenance()}, indent=1))
    for k, v in files.items():
        print(k, Path(v).name, f"{Path(v).stat().st_size / 1e6:.1f} MB")
