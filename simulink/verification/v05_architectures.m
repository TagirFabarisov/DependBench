function ok = v05_architectures()
%V05_ARCHITECTURES  Every architecture alternative builds and runs; the constraints are enforced.
fid = vopen('v05_architectures', 'V05  Architecture alternatives and constraints');
ok = true;
vprint(fid, 'Each alternative is selected from the script (variant by name, or parameter); the diagram is not edited.\n');
vprint(fid, 'Each execution: nominal scenario, seed 1, 1200 s. "points" = injection points present (flags recorded).\n\n');
cases = {
    'default (independent links, no interlock)',     {}
    'comm_topology = shared',                        {'comm_topology', 'shared'}
    'methane_interlock = local',                     {'methane_interlock', 'local'}
    'shared links and interlock',                    {'comm_topology', 'shared', 'methane_interlock', 'local'}
    'water_sensor = precise',                        {'water_sensor', 'precise'}
    'methane_sensor = precise',                      {'methane_sensor', 'precise'}
    'interlock_sensor = precise (with interlock)',   {'methane_interlock', 'local', 'interlock_sensor', 'precise'}
    'shared link, sensors of different periods',     {'comm_topology', 'shared', 'water_sensor', 'precise'}
    'link = slow',                                   {'link', 'slow'}
    'pump = large',                                  {'pump', 'large'}
    'methane_stale_policy = hold_last',              {'methane_stale_policy', 'hold_last'}
    'water_stale_policy = fail_safe_on_timeout',     {'water_stale_policy', 'fail_safe_on_timeout'}
    'command_stale_policy = hold_last',              {'command_stale_policy', 'hold_last'}
    'interlock_stale_policy = hold_last',            {'methane_interlock', 'local', 'interlock_stale_policy', 'hold_last'}
    'thresholds and time-outs changed',              {'water_high_m', 2.4, 'water_low_m', 0.8, 'methane_inhibit_pct', 0.7, 'methane_release_pct', 0.5, 'interlock_inhibit_pct', 0.8, 'interlock_hysteresis_pct', 0.1, 'methane_timeout_s', 15, 'water_timeout_s', 40, 'command_timeout_s', 10, 'interlock_timeout_s', 20, 'methane_interlock', 'local'}
    'component overrides (latency 1 s, interlock delay 2 s, ventilation response 20 s, controller period 2 s)', {'methane_interlock', 'local', 'overrides', {'link.latency_s', 1; 'interlock.response_delay_s', 2; 'ventilation.response_time_s', 20; 'controller.period_s', 2}}
    'everything non-default at once',                {'comm_topology', 'shared', 'methane_interlock', 'local', 'water_sensor', 'precise', 'methane_sensor', 'precise', 'interlock_sensor', 'precise', 'link', 'slow', 'pump', 'large', 'methane_stale_policy', 'hold_last', 'water_stale_policy', 'fail_safe_on_timeout', 'command_stale_policy', 'hold_last', 'interlock_stale_policy', 'hold_last'}
    };
