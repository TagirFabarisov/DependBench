function ok = v03_pump()
%V03_PUMP  Rotor speed follows the first-order law; discharge follows the head curve.
fid = vopen('v03_pump', 'V03  Pump: first-order rotor speed and head curve');
ok = true;
for variant = {'standard', 'large'}
    arch = varch('pump', variant{1});
    r = run_dependbench(arch, vcond(1500, 2.5, 0.005), [], 1);
    P = r.parameters;
    [t, speed] = dependbench_signal(r, 'pump.speed_fraction'); [~, e] = dependbench_signal(r, 'pump.energized');
    [~, d] = dependbench_signal(r, 'pump.discharge_m3_s');
    i_on = find(e ~= 0, 1); i_off = i_on - 1 + find(e(i_on:end) == 0, 1);
    vprint(fid, '\nPump variant "%s": rated flow %g m3/s, tau_up %g s, tau_down %g s, H0 %g m, Hs %g m\n', variant{1}, P.pump.rated_flow_m3_s, ...
        P.pump.tau_up_s, P.pump.tau_down_s, P.pump.shutoff_head_m, P.pump.static_head_m);
    vprint(fid, '  motor energized from %.1f s to %.1f s\n', t(i_on), t(i_off));
    up = i_on:i_off; down = i_off:numel(t);
    law_up = 1 + (speed(i_on) - 1) * exp(-(t(up) - t(i_on)) / P.pump.tau_up_s);
    law_down = speed(i_off) * exp(-(t(down) - t(i_off)) / P.pump.tau_down_s);
    err_up = max(abs(speed(up) - law_up)); err_down = max(abs(speed(down) - law_down));
    k = i_on + round(P.pump.tau_up_s / r.provenance.fixed_step_s);
    vprint(fid, '  speed one time constant after energization: %.6f (law: 1 - exp(-1) = %.6f)\n', speed(k), 1 - exp(-1));
    vprint(fid, '  run-up:    largest difference from r = 1 - exp(-(t - t_on)/tau_up): %.3g\n', err_up);
    vprint(fid, '  coast-down: largest difference from r = r_off exp(-(t - t_off)/tau_down): %.3g\n', err_down);
    ok = vcheck(fid, err_up < 1e-5 && err_down < 1e-5, 'speed follows the first-order law within 1e-5 (fourth-order fixed-step integration)') && ok;
    curve = P.pump.rated_flow_m3_s * sqrt(max(P.pump.shutoff_head_m * speed.^2 - P.pump.static_head_m, 0) / (P.pump.shutoff_head_m - P.pump.static_head_m));
    cutoff = sqrt(P.pump.static_head_m / P.pump.shutoff_head_m);
    vprint(fid, '  discharge against Q(r) = Q_rated sqrt(max(H0 r^2 - Hs, 0)/(H0 - Hs)): largest difference %.3g m3/s\n', max(abs(d - curve)));
    vprint(fid, '  cut-off speed sqrt(Hs/H0) = %.4f: %d samples below it while turning, largest discharge there %.3g m3/s\n', cutoff, sum(speed < cutoff & speed > 0), max(d(speed < cutoff)));
    vprint(fid, '  discharge at the highest speed reached (r = %.6f): %.6f m3/s\n', max(speed), max(d));
    first_flow = find(d > 0, 1);
    vprint(fid, '  first discharge %.1f s after energization (law: -tau_up ln(1 - %.4f) = %.2f s)\n', t(first_flow) - t(i_on), cutoff, -P.pump.tau_up_s * log(1 - cutoff));
    ok = vcheck(fid, max(abs(d - curve)) < 1e-15, 'discharge equals the head curve at every sample') && ok;
    ok = vcheck(fid, max(d(speed < cutoff)) == 0, 'no discharge below the cut-off speed') && ok;
    ok = vcheck(fid, abs(max(d) - P.pump.rated_flow_m3_s) < 1e-6, 'rated discharge at full speed') && ok;
    ok = vcheck(fid, abs(r.metrics.pump_electrical_energy_kwh - P.pump.rated_power_kw * (t(i_off) - t(i_on)) / 3600) < 1e-12, 'electrical energy = rated power x energized time (%.4f kWh)', r.metrics.pump_electrical_energy_kwh) && ok;
end
word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV03 %s\n', word);
fclose(fid);
end
