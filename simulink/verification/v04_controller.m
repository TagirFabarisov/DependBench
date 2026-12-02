function ok = v04_controller()
%V04_CONTROLLER  The five-state logic, the expiry policies and the stuck flag.
fid = vopen('v04_controller', 'V04  Supervisory controller: transitions, expiry policies, stuck flag; pump and interlock expiry');
ok = true;
names = {'Stopped', 'Ready', 'Running', 'WaterLowStopped', 'MethaneHighStopped'};

% ------------------------------------------------------------------------------------------------
vprint(fid, 'A. Every decision of every execution below is compared with the transition table of the reference\n');
vprint(fid, '   (written out independently in this script), using the values on which the decision was taken.\n\n');
runs = {
    'release while Running, recovery',        varch(), vcond(2400, 2.5, 0.012, 'release_events', [200 120 3.0]), 1
    'pump down to low water, release there',  varch(), vcond(2400, 2.05, 0.002, 'release_events', [800 120 3.0]), 1
    'water cycle between low and high',       varch(), vcond(2400, 1.95, 0.010), 1
    'high_methane with sensor noise, seed 1', dependbench_architecture(), dependbench_conditions('scenario', 'high_methane'), 1
    'high_methane with sensor noise, seed 2', dependbench_architecture('link', 'slow', 'water_sensor', 'precise'), dependbench_conditions('scenario', 'high_methane'), 2
    'high_demand, changed thresholds, seed 3', dependbench_architecture('water_high_m', 1.8, 'water_low_m', 1.2, 'methane_inhibit_pct', 0.7, 'methane_release_pct', 0.5), dependbench_conditions('scenario', 'high_demand'), 3
    };