cond = dependbench_conditions('horizon_s', 1200, 'initial_level_m', 1.9);
for i = 1:size(cases, 1)
    try
        arch = dependbench_architecture(cases{i, 2}{:});
        r = run_dependbench(arch, cond, [], 1);
        m = r.metrics; P = r.parameters;
        expected_points = sum(dependbench_injection_points(arch).active);
        n_points = numel(fieldnames(r.fault_flags));
        physical = [r.signals.sump__level_m.values; r.signals.methane__concentration_pct.values; r.signals.pump__speed_fraction.values];
        fine = all(isfinite(physical)) && abs(m.water_balance_residual_m3) < 1e-9 && abs(m.methane_mass_balance_residual_m3) < 1e-9 ...
            && n_points == expected_points && isempty(r.unconfigured_injectors_active) && m.controller_transitions >= 1;
        % the alternative is really in force: periods, latency and pump values seen in the records
        dt_w = median(diff(r.signals.water_sensor__reading_m.time)); dt_m = median(diff(r.signals.methane_sensor__reading_pct.time));
        lat = r.signals.controller__water_input_m.time(1) - r.signals.controller__water_input_m.sampled_at(1);
        fine = fine && dt_w == P.water_sensor.period_s && dt_m == P.methane_sensor.period_s && abs(lat - P.link.latency_s) < 1e-12 ...
            && median(diff(r.signals.controller__state.time)) == P.controller.period_s && isfield(r.signals, 'interlock__gate_open') == strcmp(arch.methane_interlock, 'local');
        if strcmp(arch.methane_interlock, 'local')
            fine = fine && median(diff(r.signals.interlock_sensor__reading_pct.time)) == P.interlock_sensor.period_s;
        end
        vprint(fid, '%s\n    points %d, signals %d, sensor periods %g/%g s, latency %g s, transitions %d, motor energized %g s, peak methane %.3f %%, %.1f s of computing\n', ...
            cases{i, 1}, n_points, numel(fieldnames(r.signals)), dt_w, dt_m, lat, m.controller_transitions, m.motor_energized_s, m.peak_methane_pct, r.provenance.wall_time_s);
        ok = vcheck(fid, fine, 'runs; balances close; expected points (%d) and signals present; the selected values are in force', expected_points) && ok;
    catch e
        vprint(fid, '%s\n', cases{i, 1});
        ok = vcheck(fid, false, 'failed: %s', strrep(e.message, newline, ' ')) && ok;
    end
end

vprint(fid, '\nComponent parameters that are 0 by default, set to a value:\n');
r = run_dependbench(varch('methane_interlock', 'local', 'overrides', {'interlock.response_delay_s', 2}), vcond(1200, 2.5, 0.012, 'release_events', [200 120 3.0]), [], 1);
g = r.signals.interlock__gate_open.values; inh = r.signals.interlock__inhibit.values; d = round(2 / r.provenance.fixed_step_s);
vprint(fid, '  interlock response delay 2 s: inhibit changes at %s s, gate changes at %s s\n', mat2str(r.signals.interlock__inhibit.time(find(diff(inh) ~= 0) + 1)'), mat2str(r.signals.interlock__gate_open.time(find(diff(g) ~= 0) + 1)'));
ok = vcheck(fid, isequal(g(d + 1:end), 1 - inh(1:end - d)) && all(g(1:d) == 0), 'the gate follows the interlock''s decision 2 s later (and is shut before the first delayed decision, under fail-safe)') && ok;
r = run_dependbench(varch('overrides', {'ventilation.response_time_s', 20}), dependbench_conditions('horizon_s', 600, 'stochastic_releases', false, 'ventilation_schedule', [300 0.45]), [], 1);
[t, q] = dependbench_signal(r, 'ventilation.actual_m3_s');
law = 0.9 * ones(size(t)); law(t >= 300) = 0.45 + 0.45 * exp(-(t(t >= 300) - 300) / 20);
vprint(fid, '  ventilation response time 20 s, request halved at 300 s: largest difference from 0.45 + 0.45 exp(-(t - 300)/20): %.3g m3/s\n', max(abs(q - law)));
ok = vcheck(fid, max(abs(q - law)) < 1e-6, 'the air flow approaches the new request with the first-order law') && ok;
r = run_dependbench(varch(), dependbench_conditions('horizon_s', 600, 'stochastic_releases', false, 'ventilation_schedule', [300 0.45]), [], 1);
[t, q] = dependbench_signal(r, 'ventilation.actual_m3_s');
ok = vcheck(fid, all(q(t < 300) == 0.9) && all(q(t >= 300) == 0.45), 'with the default response time 0 the air flow follows the request immediately') && ok;

vprint(fid, '\nPoints per structure (the same counts as dependbench.injection_points in Python: 19, 18, 24, 23 of 27):\n');
for topo = {'independent', 'shared'}
    for il = {'none', 'local'}
        vprint(fid, '  %-12s %-6s %d\n', topo{1}, il{1}, sum(dependbench_injection_points(dependbench_architecture('comm_topology', topo{1}, 'methane_interlock', il{1})).active));
    end
