function ok = v06_faults()
%V06_FAULTS  Fault injection with the toolbox at every injection point; the fault-free model.
fid = vopen('v06_faults', 'V06  Fault injection (MATLAB FIBlock toolbox) at every injection point');
ok = true;
cond = vcond(600, 2.5, 0.012);          % the pump runs from 15 s to the end; no release
archs = {dependbench_architecture('methane_interlock', 'local'), dependbench_architecture('comm_topology', 'shared', 'methane_interlock', 'local')};

% ------------------------------------------------------------------------------------------------
vprint(fid, 'A. Fault-free model: all injectors disabled (as saved).\n');
nominal = cell(1, 2);
for a = 1:2
    nominal{a} = run_dependbench(archs{a}, cond, [], 1);
    flags = struct2cell(nominal{a}.fault_flags);
    n_flag = sum(cellfun(@(f) any(f.flag ~= 0), flags));
    ok = vcheck(fid, n_flag == 0 && numel(flags) == sum(dependbench_injection_points(archs{a}).active), ...
        '%s topology with interlock: %d injectors, the flag of every one is 0 at every execution', archs{a}.comm_topology, numel(flags)) && ok;
end
r = nominal{1}; S = r.signals;
% with every injector disabled a value must pass every point unchanged
ok = vcheck(fid, isequal(S.controller__water_input_m.values, S.water_sensor__reading_m.values(1:numel(S.controller__water_input_m.values))) && ...
    isequal(S.controller__methane_input_pct.values, S.methane_sensor__reading_pct.values(1:numel(S.controller__methane_input_pct.values))), ...
    'readings reach the controller unchanged (sensor reading -> payload point -> link -> controller input point)') && ok;
ok = vcheck(fid, all(S.controller__water_input_m.time - S.controller__water_input_m.sampled_at == r.parameters.link.latency_s), 'each one latency after it was sampled') && ok;
ok = vcheck(fid, all(S.ventilation__raw_actual_m3_s.values == 0.9) && all(S.ventilation__request_m3_s.values == 0.9) && all(S.ventilation__available.values == 1), ...
    'ventilation request, availability and actual flow pass unchanged') && ok;
