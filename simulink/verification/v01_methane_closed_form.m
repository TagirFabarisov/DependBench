function ok = v01_methane_closed_form()
%V01_METHANE_CLOSED_FORM  The methane balance against its closed-form solution.
fid = vopen('v01_methane_closed_form', 'V01  Methane balance of one well-mixed volume against the closed form');
ok = true;
[P, ~] = dependbench_resolve(dependbench_architecture(), dependbench_conditions(), [], dependbench_settings());
V = P.station.volume_m3; Q = P.ventilation.nominal_flow_m3_s; q = P.methane.background_m3_s;
a = (Q + q) / V; c_inf = 100 * q / (Q + q);
vprint(fid, 'V = %g m3, Q = %g m3/s, q = %g m3/s; equilibrium q/(Q+q) = %.5f %%\n', V, Q, q, c_inf);

vprint(fid, '\nA. No releases, from zero: c(t) = q/(Q+q) (1 - exp(-(Q+q) t / V))\n');
cond = dependbench_conditions('horizon_s', 3600, 'stochastic_releases', false, 'initial_methane_pct', 0);
r = run_dependbench([], cond, [], 1);
[t, c] = dependbench_signal(r, 'methane.concentration_pct');
exact = c_inf * (1 - exp(-a * t));
c600 = c(t == 600);
vprint(fid, '  c(600 s) = %.5f %% (closed form %.5f %%, expected 0.41601 %%); c(3600 s) = %.5f %%\n', c600, c_inf * (1 - exp(-a * 600)), c(end));
vprint(fid, '  largest difference from the closed form over 3600 s (%d samples): %.3g %%\n', numel(t), max(abs(c - exact)));
ok = vcheck(fid, abs(c600 - 0.41601) < 5e-6, 'c(600 s) = 0.41601 %% to five decimals') && ok;
ok = vcheck(fid, max(abs(c - exact)) < 1e-9, 'trajectory equals the closed form within 1e-9 %%') && ok;
ok = vcheck(fid, abs(c_inf - 0.49751) < 5e-6, 'equilibrium 0.49751 %%') && ok;

vprint(fid, '\nB. Started at the equilibrium: the concentration must not move\n');
r = run_dependbench([], dependbench_conditions('horizon_s', 3600, 'stochastic_releases', false, 'initial_methane_pct', c_inf), [], 1);
[~, c] = dependbench_signal(r, 'methane.concentration_pct');
vprint(fid, '  largest deviation from %.5f %% over 3600 s: %.3g %%\n', c_inf, max(abs(c - c_inf)));
ok = vcheck(fid, max(abs(c - c_inf)) < 1e-12, 'stays at the equilibrium within 1e-12 %%') && ok;

vprint(fid, '\nC. Two release events whose edges do not lie on the solver grid (onset 600.3 s, 120 s, 3 m3; onset 1500.7 s, 60.4 s, 1.2 m3)\n');
events = [600.3 120 3.0; 1500.7 60.4 1.2];
r = run_dependbench([], dependbench_conditions('horizon_s', 3600, 'stochastic_releases', false, 'initial_methane_pct', 0.3, 'release_events', events), [], 1);
[t, c] = dependbench_signal(r, 'methane.concentration_pct');
exact = exact_methane(t, 0.3, Q, q, V, events);
vprint(fid, '  peak %.5f %% (piecewise closed form %.5f %%); largest difference %.3g %%\n', max(c), max(exact), max(abs(c - exact)));
vprint(fid, '  methane emitted: %.12g m3 (expected %.12g m3 = background + 4.2 m3)\n', r.metrics.methane_emitted_m3, q * 3600 + 4.2);
vprint(fid, '  (the model spreads a release edge over the solver step that contains it: the emitted volume is exact, the\n   concentration differs from the exact solution only within that step and by a second-order amount afterwards)\n');
ok = vcheck(fid, max(abs(c - exact)) < 1e-4, 'trajectory equals the piecewise closed form within 1e-4 %%') && ok;
ok = vcheck(fid, abs(r.metrics.methane_emitted_m3 - (q * 3600 + 4.2)) < 1e-9, 'emitted volume exact within 1e-9 m3') && ok;

vprint(fid, '\nD. Ventilation off between 600 s and 1200 s (external schedule): dc/dt = q (1 - c) / V\n');
r = run_dependbench([], dependbench_conditions('horizon_s', 1800, 'stochastic_releases', false, 'initial_methane_pct', 0.2, 'ventilation_schedule', [600 0; 1200 0.9]), [], 1);
[t, c] = dependbench_signal(r, 'methane.concentration_pct');
c1 = c_inf + (0.2 - c_inf) * exp(-a * 600);                      % at 600 s
c2 = 100 + (c1 - 100) * exp(-q / V * 600);                       % at 1200 s, no air flow
c3 = c_inf + (c2 - c_inf) * exp(-a * 600);                       % at 1800 s
vprint(fid, '  c(600) = %.6f (%.6f), c(1200) = %.6f (%.6f), c(1800) = %.6f (%.6f)   [model (closed form)]\n', c(t == 600), c1, c(t == 1200), c2, c(end), c3);
ok = vcheck(fid, max(abs([c(t == 600) - c1, c(t == 1200) - c2, c(end) - c3])) < 1e-9, 'three instants equal the closed form within 1e-9 %%') && ok;

vprint(fid, '\nV01 %s\n', pass_word(ok));
fclose(fid);
end

function c = exact_methane(t_eval, c0_pct, Q, qb, V, events)
% exact solution of V dc/dt = q - (Q + q) c with piecewise constant q, split at every event edge
edges = unique([0; events(:, 1); events(:, 1) + events(:, 2); t_eval(:)]);
c = zeros(size(t_eval)); x = c0_pct / 100;
c(t_eval == 0) = c0_pct;
for i = 1:numel(edges) - 1
    t0 = edges(i); t1 = edges(i + 1);
    active = events(:, 1) <= t0 & t0 < events(:, 1) + events(:, 2);
    q = qb + sum(events(active, 3) ./ events(active, 2));
    a = (Q + q) / V; x_inf = q / (Q + q);
    x = x_inf + (x - x_inf) * exp(-a * (t1 - t0));
    c(t_eval == t1) = 100 * x;
end
end

function w = pass_word(ok)
w = 'PASSED'; if ~ok, w = 'FAILED'; end
end