end
counts = [sum(dependbench_injection_points(dependbench_architecture()).active), sum(dependbench_injection_points(dependbench_architecture('comm_topology', 'shared')).active), ...
    sum(dependbench_injection_points(dependbench_architecture('methane_interlock', 'local')).active), sum(dependbench_injection_points(dependbench_architecture('comm_topology', 'shared', 'methane_interlock', 'local')).active)];
ok = vcheck(fid, isequal(counts, [19 18 24 23]), 'point counts 19 / 18 / 24 / 23') && ok;

vprint(fid, '\nConstraints and unknown choices are refused before anything runs:\n');
refused = {
    'water_low_m >= water_high_m',                         @() dependbench_architecture('water_low_m', 2.0, 'water_high_m', 2.0)
    'methane_release_pct >= methane_inhibit_pct',          @() dependbench_architecture('methane_release_pct', 0.9)
    'interlock_hysteresis_pct > interlock_inhibit_pct',    @() dependbench_architecture('interlock_hysteresis_pct', 1.0)
    'negative time-out',                                   @() dependbench_architecture('methane_timeout_s', -1)
    'unknown option of a decision',                        @() dependbench_architecture('link', 'medium')
    'unknown decision',                                    @() dependbench_architecture('sensor_count', 2)
    'environment parameter given as component override',   @() dependbench_architecture('overrides', {'station.volume_m3', 400})
    'unknown scenario',                                    @() dependbench_conditions('scenario', 'storm')
    'horizon not a whole number of inflow steps',          @() dependbench_conditions('horizon_s', 100.5)
    'pump head curve that can never deliver',              @() run_dependbench(dependbench_architecture('overrides', {'pump.static_head_m', 12}), dependbench_conditions('horizon_s', 60), [], 1)
    'period that is not a whole number of solver steps',   @() run_dependbench(dependbench_architecture('overrides', {'link.latency_s', 0.3}), dependbench_conditions('horizon_s', 60), [], 1)
    'fault at a point the architecture does not have',     @() run_dependbench([], dependbench_conditions('horizon_s', 60), dependbench_fault('interlock.gate', 'Network: Package drop', 1, 'Deterministic', 10, 'Infinite time'), 1)
    'fault at an unknown point',                           @() run_dependbench([], dependbench_conditions('horizon_s', 60), dependbench_fault('pump.shaft', 'Sensor: Offset', 1, 'Deterministic', 10, 'Infinite time'), 1)
    'deterministic fault off the injector''s instants',    @() run_dependbench([], dependbench_conditions('horizon_s', 60), dependbench_fault('water_sensor.reading_m', 'Sensor: Offset', 1, 'Deterministic', 12, 'Infinite time'), 1)
    'value fault on the delivery of messages',             @() run_dependbench([], dependbench_conditions('horizon_s', 60), dependbench_fault('water_link.message', 'Sensor: Offset', 1, 'Deterministic', 10, 'Infinite time'), 1)
    '"nothing passes" (NaN) where a value must exist',     @() run_dependbench([], dependbench_conditions('horizon_s', 60), dependbench_fault('ventilation.actual_m3_s', 'Network: Package drop', NaN, 'Deterministic', 10, 'Infinite time'), 1)
    };
for i = 1:size(refused, 1)
    try
        refused{i, 2}();
        ok = vcheck(fid, false, '%s: accepted (should be refused)', refused{i, 1}) && ok;
    catch e
        ok = vcheck(fid, strncmp(e.identifier, 'dependbench:', 8), '%s: refused (%s)', refused{i, 1}, e.identifier) && ok;
    end
end
vprint(fid, 'A smaller solver step makes other periods possible: latency 0.3 s with a step of 0.1 s\n');
r = run_dependbench(dependbench_architecture('overrides', {'link.latency_s', 0.3}), dependbench_conditions('horizon_s', 300, 'initial_level_m', 2.2), [], 1, 'settings', dependbench_settings('fixed_step_s', 0.1));
lat = r.signals.controller__water_input_m.time(1) - r.signals.controller__water_input_m.sampled_at(1);
ok = vcheck(fid, abs(lat - 0.3) < 1e-9 && r.metrics.motor_energized_s > 0, 'runs with a step of 0.1 s; latency observed %.3f s', lat) && ok;

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV05 %s\n', word);
fclose(fid);
end