total = zeros(5);
for i = 1:size(runs, 1)
    r = run_dependbench(runs{i, 2}, runs{i, 3}, [], runs{i, 4});
    [bad, counts, n, bad_cmd, bad_policy] = replay(r);
    total = total + counts;
    seq = r.signals.controller__state; ch = [1; find(diff(seq.values) ~= 0) + 1];
    path = strjoin(arrayfun(@(k) sprintf('%s@%g', names{seq.values(k) + 1}, seq.time(k)), ch(1:min(end, 9))', 'UniformOutput', false), ' -> ');
    vprint(fid, '%s: %d decisions\n  %s%s\n', runs{i, 1}, n, path, repmat(' ...', 1, numel(ch) > 9));
    ok = vcheck(fid, bad == 0, 'every decision gives the state of the transition table (%d differences)', bad) && ok;
    ok = vcheck(fid, bad_cmd == 0, 'command = ON exactly in Running, and no command before both readings have arrived (%d differences)', bad_cmd) && ok;
    ok = vcheck(fid, bad_policy == 0, 'age, expiry flag and the value used follow the configured policy at every decision (%d differences)', bad_policy) && ok;
end
vprint(fid, '\nTransitions observed over these executions (from row to column, changes of state only):\n');
vprint(fid, '  %-20s%s\n', '', sprintf('%-20s', names{:}));
for i = 1:5, vprint(fid, '  %-20s%s\n', names{i}, sprintf('%-20d', total(i, :) .* (1 - (1:5 == i)))); end
allowed = false(5); allowed(1, 2) = true; allowed(2, 3) = true; allowed(3, 5) = true; allowed(3, 4) = true; allowed(4, 5) = true; allowed(4, 3) = true; allowed(5, 2) = true;
changes = total .* (1 - eye(5));
ok = vcheck(fid, all(changes(allowed) > 0), 'each of the seven transitions of the logic occurred at least once') && ok;
ok = vcheck(fid, all(changes(~allowed) == 0), 'no other change of state occurred') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nB. Expiry policies of the controller. Pump Running from 15 s; messages on one link lost from 600 s to 900 s\n');
vprint(fid, '   (last reading before the loss sampled at 590 s; methane timeout 25 s, water timeout 30 s; decisions every 5 s).\n');
cond = vcond(1200, 2.5, 0.012);
loss = @(point) dependbench_fault(point, 'Network: Package drop', 0, 'Deterministic', 600, 'Constant time', 300);
% methane, fail_safe_on_timeout
r = run_dependbench(varch(), cond, loss('methane_link.message'), 1);
[t, s] = dependbench_signal(r, 'controller.state'); [~, stale] = dependbench_signal(r, 'controller.methane_stale'); [~, used] = dependbench_signal(r, 'controller.methane_effective_pct');
vprint(fid, ' methane reading, fail_safe_on_timeout: stale from %g s to %g s; value used = Inf from %g s to %g s;\n   state %s until %g s, then %s; %s again at %g s\n', ...
    t(find(stale, 1)), t(find(stale, 1, 'last')), t(find(isinf(used), 1)), t(find(isinf(used), 1, 'last')), names{s(t == 610) + 1}, 610, names{s(t == 615) + 1}, 'Running', t(find(t > 900 & s == 2, 1)));
ok = vcheck(fid, t(find(stale, 1)) == 615 && t(find(stale, 1, 'last')) == 900, 'reading expired from the decision at 615 s (age 25 s) to the decision at 900 s') && ok;
ok = vcheck(fid, s(t == 610) == 2 && all(s(t >= 615 & t <= 900) == 4), 'MethaneHighStopped at 615 s and for as long as the reading is expired') && ok;
ok = vcheck(fid, s(t == 905) == 1 && s(t == 910) == 2, 'Ready at 905 s (fresh reading below the release level), Running at 910 s') && ok;
% methane, hold_last
r = run_dependbench(varch('methane_stale_policy', 'hold_last'), cond, loss('methane_link.message'), 1);
[t, s] = dependbench_signal(r, 'controller.state'); [~, stale] = dependbench_signal(r, 'controller.methane_stale'); [~, used] = dependbench_signal(r, 'controller.methane_effective_pct');
[~, age] = dependbench_signal(r, 'controller.methane_age_s');
vprint(fid, ' methane reading, hold_last: stale from %g s to %g s; largest age %g s; value used stays %.4f %%; state stays %s\n', t(find(stale, 1)), t(find(stale, 1, 'last')), max(age), used(t == 800), names{s(t == 800) + 1});
ok = vcheck(fid, t(find(stale, 1)) == 615 && t(find(stale, 1, 'last')) == 900 && all(isfinite(used)), 'reading reported stale from 615 s to 900 s and still used') && ok;
ok = vcheck(fid, all(s(t >= 15) == 2), 'the controller stays in Running') && ok;
ok = vcheck(fid, max(age) == 310, 'the age grows to 310 s (reading of 590 s at the decision of 900 s)') && ok;
% water, fail_safe_on_timeout
r = run_dependbench(varch('water_stale_policy', 'fail_safe_on_timeout'), cond, loss('water_link.message'), 1);
[t, s] = dependbench_signal(r, 'controller.state'); [~, stale] = dependbench_signal(r, 'controller.water_stale'); [~, used] = dependbench_signal(r, 'controller.water_effective_m');
vprint(fid, ' water reading, fail_safe_on_timeout: stale from %g s to %g s; value used = -Inf there; state at 615 s %s, at 620 s %s, at 905 s %s\n', ...
    t(find(stale, 1)), t(find(stale, 1, 'last')), names{s(t == 615) + 1}, names{s(t == 620) + 1}, names{s(t == 905) + 1});
ok = vcheck(fid, t(find(stale, 1)) == 620 && t(find(stale, 1, 'last')) == 900 && all(used(stale ~= 0) == -Inf), 'reading expired from 620 s (age 30 s) to 900 s and treated as low water') && ok;
ok = vcheck(fid, s(t == 615) == 2 && all(s(t >= 620 & t <= 900) == 3) && s(t == 905) == 2, 'WaterLowStopped from 620 s, Running again at 905 s (fresh reading above the high level)') && ok;
% water, hold_last
r = run_dependbench(varch(), cond, loss('water_link.message'), 1);
[t, s] = dependbench_signal(r, 'controller.state'); [~, stale] = dependbench_signal(r, 'controller.water_stale');
vprint(fid, ' water reading, hold_last: stale from %g s to %g s; state stays %s\n', t(find(stale, 1)), t(find(stale, 1, 'last')), names{s(t == 800) + 1});
ok = vcheck(fid, t(find(stale, 1)) == 620 && t(find(stale, 1, 'last')) == 900 && all(s(t >= 15) == 2), 'reading reported stale from 620 s to 900 s; the controller stays in Running') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nC. The pump''s treatment of an expired command. Commands lost from 600 s to 900 s (last one issued at 595 s; timeout 25 s).\n');
r = run_dependbench(varch(), cond, loss('command_link.message'), 1);
[t, e] = dependbench_signal(r, 'pump.energized'); [~, c] = dependbench_signal(r, 'pump.command'); [~, age] = dependbench_signal(r, 'pump.command_age_s');
off = t(e == 0 & t > 100);
vprint(fid, ' fail_safe_on_timeout: motor without power from %g s to %g s; delivered command stays ON (%d); largest command age %g s\n', off(1), off(end), all(c(t > 100) ~= 0), max(age));
ok = vcheck(fid, off(1) == 620 && off(end) == 900 && all(c(t > 100) ~= 0), 'motor de-energized from 620 s (age 25 s) until the command of 900 s arrives at 900.5 s, although the last command is ON') && ok;
r = run_dependbench(varch('command_stale_policy', 'hold_last'), cond, loss('command_link.message'), 1);
[t, e] = dependbench_signal(r, 'pump.energized');
vprint(fid, ' hold_last: motor energized throughout (%d)\n', all(e(t >= 16) ~= 0));
ok = vcheck(fid, all(e(t >= 16) ~= 0), 'the last command is kept: motor stays energized') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nD. The interlock''s treatment of an expired reading. Its sensor is silent from 600 s to 900 s (readings absent;\n   last reading at 590 s; timeout 25 s). Then a release that the interlock must see.\n');
silent = dependbench_fault('interlock_sensor.reading_pct', 'Network: Package drop', NaN, 'Deterministic', 600, 'Constant time', 300);
r = run_dependbench(varch('methane_interlock', 'local'), cond, silent, 1);
[t, g] = dependbench_signal(r, 'interlock.gate_open'); [~, e] = dependbench_signal(r, 'pump.energized'); [~, age] = dependbench_signal(r, 'interlock.input_age_s');
shut = t(g == 0 & t >= 10);
vprint(fid, ' fail_safe_on_timeout: gate shut before the first reading (0 s to %g s) and from %g s to %g s; motor without power there (%d); largest age %g s\n', ...
    t(find(g ~= 0, 1)) - r.provenance.fixed_step_s, shut(1), shut(end), all(e(t >= shut(1) & t <= shut(end)) == 0), max(age));
ok = vcheck(fid, all(g(t < 10) == 0) && g(t == 10) == 1, 'gate shut until the first reading (10 s)') && ok;
ok = vcheck(fid, shut(1) == 615 && shut(end) == 899.5 && all(e(t >= 615 & t < 900) == 0), 'gate shut from 615 s (age 25 s) until the reading of 900 s; motor without power') && ok;
r = run_dependbench(varch('methane_interlock', 'local', 'interlock_stale_policy', 'hold_last'), cond, silent, 1);
[t, g] = dependbench_signal(r, 'interlock.gate_open');
vprint(fid, ' hold_last: gate lets power through throughout (%d), also before the first reading\n', all(g ~= 0));
ok = vcheck(fid, all(g ~= 0), 'the last reading is kept: gate stays open') && ok;
% hysteresis of the interlock: inhibit at or above 0.9 %, release at or below 0.7 %
r = run_dependbench(varch('methane_interlock', 'local', 'methane_inhibit_pct', 0.95, 'methane_release_pct', 0.3), vcond(2400, 2.5, 0.012, 'release_events', [200 120 3.0]), [], 1);
[t, inh] = dependbench_signal(r, 'interlock.inhibit'); rd = r.signals.interlock__sensor_reading_pct;
t_on = t(find(inh ~= 0 & t >= 10, 1)); t_off = t(find(inh == 0 & t > t_on, 1));
vprint(fid, ' hysteresis: inhibit at %g s with reading %.4f %% (previous %.4f %%), release at %g s with reading %.4f %% (previous %.4f %%)\n', ...
    t_on, rd.values(rd.time == t_on), rd.values(find(rd.time == t_on) - 1), t_off, rd.values(rd.time == t_off), rd.values(find(rd.time == t_off) - 1));
ok = vcheck(fid, rd.values(rd.time == t_on) >= 0.9 && rd.values(find(rd.time == t_on) - 1) < 0.9, 'inhibits at the first reading at or above 0.9 %%') && ok;
ok = vcheck(fid, rd.values(rd.time == t_off) <= 0.7 && rd.values(find(rd.time == t_off) - 1) > 0.7, 'releases at the first reading at or below 0.7 %%') && ok;

% ------------------------------------------------------------------------------------------------
vprint(fid, '\nE. The status flag "stuck" (too long in one state; it triggers nothing). stuck_after set to 100 s.\n');
r = run_dependbench(varch('overrides', {'controller.stuck_after_s', 100}), vcond(2400, 1.95, 0.010), [], 1);
[t, s] = dependbench_signal(r, 'controller.state'); [~, stuck] = dependbench_signal(r, 'controller.stuck');
entered = zeros(size(t)); last = 0; prev = 0;
for k = 1:numel(t)
    if s(k) ~= prev, last = t(k); prev = s(k); end
    entered(k) = last;
end
expected = (t - entered) > 100;
vprint(fid, ' flag raised at %d of %d decisions; first raised at %g s (state entered at %g s)\n', sum(stuck ~= 0), numel(t), t(find(stuck, 1)), entered(find(stuck, 1)));
ok = vcheck(fid, isequal(stuck ~= 0, expected), 'stuck = (time since the state was entered > stuck_after) at every decision') && ok;
r0 = run_dependbench(varch(), vcond(2400, 1.95, 0.010), [], 1);
ok = vcheck(fid, isequal(r0.signals.controller__state.values, s) && isequal(r0.signals.pump__energized.values, r.signals.pump__energized.values), ...
    'states and motor are the same as with the default stuck_after: the flag changes nothing') && ok;

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV04 %s\n', word);
fclose(fid);
end

function [bad, counts, n, bad_cmd, bad_policy] = replay(r)
% Replays the decisions of one execution against the transition table of the reference implementation.
A = r.architecture; S = r.signals;
st = S.controller__state.values; t = S.controller__state.time;
h = S.controller__water_effective_m.values; m = S.controller__methane_effective_pct.values; av = S.controller__readings_available.values ~= 0;
n = numel(st); counts = zeros(5); bad = 0; prev = 0;
for k = 1:n
    switch prev
        case 0, nxt = 1;
        case 1, if av(k) && h(k) >= A.water_high_m && m(k) < A.methane_inhibit_pct, nxt = 2; else, nxt = 1; end
        case 2, if m(k) >= A.methane_inhibit_pct, nxt = 4; elseif h(k) <= A.water_low_m, nxt = 3; else, nxt = 2; end
        case 3, if m(k) >= A.methane_inhibit_pct, nxt = 4; elseif h(k) >= A.water_high_m, nxt = 2; else, nxt = 3; end
        case 4, if m(k) <= A.methane_release_pct, nxt = 1; else, nxt = 4; end
    end
    bad = bad + (nxt ~= st(k));
    counts(prev + 1, st(k) + 1) = counts(prev + 1, st(k) + 1) + 1;
    prev = st(k);
end
% the command: issued at every decision once both readings have arrived, ON exactly in Running
cmd = S.controller__command;
bad_cmd = ~isequal(cmd.time, t(av)) + sum(cmd.values ~= (st(av) == 2));
% ages, expiry flags and the values used
bad_policy = 0;
kinds = {'water', 'm', A.water_timeout_s, A.water_stale_policy, -Inf; 'methane', 'pct', A.methane_timeout_s, A.methane_stale_policy, Inf};
for q = 1:2
    in = S.(['controller__' kinds{q, 1} '_input_' kinds{q, 2}]);
    age = S.(['controller__' kinds{q, 1} '_age_s']).values; stale = S.(['controller__' kinds{q, 1} '_stale']).values ~= 0;
    if q == 1, used = h; else, used = m; end
    for k = 1:n
        last = find(in.time <= t(k), 1, 'last');
        if isempty(last)
            bad_policy = bad_policy + (~isnan(age(k)) || stale(k));
            continue
        end
        expected_age = t(k) - in.sampled_at(last);
        expected_stale = expected_age >= kinds{q, 3};
        expected_used = in.values(last);
        if expected_stale && strcmp(kinds{q, 4}, 'fail_safe_on_timeout'), expected_used = kinds{q, 5}; end
        bad_policy = bad_policy + (abs(age(k) - expected_age) > 1e-9) + (stale(k) ~= expected_stale) + (used(k) ~= expected_used);
    end
end
end