cmd = S.controller__command; pc = S.pump__command; k = find(cmd.time + 0.5 <= pc.time(end));
ok = vcheck(fid, isequal(pc.values(ismember(pc.time, cmd.time(k) + 0.5)), cmd.values(k)), 'commands reach the pump unchanged, one latency after they were issued') && ok;
rd = S.interlock__sensor_reading_pct; ir = S.interlock_sensor__reading_pct;
ok = vcheck(fid, isequal(rd.values, ir.values) && isequal(rd.time, ir.time), 'interlock sensor readings reach the interlock unchanged') && ok;
% an injector that is enabled but never activated changes nothing
r2 = run_dependbench(archs{1}, cond, dependbench_fault('pump.capacity_m3_s', 'Sensor: Offset', -0.01, 'Failure probability', 0, 'Constant time', 10), 1);
same = true; names = fieldnames(S);
for i = 1:numel(names), same = same && isequaln(S.(names{i}).values, r2.signals.(names{i}).values); end
ok = vcheck(fid, same && ~r2.faults.activated, 'an enabled injector with failure probability 0 never activates and every recorded signal is identical') && ok;
r3 = run_dependbench(archs{1}, cond, [], 1);
same = true;
for i = 1:numel(names), same = same && isequaln(S.(names{i}).values, r3.signals.(names{i}).values); end
ok = vcheck(fid, same, 'a fault-free execution after executions with faults is identical to the first one (no state is left behind)') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nB. One deterministic fault at each of the 27 injection points, in turn: start at 300 s (the first instant at or after\n');
vprint(fid, '   300 s at which that injector is executed), duration 100 s. Fault by kind of value: number: ''Sensor: Offset'' (+0.2 in the\n');
vprint(fid, '   unit of the point; -0.3 m3/s for the air flows, -0.01 m3/s for the pump capacity); 0/1 value: ''Network: Package drop'' with\n');
vprint(fid, '   the value 0; message: ''Network: Package drop'' (messages sent during the fault are not delivered).\n');
vprint(fid, '   "changed" = number of recorded signals that differ from the fault-free execution in the same environment.\n\n');
vprint(fid, '   %-34s %-8s %-9s %-10s %-10s %-11s %-8s %s\n', 'point', 'kind', 'period', 'first on', 'last on', 'executions', 'changed', 'first signals that changed');
done = {};
offsets = struct('ventilation__request_m3_s', -0.3, 'ventilation__actual_m3_s', -0.3, 'pump__capacity_m3_s', -0.01);
for a = 1:2
    points = dependbench_injection_points(archs{a}, nominal{a}.parameters);
    for i = 1:height(points)
        if ~points.active(i) || any(strcmp(done, points.point{i})), continue, end
        done{end + 1} = points.point{i}; %#ok<AGROW>
        onset = 300 + points.offset_s(i);
        switch points.kind{i}
            case 'float'
                value = 0.2; field = strrep(points.point{i}, '.', '__');
                if isfield(offsets, field), value = offsets.(field); end
                f = dependbench_fault(points.point{i}, 'Sensor: Offset', value, 'Deterministic', onset, 'Constant time', 100);
            otherwise
                f = dependbench_fault(points.point{i}, 'Network: Package drop', 0, 'Deterministic', onset, 'Constant time', 100);
        end
        r = run_dependbench(archs{a}, cond, f, 1);
        F = r.faults;
        changed = {};
        names = fieldnames(r.signals);
        for q = 1:numel(names)
            if ~isequaln(r.signals.(names{q}).values, nominal{a}.signals.(names{q}).values), changed{end + 1} = r.signals.(names{q}).name; end %#ok<AGROW>
        end
        expected_exec = 100 / points.period_s(i);
        good = F.activated && F.first_active_s == onset && F.last_active_s == onset + 100 - points.period_s(i) && F.executions_active == expected_exec ...
            && isempty(r.unconfigured_injectors_active) && ~isempty(changed);
        ok = good && ok;
        word = 'PASS'; if ~good, word = 'FAIL'; end
        vprint(fid, '   %-34s %-8s %-9g %-10g %-10g %-11d %-8d %s  [%s]\n', points.point{i}, points.kind{i}, points.period_s(i), F.first_active_s, F.last_active_s, ...
            F.executions_active, numel(changed), strjoin(changed(1:min(end, 3)), ', '), word);
    end
end
ok = vcheck(fid, numel(done) == 27, 'all 27 points exercised; at each: flag raised exactly from the scheduled instant for 100 s, no other injector active, an effect recorded') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nC. The fault types of the toolbox at one point (methane_sensor.reading_pct, 300 s to 400 s; readings every 10 s).\n');
base = nominal{1}.signals.methane_sensor__reading_pct; in_window = base.time >= 300 & base.time < 400; before = base.time < 300;
win = @(type, value) dependbench_fault('methane_sensor.reading_pct', type, value, 'Deterministic', 300, 'Constant time', 100);
r = run_dependbench(archs{1}, cond, win('Sensor: Offset', -0.3), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
ok = vcheck(fid, max(abs(x(in_window) - (base.values(in_window) - 0.3))) < 1e-12 && isequal(x(before), base.values(before)), ...
    '''Sensor: Offset'' -0.3: every reading in the window is 0.3 %% lower, readings before it are unchanged') && ok;
r = run_dependbench(archs{1}, cond, win('Network: Package drop', 0.2), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
ok = vcheck(fid, all(x(in_window) == 0.2), '''Network: Package drop'' with value 0.2: every reading in the window is REPLACED by 0.2 %% (10 readings still sent)') && ok;
r = run_dependbench(archs{1}, cond, win('Sensor: Stuck-at fault', 0), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
ok = vcheck(fid, all(x(in_window) == base.values(find(in_window, 1))), '''Sensor: Stuck-at fault'': the reading at activation (%.4f %%) is held through the window', base.values(find(in_window, 1))) && ok;
r = run_dependbench(archs{1}, cond, win('Sensor: Noise', 50), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
ratio = x(in_window) ./ base.values(in_window);
ok = vcheck(fid, all(ratio >= 0.5 & ratio <= 1.5) && numel(unique(ratio)) == sum(in_window), '''Sensor: Noise'' 50 %%: readings within +-50 %% of the correct ones (ratios %.2f .. %.2f), a new draw at each', min(ratio), max(ratio)) && ok;
r = run_dependbench(archs{1}, cond, win('Network: Package drop', NaN), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
row = strcmp(r.messages.link, 'methane_link');
ok = vcheck(fid, all(isnan(x(in_window))) && ~any(isnan(x(~in_window))) && r.messages.offered(row) == nominal{1}.messages.offered(row) - 10, ...
    '''Network: Package drop'' with value NaN: the 10 readings of the window are ABSENT (not sent; the controller''s reading grows old)') && ok;
[~, stale] = dependbench_signal(r, 'controller.methane_stale'); [ts, ~] = dependbench_signal(r, 'controller.methane_stale');
vprint(fid, '      controller''s methane reading reported expired from %g s to %g s\n', ts(find(stale, 1)), ts(find(stale, 1, 'last')));
r = run_dependbench(archs{1}, cond, win('Network: Time delay', 0), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
after = find(base.time > 400); lag = NaN;
for candidate = 0:20
    if isequal(x(after), base.values(after - candidate)), lag = candidate; break, end
end
vprint(fid, '  ''Network: Time delay'': readings in the window %s (correct ones %s);\n      after the window every reading equals the correct one of %d samples (%g s) earlier\n', ...
    mat2str(round(x(in_window)', 4)), mat2str(round(base.values(in_window)', 4)), lag, 10 * lag);
ok = vcheck(fid, all(x(in_window) == base.values(find(in_window, 1))) && lag >= 1, ...
    '''Network: Time delay'': the value at activation is held during the window and a lasting lag REMAINS after it (the toolbox''s semantics; not a pure delay)') && ok;
r = run_dependbench(archs{1}, cond, win('Hardware: Bit flips', 1), 1); x = at_times(r.signals.methane_sensor__reading_pct, base.time);
vprint(fid, '  ''Hardware: Bit flips'' (1 bit of the 64-bit word, a new bit at each execution): readings in the window %s\n      (NaN: the flipped word was not a number, which this model reads as an absent reading)\n', mat2str(x(in_window)', 4));
rel = abs(x(in_window) - base.values(in_window)) ./ base.values(in_window);
vprint(fid, '      largest relative change of a reading: %.3g. For 64-bit floating-point values the toolbox inverts only bits among the lowest 32\n      of the word (its bit mask is computed in 32-bit integers), so the change of a number of this size stays below 1e-6.\n', max(rel));
ok = vcheck(fid, r.faults.activated && sum(~(x(in_window) == base.values(in_window))) >= 1, '''Hardware: Bit flips'': activates and changes the binary word of the readings') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nD. The fault effects and the toolbox''s flag (ventilation.actual_m3_s, ''Sensor: Offset'' -0.3, executed every solver step).\n');
f = dependbench_fault('ventilation.actual_m3_s', 'Sensor: Offset', -0.3, 'Deterministic', 300, 'Infinite time', 0);
r = run_dependbench(archs{1}, cond, f, 1); v = r.signals.ventilation__actual_m3_s; fl = r.fault_flags.ventilation__actual_m3_s;
ok = vcheck(fid, all(abs(v.values(v.time >= 300) - 0.6) < 1e-12) && all(fl.flag(fl.time >= 300) == 1) && all(fl.flag(fl.time < 300) == 0), '''Infinite time'': air flow 0.6 m3/s and flag 1 from 300 s to the end') && ok;
f = dependbench_fault('ventilation.actual_m3_s', 'Sensor: Offset', -0.3, 'Deterministic', 300, 'Once', 0);
r = run_dependbench(archs{1}, cond, f, 1); v = r.signals.ventilation__actual_m3_s; fl = r.fault_flags.ventilation__actual_m3_s;
vprint(fid, '  ''Once'': value changed at %d execution(s) (at %g s); flag 1 from %g s to %g s\n', sum(abs(v.values - 0.9) > 1e-12), v.time(find(abs(v.values - 0.9) > 1e-12, 1)), fl.time(find(fl.flag, 1)), fl.time(find(fl.flag, 1, 'last')));
ok = vcheck(fid, sum(abs(v.values - 0.9) > 1e-12) == 1 && all(fl.flag(fl.time >= 300) == 1), '''Once'': the value is changed at one execution; the toolbox keeps its flag raised afterwards (so the flag is not "active" evidence for this effect)') && ok;
f = dependbench_fault('ventilation.actual_m3_s', 'Sensor: Offset', -2, 'Deterministic', 300, 'Constant time', 50);
r = run_dependbench(archs{1}, cond, f, 1); v = r.signals.ventilation__actual_m3_s; raw = r.signals.ventilation__raw_actual_m3_s;
ok = vcheck(fid, all(v.values(v.time >= 300 & v.time < 350) == 0) && all(abs(raw.values(raw.time >= 300 & raw.time < 350) + 1.1) < 1e-12), 'a faulted flow outside [0, rated] is confined to the range (0 m3/s used, raw value -1.1 m3/s recorded)') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nE. Random fault events: all draws come from MATLAB''s global generator, seeded at the start of each execution (fault_seed).\n');
f = dependbench_fault('pump.capacity_m3_s', 'Network: Package drop', 0.005, 'Failure probability', 0.01, 'Mean Time To Repair', 30);
c2 = vcond(1800, 2.5, 0.012);
r1 = run_dependbench(archs{1}, c2, f, 1, 'fault_seed', 11); r2 = run_dependbench(archs{1}, c2, f, 1, 'fault_seed', 11); r3 = run_dependbench(archs{1}, c2, f, 1, 'fault_seed', 12);
f1 = r1.fault_flags.pump__capacity_m3_s.flag; f3 = r3.fault_flags.pump__capacity_m3_s.flag;
vprint(fid, '  ''Failure probability'' 0.01 per execution with ''Mean Time To Repair'' 30 s at pump.capacity_m3_s, 1800 s:\n');
vprint(fid, '    fault_seed 11: %d activations, active %.1f s in total; fault_seed 12: %d activations, active %.1f s\n', sum(diff([0; f1]) > 0), 0.5 * sum(f1), sum(diff([0; f3]) > 0), 0.5 * sum(f3));
ok = vcheck(fid, isequal(f1, r2.fault_flags.pump__capacity_m3_s.flag) && isequal(r1.signals.sump__level_m.values, r2.signals.sump__level_m.values), 'same fault_seed: identical activations and identical water level') && ok;
ok = vcheck(fid, ~isequal(f1, f3) && any(f1) && any(f3), 'another fault_seed: other activations') && ok;
ok = vcheck(fid, isequal(r1.signals.sump__inflow_total_m3_s.values, r3.signals.sump__inflow_total_m3_s.values), 'the environment does not depend on the fault_seed') && ok;
f = dependbench_fault('methane_sensor.input_pct', 'Sensor: Offset', 0.5, 'Mean Time To Failure', 400, 'Constant time', 100);
r1 = run_dependbench(archs{1}, c2, f, 1, 'fault_seed', 5); r2 = run_dependbench(archs{1}, c2, f, 1, 'fault_seed', 5);
fl = r1.fault_flags.methane_sensor__input_pct; starts = fl.time(diff([0; fl.flag]) > 0);
vprint(fid, '  ''Mean Time To Failure'' 400 s with ''Constant time'' 100 s at methane_sensor.input_pct: activations at %s s\n', mat2str(starts'));
vprint(fid, '    (the toolbox draws the time to failure from a normal law with a standard deviation of 1 s around the mean, and the next one\n     after the end of the fault; with a mean of 400 s the instants are therefore almost fixed. The same holds for the time to repair.)\n');
ok = vcheck(fid, ~isempty(starts) && isequal(fl.flag, r2.fault_flags.methane_sensor__input_pct.flag), 'activates close to the mean time to failure; identical with the same fault_seed') && ok;

vprint(fid, '\n   A solver step that is not a binary fraction (0.1 s): deterministic fault at 100.3 s at ventilation.actual_m3_s\n');
try
    r = run_dependbench(archs{1}, vcond(200, 2.5, 0.012), dependbench_fault('ventilation.actual_m3_s', 'Sensor: Offset', -0.3, 'Deterministic', 100.3, 'Constant time', 20), 1, 'settings', dependbench_settings('fixed_step_s', 0.1));
    ok = vcheck(fid, r.faults.activated && abs(r.faults.first_active_s - 100.3) < 1e-9 && r.faults.executions_active == 200, 'activates at 100.3 s for 20 s (first %.10g s, %d executions)', r.faults.first_active_s, r.faults.executions_active) && ok;
catch e
    ok = vcheck(fid, false, 'failed: %s', strrep(e.message, newline, ' ')) && ok;
end

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nF. Several faults in one execution (three points).\n');
f = [dependbench_fault('methane_sensor.reading_pct', 'Sensor: Offset', -0.3, 'Deterministic', 100, 'Constant time', 200), ...
     dependbench_fault('command_link.message', 'Network: Package drop', 0, 'Deterministic', 400, 'Constant time', 50), ...
     dependbench_fault('interlock.gate', 'Network: Package drop', 1, 'Deterministic', 0, 'Infinite time', 0)];
condR = vcond(600, 2.5, 0.012, 'release_events', [150 120 3.0]);
nominalR = run_dependbench(archs{1}, condR, [], 1);
r = run_dependbench(archs{1}, condR, f, 1);
ok = vcheck(fid, all(r.faults.activated) && isequal(r.faults.first_active_s', [100 400 0]) && isempty(r.unconfigured_injectors_active) && all(r.signals.interlock__gate_open.values == 1), ...
    'all three activate at their instants (100 s, 400 s, 0 s); the gate forced open lets power through from the first instant') && ok;
vprint(fid, '  (release of 3 m3 at 150 s) with the methane reading 0.3 %% low and the gate stuck letting power through, the motor was energized during %g s with methane at or above 1 %% (fault-free: %g s)\n', ...
    r.metrics.motor_energized_above_1pct_s, nominalR.metrics.motor_energized_above_1pct_s);

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV06 %s\n', word);
fclose(fid);
end

function v = at_times(signal, times)
% values of an event signal at the given times; NaN where there is no entry (an absent reading)
v = nan(size(times));
[found, where] = ismember(signal.time, times);
v(where(found)) = signal.values(found);
end
