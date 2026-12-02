function ok = v07_pair()
%V07_PAIR  A matched pair shares its environment exactly.
fid = vopen('v07_pair', 'V07  Matched pair: the same environment without and with faults');
ok = true;
arch = dependbench_architecture('methane_interlock', 'local');
cond = dependbench_conditions('scenario', 'high_methane', 'horizon_s', 3600);
f = [dependbench_fault('ventilation.available', 'Network: Package drop', 0, 'Deterministic', 900, 'Constant time', 600), ...
     dependbench_fault('pump.capacity_m3_s', 'Network: Package drop', 0.01, 'Failure probability', 0.002, 'Mean Time To Repair', 120)];
p = run_dependbench_pair(arch, cond, f, 7);
vprint(fid, 'Scenario high_methane, seed 7, 3600 s, interlock present. Faults: ventilation unavailable 900..1500 s; random loss of half the pump capacity.\n');
vprint(fid, 'Environment drawn once: initial level %.4f m, initial methane %.4f %%, %d surges, %d release events.\n\n', p.exogenous.initial_level_m, p.exogenous.initial_methane_pct, ...
    size(p.exogenous.surges, 1), height(p.exogenous.releases));
names = fieldnames(p.shared);
for i = 1:numel(names), ok = vcheck(fid, p.shared.(names{i}), 'identical in both executions: %s', strrep(names{i}, '_', ' ')) && ok; end
% the sensors' noise: reading minus the true value at the sampling instant, in both executions
for s = {'water_sensor__reading_m', 'sump__level_m'; 'methane_sensor__reading_pct', 'methane__concentration_pct'; 'interlock_sensor__reading_pct', 'methane__concentration_pct'}'
    na = noise_of(p.nominal, s{1}, s{2}); nb = noise_of(p.faulty, s{1}, s{2});
    vprint(fid, '  %s: %d samples, noise standard deviation %.4f, largest difference between the two executions %.3g\n', strrep(s{1}, '__', '.'), numel(na), std(na), max(abs(na - nb)));
    ok = vcheck(fid, numel(na) == numel(nb) && max(abs(na - nb)) < 1e-12, 'the same noise at every sample, although the true values differ') && ok;
end
ok = vcheck(fid, all(p.faulty.faults.activated) && p.nominal.metrics.faults_activated == 0, 'faults active in the faulty execution only') && ok;
d = p.metric_differences;
vprint(fid, '\nWhat differs (faulty - nominal):\n');
for i = 1:height(d)
    if d.difference(i) ~= 0, vprint(fid, '  %-36s %12.5g -> %12.5g\n', d.metric{i}, d.nominal(i), d.faulty(i)); end
end
dc = p.faulty.signals.methane__concentration_pct.values - p.nominal.signals.methane__concentration_pct.values;
tc = p.nominal.signals.methane__concentration_pct.time;
vprint(fid, '  methane concentration: identical up to %g s, then up to %.3f %% higher in the faulty execution\n', tc(find(dc ~= 0, 1) - 1), max(dc));
ok = vcheck(fid, all(dc(tc <= 900) == 0) && max(dc) > 0.1, 'the two executions are identical until the first fault acts and differ afterwards') && ok;

vprint(fid, '\nThe pair is repeatable: the same call again\n');
p2 = run_dependbench_pair(arch, cond, f, 7);
ok = vcheck(fid, isequal(p.faulty.signals.sump__level_m.values, p2.faulty.signals.sump__level_m.values) && isequal(p.faulty.signals.methane__concentration_pct.values, p2.faulty.signals.methane__concentration_pct.values) ...
    && isequal(p.faulty.fault_flags.pump__capacity_m3_s.flag, p2.faulty.fault_flags.pump__capacity_m3_s.flag), 'identical levels, concentrations and fault activations') && ok;
p3 = run_dependbench_pair(arch, cond, f, 8);
ok = vcheck(fid, ~isequal(p.nominal.signals.sump__inflow_total_m3_s.values, p3.nominal.signals.sump__inflow_total_m3_s.values), 'another seed gives another environment') && ok;

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV07 %s\n', word);
fclose(fid);
end

function n = noise_of(result, reading, truth)
r = result.signals.(reading); x = result.signals.(truth);
[~, where] = ismember(r.sampled_at, x.time);
n = r.values - x.values(where);
end
