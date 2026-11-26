"""Read-only look at stored traces of the 2026-07-12 batch to see how the pump-side
faults showed up in practice (command dropped to zero; noise on the pump flow).

Idea: the plant noise blocks have fixed seeds, so at a given time step every run has the
same water-level increment as long as the pump command is 1 and no fault is active.
Deviations from the across-run median increment are fault episodes.

Usage: python3 -I trace_faults.py <package_dir> <first_run> <last_run>
"""
import sys, os, json, glob, statistics as st

pkg, r0, r1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
traces = []
for r in range(r0, r1 + 1):
    rd = glob.glob(os.path.join(pkg, 'runs', 'run_%02d_seed_*' % r))[0]
    recs = [json.loads(l) for l in open(os.path.join(rd, 'evaluation_records.jsonl'))]
    for rec in recs:
        tp = os.path.join(rd, rec['trace_reference'])
        s = json.load(open(tp))['signals']
        w = s['waterLevel']['values']
        p = s['pumpOn']['values']
        dw = [w[i + 1] - w[i] for i in range(len(w) - 1)]
        traces.append({'dv': rec['design_vector'], 'dw': dw, 'p': p, 'id': rec['record_id'], 'w0': w[10]})
print('traces loaded:', len(traces))
print('water level at t=1.0 s across traces: min %.6f max %.6f' % (min(t['w0'] for t in traces), max(t['w0'] for t in traces)))
n = len(traces[0]['dw'])

# increments with the pump commanded off must be identical across runs if the inflow noise is repeatable
spread_off = []
for i in range(20, n):
    vals = [t['dw'][i] for t in traces if not t['p'][i] and not t['p'][i + 1] and not t['p'][i - 1]]
    if len(vals) > 3:
        spread_off.append(max(vals) - min(vals))
print('pump commanded off: steps compared %d, largest across-run spread of the level increment %.3g' % (len(spread_off), max(spread_off)))

# nominal increment with pump on = across-run median
med = [None] * n
for i in range(20, n):
    vals = [t['dw'][i] for t in traces if t['p'][i] and t['p'][i + 1] and t['p'][i - 1]]
    if len(vals) >= 9:
        med[i] = st.median(vals)

rows = []
for t in traces:
    dev = [False] * n
    for i in range(20, n):
        if med[i] is not None and t['p'][i] and t['p'][i + 1] and t['p'][i - 1]:
            dev[i] = abs(t['dw'][i] - med[i]) > 1e-7
    eps = []
    i = 20
    while i < n:
        if dev[i]:
            j = i
            while j + 1 < n and dev[j + 1]:
                j += 1
            seg = [t['dw'][k] - med[k] for k in range(i, j + 1)]
            # a dropped command gives a residual that is constant within each whole second; noise changes every 0.1 s
            changes = sum(1 for a, b in zip(seg, seg[1:]) if abs(a - b) > 1e-7)
            kind = 'noise' if len(seg) > 2 and changes > len(seg) / 2 else 'drop_or_short'
            eps.append((i / 10.0, (j - i + 1) / 10.0, kind, st.mean(seg)))
            i = j + 1
        else:
            i += 1
    on_time = sum(1 for i in range(20, n) if med[i] is not None and t['p'][i] and t['p'][i + 1] and t['p'][i - 1]) / 10.0
    rows.append((t['dv'], on_time, eps))

def summarise(kind, depidx, recidx, label):
    print('\n== %s episodes (observable only while the pump command is 1) ==' % label)
    by_dep, by_rec = {}, {}
    for dv, on_time, eps in rows:
        e = [x for x in eps if x[2] == kind]
        d = by_dep.setdefault(dv[depidx], [0, 0.0])
        d[0] += len(e); d[1] += on_time
        for x in e:
            by_rec.setdefault(dv[recidx], []).append(x[1])
    print(' level of the Dep variable -> episodes per second of pump-on time (and per 0.1 s step)')
    for k in sorted(by_dep):
        c, tt = by_dep[k]
        if tt > 0:
            print('   Dep=%2d: %4d episodes in %8.0f s  -> %.5f per s, %.6f per step' % (k, c, tt, c / tt, c / tt / 10))
    print(' level of the Rec variable -> observed episode length in s (count, mean, sd, min, max, share exactly 5.0 s, share exactly 1.0 s)')
    for k in sorted(by_rec):
        v = by_rec[k]
        print('   Rec=%2d: n=%4d mean=%.2f sd=%.2f min=%.1f max=%.1f  ==5.0: %.2f  ==1.0: %.2f  ==1.1: %.2f' % (
            k, len(v), st.mean(v), st.pstdev(v), min(v), max(v),
            sum(1 for x in v if abs(x - 5.0) < 1e-6) / len(v), sum(1 for x in v if abs(x - 1.0) < 1e-6) / len(v), sum(1 for x in v if abs(x - 1.1) < 1e-6) / len(v)))

summarise('drop_or_short', 0, 3, 'constant-offset (command dropped to 0; design variables controlDep / controlRec)')
summarise('noise', 1, 4, 'fast-varying (noise on pump flow; design variables pumpDep / pumpRec)')
allk = {}
for dv, on_time, eps in rows:
    for x in eps:
        allk.setdefault(x[2], []).append(x[1])
for k, v in allk.items():
    n_all = len(v)
    def share(lo, hi):
        return sum(1 for x in v if lo - 1e-6 <= x <= hi + 1e-6)
    print('\nlengths of %s episodes (n=%d): <=0.2 s: %d | 0.3-0.9 s: %d | 1.0 s: %d | 1.1-4.9 s: %d | 5.0 s: %d | 5.1-9.9 s: %d | 10.0 s: %d | >10 s: %d' % (
        k, n_all, share(0, 0.2), share(0.3, 0.9), share(1.0, 1.0), share(1.1, 4.9), share(5.0, 5.0), share(5.1, 9.9), share(10.0, 10.0), share(10.1, 1e9)))
