function ok = v02_balances()
%V02_BALANCES  Water and methane balances close.
fid = vopen('v02_balances', 'V02  Water and methane balances');
ok = true;
vprint(fid, 'water residual   = area x (final - initial level) - (incoming - removed)\n');
vprint(fid, 'methane residual = volume x (final - initial fraction) - (emitted - exhausted)\n');
vprint(fid, 'The four totals are integrated by their own integrators; the residuals compare them with the states.\n\n');
cases = {'nominal, seed 1', dependbench_architecture(), dependbench_conditions(), 1; ...
         'high_demand, seed 2', dependbench_architecture(), dependbench_conditions('scenario', 'high_demand'), 2; ...
         'high_methane with interlock and large pump, seed 3', dependbench_architecture('methane_interlock', 'local', 'pump', 'large'), dependbench_conditions('scenario', 'high_methane'), 3; ...
         'low_demand, slow shared link, seed 4', dependbench_architecture('comm_topology', 'shared', 'link', 'slow'), dependbench_conditions('scenario', 'low_demand'), 4};
for i = 1:size(cases, 1)
    r = run_dependbench(cases{i, 2}, cases{i, 3}, [], cases{i, 4});
    m = r.metrics;
    vprint(fid, '%s (7200 s)\n', cases{i, 1});
    vprint(fid, '  water:   incoming %.4f m3, removed %.4f m3, level %.4f -> %.4f m, residual %.3g m3\n', m.water_incoming_m3, m.water_removed_m3, ...
        r.signals.sump__level_m.values(1), m.final_water_level_m, m.water_balance_residual_m3);
    vprint(fid, '  methane: emitted %.4f m3, exhausted %.4f m3, %.4f -> %.4f %%, residual %.3g m3\n', m.methane_emitted_m3, m.methane_exhausted_m3, ...
        r.signals.methane__concentration_pct.values(1), m.final_methane_pct, m.methane_mass_balance_residual_m3);
    expected_in = sum(r.exogenous.inflow_m3_s) * r.exogenous.dt + sum(r.exogenous.surge_m3);
    vprint(fid, '  water incoming against the environment given to the model: %.3g m3 difference\n', m.water_incoming_m3 - expected_in);
    ok = vcheck(fid, abs(m.water_balance_residual_m3) < 1e-9, 'water residual below 1e-9 m3') && ok;
    ok = vcheck(fid, abs(m.methane_mass_balance_residual_m3) < 1e-9, 'methane residual below 1e-9 m3') && ok;
    ok = vcheck(fid, abs(m.water_incoming_m3 - expected_in) < 1e-9, 'all generated inflow and surges entered the sump') && ok;
    ok = vcheck(fid, abs(m.ventilation_air_volume_m3 - 0.9 * 7200) < 1e-6, 'air volume = rated flow x time (%.10g m3; difference %.2g m3 from the summation of 14400 steps)', m.ventilation_air_volume_m3, m.ventilation_air_volume_m3 - 6480) && ok;
end

vprint(fid, '\nDry sump: command forced ON from 20 s (fault at controller.command), initial level 0.3 m, inflow 0.002 m3/s\n');
f = dependbench_fault('controller.command', 'Network: Package drop', 1, 'Deterministic', 20, 'Infinite time', 0);
arch = varch('command_stale_policy', 'hold_last');
r = run_dependbench(arch, vcond(1200, 0.3, 0.002), f, 1);
[t, level] = dependbench_signal(r, 'sump.level_m'); [~, d] = dependbench_signal(r, 'pump.discharge_m3_s');
dry = find(level <= 0, 1);
vprint(fid, '  lowest level %.3g m; level reaches 0 at %.1f s; discharge afterwards %.4g m3/s (inflow 0.002 m3/s)\n', min(level), t(dry), d(end));
vprint(fid, '  water residual %.3g m3 (the solver step in which the sump runs dry is not split, so a residual of up to one\n   step of pump flow, %.3g m3, is expected in this case only)\n', r.metrics.water_balance_residual_m3, 0.02 * r.provenance.fixed_step_s);
ok = vcheck(fid, min(level) >= 0, 'the level never becomes negative') && ok;
ok = vcheck(fid, abs(d(end) - 0.002) < 1e-12, 'a dry sump discharges what flows in, not more') && ok;
ok = vcheck(fid, abs(r.metrics.water_balance_residual_m3) <= 0.02 * r.provenance.fixed_step_s, 'residual within one solver step of pump flow') && ok;

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV02 %s\n', word);
fclose(fid);
end
