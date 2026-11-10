"""Analysis of the calibration study: counts with sampling uncertainty, failure
causes, conditional comparisons, trade-offs among qualified designs, repeated
qualification. Reads <out>/<space>/designs.jsonl, writes <out>/analysis/<space>_*.

    python3 examples/design_space_calibration_report.py --out test_runs/calibration --spaces original calibrated_v1
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

Q1_SCALE, Q2_SCALE = 1.0, 0.005   # the component scales used by the rules (methane %, m^3/s)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, max(0.0, c - h), min(1.0, c + h))


def fmt_rate(k, n):
    p, lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * p:.0f} % [{100 * lo:.0f}, {100 * hi:.0f}]" if n else "–"


def load(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def failure_cause(rec):
    """First failing condition under the strict rule, in the order the gates are applied."""
    r = rec["rules"]
    rows = rec["rows"]
    nom = [x for x in rows if x["kind"] == "nominal"]; fau = [x for x in rows if x["kind"] == "fault"]
    if any(x["hard"] for x in nom):
        return "P1a hard violation (nominal)"
    if any(x["b"] is None for x in nom) and not any(x["b"] is not None and x["b"] < 0 for x in nom):
        return "P1b undefined (no demand instance)"
    if any(x["b"] is not None and x["b"] < 0 for x in nom):
        return "P1b fails (service late)"
    if any(x["hard"] for x in fau):
        return "P2a hard violation (fault injection)"
    if any(x["b"] is not None and x["b"] < 0 for x in fau):
        return "P2b fails (service under fault)"
    if any(x["b"] is None for x in fau):
        return "P2b undefined (some fault contexts)"
    if r["qualified_strict"]:
        return "qualified"
    return "other"


def hard_fault_types(recs):
    c = Counter()
    for rec in recs:
        for x in rec["rows"]:
            if x["kind"] == "fault" and x["hard"]:
                c[x["fault_type"]] += 1
    return c


def binned(recs, key, edges, outcome):
    """outcome(rec) in {True, False, None}; rate of True among defined, and undefined share, per bin."""
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        rs = [r for r in recs if lo <= r["decisions"][key] < hi]
        vals = [outcome(r) for r in rs]
        defined = [v for v in vals if v is not None]
        out.append({"bin": f"[{lo:g}, {hi:g})", "n": len(rs), "pass_rate": fmt_rate(sum(defined), len(defined)) if defined else "–",
                    "undefined": fmt_rate(sum(v is None for v in vals), len(vals)) if vals else "–"})
    return out


def p1b_outcome(rec):
    nom = [x for x in rec["rows"] if x["kind"] == "nominal"]
    bs = [x["b"] for x in nom]
    if any(b is not None and b < 0 for b in bs):
        return False
    if all(b is None for b in bs):
        return None
    return True


def p2a_ok(rec):
    return not any(x["hard"] for x in rec["rows"] if x["kind"] == "fault")


def p2b_outcome(rec):
    fau = [x for x in rec["rows"] if x["kind"] == "fault"]
    bs = [x["b"] for x in fau]
    if any(b is not None and b < 0 for b in bs):
        return False
    if all(b is None for b in bs):
        return None
    return True


def analyse(space, recs, out: Path):
    samples = [r for r in recs if not r["label"].startswith("control:")]
    controls = [r for r in recs if r["label"].startswith("control:")]
    n = len(samples)
    lines = [f"## Results — design space `{space}`", "", f"Sampled designs: {n} (plus {len(controls)} controls, reported separately). "
             f"Executions: {sum(r['executions'] + r.get('characterisation', {}).get('executions', 0) + r.get('repeat', {}).get('executions', 0) for r in recs)}; "
             f"wall time {sum(r['seconds'] for r in recs) / 60:.0f} min for the qualification campaigns.", ""]
    # --- A. counts
    qs = sum(r["rules"]["qualified_strict"] for r in samples); qv = sum(r["rules"]["qualified_vacuous"] for r in samples)
    lines += ["### A. How many designs qualify?", "", "| criterion | rate (Wilson 95 % CI) |", "|---|---|",
              f"| qualified, strict rule (undefined P1b/P2b cannot qualify) | {fmt_rate(qs, n)} |",
              f"| qualified, vacuous rule (undefined service obligation = satisfied, coverage 0) | {fmt_rate(qv, n)} |",
              f"| P1a satisfied on every nominal execution | {fmt_rate(sum(not any(x['hard'] for x in r['rows'] if x['kind']=='nominal') for r in samples), n)} |",
              f"| P1b defined and satisfied | {fmt_rate(sum(p1b_outcome(r) is True for r in samples), n)} |",
              f"| P1b undefined on every nominal execution | {fmt_rate(sum(p1b_outcome(r) is None for r in samples), n)} |",
              f"| P2a: no hard violation under any injected fault | {fmt_rate(sum(p2a_ok(r) for r in samples), n)} |",
              f"| P2b satisfied wherever defined (and defined somewhere) | {fmt_rate(sum(p2b_outcome(r) is True for r in samples), n)} |",
              f"| any hard methane-safety violation (nominal or fault) | {fmt_rate(sum(r['hard'] for r in samples), n)} |", ""]
    lines += ["Per structural subspace (strict / vacuous):", "", "| subspace | n | qualified strict | qualified vacuous | hard violation |", "|---|---|---|---|---|"]
    by_sub = defaultdict(list)
    for r in samples:
        by_sub[r["subspace"]].append(r)
    for sub, rs in sorted(by_sub.items()):
        lines.append(f"| {sub} | {len(rs)} | {fmt_rate(sum(x['rules']['qualified_strict'] for x in rs), len(rs))} | "
                     f"{fmt_rate(sum(x['rules']['qualified_vacuous'] for x in rs), len(rs))} | {fmt_rate(sum(x['hard'] for x in rs), len(rs))} |")
    # --- B. causes
    causes = Counter(failure_cause(r) for r in samples)
    lines += ["", "### B. Why do designs fail? (first failing gate, strict rule)", "", "| cause | designs |", "|---|---|"]
    for c, k in causes.most_common():
        lines.append(f"| {c} | {fmt_rate(k, n)} |")
    hf = hard_fault_types(samples)
    lines += ["", "Fault types producing hard violations (executions, over all sampled designs): " + ", ".join(f"{k} {v}" for k, v in hf.most_common()) + ".", ""]
    lines += ["P1b versus the high-water threshold (nominal executions):", "", "| water_high | n | P1b satisfied among defined | P1b undefined |", "|---|---|---|---|"]
    edges = [1.5, 1.8, 1.9, 1.95, 2.0, 2.05, 2.1, 2.3, 2.61]
    for b in binned(samples, "water_high", edges, p1b_outcome):
        lines.append(f"| {b['bin']} | {b['n']} | {b['pass_rate']} | {b['undefined']} |")
    lines += ["", "P1b versus the methane release threshold (nominal executions, designs with water_high in [1.9, 2.1) only):", "",
              "| methane_release | n | P1b satisfied among defined | P1b undefined |", "|---|---|---|---|"]
    mid = [r for r in samples if 1.9 <= r["decisions"]["water_high"] < 2.1]
    for b in binned(mid, "methane_release", [0.3, 0.45, 0.55, 0.6, 0.7, 0.81], p1b_outcome):
        lines.append(f"| {b['bin']} | {b['n']} | {b['pass_rate']} | {b['undefined']} |")
    lines += ["", "P2a (no hard violation under injected faults) by interlock and methane-sensor variant:", "", "| interlock | methane sensor | n | P2a ok |", "|---|---|---|---|"]
    for il in ("none", "local"):
        for sv in ("basic", "precise"):
            rs = [r for r in samples if r["decisions"]["methane_interlock"] == il and r["decisions"]["methane_sensor_model"] == sv]
            lines.append(f"| {il} | {sv} | {len(rs)} | {fmt_rate(sum(p2a_ok(r) for r in rs), len(rs))} |")
    lines += ["", "P1a (nominal) by controller inhibit threshold and methane-sensor variant:", "", "| methane_inhibit | sensor | n | P1a ok |", "|---|---|---|---|"]
    for lo, hi in ((0.6, 0.75), (0.75, 0.85), (0.85, 0.96)):
        for sv in ("basic", "precise"):
            rs = [r for r in samples if lo <= r["decisions"]["methane_inhibit"] < hi and r["decisions"]["methane_sensor_model"] == sv]
            ok = sum(not any(x["hard"] for x in r["rows"] if x["kind"] == "nominal") for r in rs)
            lines.append(f"| [{lo:g}, {hi:g}) | {sv} | {len(rs)} | {fmt_rate(ok, len(rs))} |")
    lines += ["", "P2b (service under injected faults) by communication topology, among designs with P2a ok and P1b defined:", "", "| topology | n | P2b satisfied | P2b undefined |", "|---|---|---|---|"]
    for tp in ("independent", "shared"):
        rs = [r for r in samples if r["decisions"]["comm_topology"] == tp and p2a_ok(r) and p1b_outcome(r) is not None]
        vals = [p2b_outcome(r) for r in rs]
        lines.append(f"| {tp} | {len(rs)} | {fmt_rate(sum(v is True for v in vals), len(rs))} | {fmt_rate(sum(v is None for v in vals), len(rs))} |")
    p2b_fail = Counter(); p2b_undef = Counter()
    for r in samples:
        if not p2a_ok(r):
            continue
        for x in r["rows"]:
            if x["kind"] == "fault" and x["b"] is not None and x["b"] < 0:
                p2b_fail[x["fault_type"]] += 1
            elif x["kind"] == "fault" and x["b"] is None:
                p2b_undef[x["fault_type"]] += 1
    lines += ["", "P2b failures by fault type (executions, designs with P2a ok): " + (", ".join(f"{k} {v}" for k, v in p2b_fail.most_common()) or "none") + ".",
              "P2b undefined by fault type (executions, designs with P2a ok): " + (", ".join(f"{k} {v}" for k, v in p2b_undef.most_common()) or "none") + ".", ""]
    # --- C. trade-offs
    qual = [r for r in samples if r["rules"]["qualified_vacuous"]]
    lines += ["", f"### C. Trade-offs among qualified designs (vacuous rule, n = {len(qual)}; strict-rule subset n = {sum(r['rules']['qualified_strict'] for r in qual)})", ""]
    if qual:
        def col(rs, f):
            v = [f(r) for r in rs]; v = [x for x in v if x is not None]
            return (f"{np.mean(v):.3f} [{np.min(v):.3f}, {np.max(v):.3f}]" if v else "–")
        lines += ["| quantity | mean [min, max] |", "|---|---|",
                  f"| reward total | {col(qual, lambda r: r['reward']['total'])} |",
                  f"| service value | {col(qual, lambda r: r['reward']['service_value'])} |",
                  f"| operation cost | {col(qual, lambda r: r['reward']['operation_cost'])} |",
                  f"| architecture cost | {col(qual, lambda r: r['reward']['architecture_cost'])} |",
                  f"| P3 margin (m), mean over realisations | {col(qual, lambda r: np.mean([x['margin'] for x in r.get('characterisation', {}).get('P3', []) if x['margin'] is not None]) if r.get('characterisation') else None)} |",
                  f"| P4 design level (s) | {col(qual, lambda r: r['p4_design'])} |",
                  f"| q1 (normalised) | {col(qual, lambda r: r['rules']['q1']['vacuous'])} |",
                  f"| q2 (normalised) | {col(qual, lambda r: r['rules']['q2']['vacuous'])} |", ""]
        lines += ["By subspace:", "", "| subspace | n qualified | reward mean | P3 mean | P4 mean | arch. cost mean |", "|---|---|---|---|---|---|"]
        for sub in sorted(by_sub):
            rs = [r for r in qual if r["subspace"] == sub]
            if not rs:
                lines.append(f"| {sub} | 0 | – | – | – | – |"); continue
            p3s = [np.mean([x["margin"] for x in r["characterisation"]["P3"] if x["margin"] is not None]) for r in rs if r.get("characterisation")]
            lines.append(f"| {sub} | {len(rs)} | {np.mean([r['reward']['total'] for r in rs]):.2f} | {np.mean(p3s) if p3s else float('nan'):.3f} | "
                         f"{np.mean([r['p4_design'] for r in rs if r['p4_design'] is not None]):.0f} | {np.mean([r['reward']['architecture_cost'] for r in rs]):.2f} |")
        lines += ["", "By component variant among qualified designs (reward mean / P4 mean / n):", ""]
        for key in ("pump_model", "link_model", "water_sensor_model", "methane_sensor_model"):
            parts = []
            for opt in sorted({r["decisions"][key] for r in qual}):
                rs = [r for r in qual if r["decisions"][key] == opt]
                parts.append(f"{opt}: {np.mean([r['reward']['total'] for r in rs]):.2f} / {np.mean([r['p4_design'] for r in rs if r['p4_design'] is not None]):.0f} / {len(rs)}")
            lines.append(f"- {key}: " + "; ".join(parts))
        p3_all = [x["margin"] for r in qual for x in r.get("characterisation", {}).get("P3", []) if x["margin"] is not None]
        lines += ["", f"P3 margins over all qualified designs and realisations: {sum(m >= 0 for m in p3_all)}/{len(p3_all)} satisfied at ε3 = 0.5 m; "
                  f"range [{min(p3_all):.2f}, {max(p3_all):.2f}] m." if p3_all else "P3: no characterisation available.",
                  f"P4 design level: {sum(r['p4_design'] is not None and r['p4_design'] >= 0 for r in qual)}/{len(qual)} satisfied at ε4 = 300 s; "
                  f"{sum(r['p4_design'] is not None and r['p4_design'] >= 299.9 for r in qual)} saturated at ε4 (no extra loss under any campaign fault).", ""]
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
            subs = sorted(by_sub)
            markers = {"comm_topology=independent|methane_interlock=none": "o", "comm_topology=shared|methane_interlock=none": "s",
                       "comm_topology=independent|methane_interlock=local": "^", "comm_topology=shared|methane_interlock=local": "D"}
            for sub in subs:
                rs = [r for r in qual if r["subspace"] == sub]
                if not rs:
                    continue
                rw = [r["reward"]["total"] for r in rs]
                p3 = [np.mean([x["margin"] for x in r["characterisation"]["P3"] if x["margin"] is not None]) if r.get("characterisation") else np.nan for r in rs]
                p4 = [r["p4_design"] if r["p4_design"] is not None else np.nan for r in rs]
                axes[0].scatter(rw, p3, marker=markers.get(sub, "o"), label=sub.replace("comm_topology=", "").replace("methane_interlock=", "interlock "), alpha=0.75)
                axes[1].scatter(rw, p4, marker=markers.get(sub, "o"), alpha=0.75)
            axes[0].set_xlabel("reward (client value)"); axes[0].set_ylabel("P3 margin (m), mean over realisations"); axes[0].axhline(0, color="#999", lw=0.8)
            axes[1].set_xlabel("reward (client value)"); axes[1].set_ylabel("P4 design level (s)"); axes[1].axhline(0, color="#999", lw=0.8)
            axes[0].legend(fontsize=7); fig.suptitle(f"Qualified designs ({space}, vacuous rule, n = {len(qual)})"); fig.tight_layout()
            fig.savefig(out / f"{space}_tradeoffs.png", dpi=150); plt.close(fig)
            lines.append(f"Figure: `analysis/{space}_tradeoffs.png` (reward vs P3 and vs P4 by subspace).")
        except Exception as e:
            lines.append(f"(figure not produced: {e})")
    else:
        lines.append("No qualified design under either rule: no trade-off analysis is possible.")
    # --- D. repeats
    rep = [r for r in samples if r.get("repeat")]
    q_init = [r for r in rep if r["rules"]["qualified_vacuous"]]
    retained = [r for r in q_init if r["repeat"]["rules"]["qualified_vacuous"]]
    lines += ["", f"### D. Repeated qualification on realisations {rep[0]['repeat']['seeds'] if rep else '–'} (designs qualified or near the boundary on the first two)", ""]
    if q_init:
        lines += [f"- Qualified on realisations [1, 2] (vacuous rule): {len(q_init)}; still qualified on the repeat: {fmt_rate(len(retained), len(q_init))}.",
                  f"- Strict rule: {sum(r['rules']['qualified_strict'] for r in rep)} initially, {sum(r['rules']['qualified_strict'] and r['repeat']['rules']['qualified_strict'] for r in rep)} retained."]
        lost = [r for r in q_init if not r["repeat"]["rules"]["qualified_vacuous"]]
        reasons = Counter(("hard violation" if r["repeat"]["hard"] else "service (P1b/P2b)" if (r["repeat"]["rules"]["q1"]["vacuous"] or 0) < 0 or (r["repeat"]["rules"]["q2"]["vacuous"] or 0) < 0 else "undefined") for r in lost)
        lines.append("- Lost on repeat by cause: " + (", ".join(f"{k} {v}" for k, v in reasons.items()) if lost else "none") + ".")
        d1 = [r["repeat"]["rules"]["q1"]["vacuous"] - r["rules"]["q1"]["vacuous"] for r in q_init if r["repeat"]["rules"]["q1"]["vacuous"] is not None and r["rules"]["q1"]["vacuous"] is not None]
        d2 = [r["repeat"]["rules"]["q2"]["vacuous"] - r["rules"]["q2"]["vacuous"] for r in q_init if r["repeat"]["rules"]["q2"]["vacuous"] is not None and r["rules"]["q2"]["vacuous"] is not None]
        if d1:
            lines.append(f"- Change of the normalised margins on repeat: q1 mean {np.mean(d1):+.3f} (min {np.min(d1):+.3f}), q2 mean {np.mean(d2):+.3f} (min {np.min(d2):+.3f}).")
    else:
        lines.append("No design qualified on the first two realisations; repeats were run for near-boundary designs only: "
                     f"{len(rep)} designs, {sum(r['repeat']['rules']['qualified_vacuous'] for r in rep)} qualified on the repeat.")
    # --- controls
    lines += ["", "### Controls (reference designs)", "", "| control | strict | vacuous | hard | q1 | q2 | reward | P4 |", "|---|---|---|---|---|---|---|---|"]
    for r in controls:
        lines.append(f"| {r['label'][8:]} | {r['rules']['qualified_strict']} | {r['rules']['qualified_vacuous']} | {r['hard']} | "
                     f"{r['rules']['q1']['vacuous']:+.3f} | {r['rules']['q2']['vacuous']:+.3f} | {r['reward']['total']:.2f} | {r['p4_design']} |")
    summary = {"space": space, "n": n, "qualified_strict": qs, "qualified_vacuous": qv, "hard": sum(r["hard"] for r in samples),
               "causes": dict(causes), "hard_fault_types": dict(hf), "by_subspace": {s: {"n": len(rs), "strict": sum(x["rules"]["qualified_strict"] for x in rs),
               "vacuous": sum(x["rules"]["qualified_vacuous"] for x in rs)} for s, rs in by_sub.items()},
               "retention": (len(retained), len(q_init))}
    (out / f"{space}_summary.json").write_text(json.dumps(summary, indent=1))
    (out / f"{space}_results.md").write_text("\n".join(lines) + "\n")
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="test_runs/calibration"); ap.add_argument("--spaces", nargs="+", default=["original", "calibrated_v1"])
    a = ap.parse_args(argv)
    base = Path(a.out); out = base / "analysis"; out.mkdir(parents=True, exist_ok=True)
    for space in a.spaces:
        p = base / space / "designs.jsonl"
        if not p.exists():
            print("missing", p); continue
        s = analyse(space, load(p), out)
        print(json.dumps(s))


if __name__ == "__main__":
    main()
