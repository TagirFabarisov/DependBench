function ok = v08_python_comparison()
%V08_PYTHON_COMPARISON  The Simulink implementation beside the Python reference in identical environments.
%
%   No random input differs between the two sides: the environment is either free of random inputs
%   or exported from Python, and the sensors are noise-free on both sides. Nothing has been tuned to
%   make the numbers agree; the differences that remain are reported and explained.
fid = vopen('v08_python_comparison', 'V08  Comparison with the Python reference implementation in identical environments');
ok = true;
settings = dependbench_settings();
here = fileparts(mfilename('fullpath'));
work = fullfile(settings.work_folder, 'comparison');
if ~isfolder(work), mkdir(work); end
if ~isfile(settings.python)
    vprint(fid, 'NOT CARRIED OUT: the Python interpreter of the reference implementation was not found at %s\n', settings.python);
    fclose(fid); ok = false; return
end
quiet_py = '{"overrides": {"water_sensor.noise_std_m": 0.0, "methane_sensor.noise_std_pct": 0.0, "interlock_sensor.noise_std_pct": 0.0}';

% ---------------------------------------------------------------------------------------------
vprint(fid, 'Case 1. No random input at all: constant inflow 0.01 m3/s, no surges, two explicit methane releases\n');
vprint(fid, '        (900 s: 3 m3 in 120 s; 2200 s: 6 m3 in 300 s), initial level 1.8 m, initial methane 0.4 %%, 3600 s,\n');
vprint(fid, '        default architecture with noise-free sensors.\n');
cond_py = '{"horizon_s": 3600, "inflow_mean_m3_s": 0.01, "inflow_std_m3_s": 0.0, "stochastic_releases": false, "release_events": [[900, 120, 3.0], [2200, 300, 6.0]], "initial_level_m": 1.8, "initial_methane_pct": 0.4, "overrides": {"sump.surge_rate_per_s": 0.0}}';
cond = dependbench_conditions('horizon_s', 3600, 'inflow_mean_m3_s', 0.01, 'inflow_std_m3_s', 0, 'stochastic_releases', false, ...
    'release_events', [900 120 3; 2200 300 6], 'initial_level_m', 1.8, 'initial_methane_pct', 0.4, 'overrides', {'sump.surge_rate_per_s', 0});
ref = python_reference(settings, here, work, 'case1', 1, [quiet_py '}'], cond_py, '[]');
r = run_dependbench(varch(), cond, [], 1);
versions = ref.versions;
vprint(fid, '        Python: dependbench %s, fiblock %s, NumPy %s, model profile %s %s. Simulink: %s, %s, step %g s.\n\n', versions.dependbench, versions.fiblock, versions.numpy, ...
    versions.model_profile, versions.model_profile_version, r.provenance.matlab_release, r.provenance.solver, r.provenance.fixed_step_s);
ok = compare(fid, r, ref) && ok;

% ---------------------------------------------------------------------------------------------
vprint(fid, '\nCase 1b. Case 1 again, with the Python physics step set to the Simulink solver step (physics_dt_s = 0.5 s).\n');
vprint(fid, '         In Python the motor''s electrical state changes on the physics grid; a command that arrives 0.5 s after a decision\n');
vprint(fid, '         acts at the next whole second with a 1 s grid and at once with a 0.5 s grid, as it does in Simulink.\n\n');
ref = python_reference(settings, here, work, 'case1b', 1, [quiet_py '}'], strrep(cond_py, '{"horizon_s": 3600,', '{"horizon_s": 3600, "physics_dt_s": 0.5,'), '[]');
ok = compare(fid, r, ref) && ok;

% ---------------------------------------------------------------------------------------------
vprint(fid, '\nCase 2. The same case with the slow link (latency 2 s) and the independent interlock.\n\n');
ref = python_reference(settings, here, work, 'case2', 1, [quiet_py ', "link": "slow", "methane_interlock": "local"}'], cond_py, '[]');
r = run_dependbench(varch('link', 'slow', 'methane_interlock', 'local'), cond, [], 1);
ok = compare(fid, r, ref) && ok;

% ---------------------------------------------------------------------------------------------
vprint(fid, '\nCase 3. A stochastic environment exported from Python: nominal scenario, seed 1, 7200 s (inflow of every step,\n');
vprint(fid, '        surges, release events and initial state from dependbench.generate_exogenous), noise-free sensors, default architecture.\n');
env_file = fullfile(work, 'environment_nominal_seed1.json');
run_python(settings, sprintf('"%s" --out "%s" --seed 1 --conditions ''{"scenario": "nominal", "horizon_s": 7200}''', fullfile(fileparts(here), 'python', 'export_exogenous.py'), env_file));
exo = dependbench_load_exogenous(env_file);
vprint(fid, '        environment %s: initial level %.4f m, initial methane %.4f %%, %d surges, %d release events\n\n', exo.python_exogenous_scenario_id, exo.initial_level_m, ...
    exo.initial_methane_pct, size(exo.surges, 1), height(exo.releases));
ref = python_reference(settings, here, work, 'case3', 1, [quiet_py '}'], '{"scenario": "nominal", "horizon_s": 7200}', '[]');
r = run_dependbench(varch(), dependbench_conditions(), [], 1, 'exogenous', exo);
ok = vcheck(fid, strcmp(ref.exogenous_scenario_id, exo.python_exogenous_scenario_id), 'the Python execution used the exported environment (%s)', ref.exogenous_scenario_id) && ok;
ok = compare(fid, r, ref) && ok;

% ---------------------------------------------------------------------------------------------
vprint(fid, '\nCase 4. Case 3 with a fault: every message on the methane link lost from 1800 s to 2400 s\n');
vprint(fid, '        (Python: PacketLoss(1.0) at methane_link.message; Simulink: ''Network: Package drop'' at methane_link.message, whose flag\n');
vprint(fid, '        suppresses delivery). Controller policy for an expired methane reading: fail_safe_on_timeout (default).\n\n');
ref = python_reference(settings, here, work, 'case4', 1, [quiet_py '}'], '{"scenario": "nominal", "horizon_s": 7200}', ...
    '[{"point": "methane_link.message", "fault": "PacketLoss", "value": 1.0, "onset_s": 1800, "duration_s": 600}]');
f = dependbench_fault('methane_link.message', 'Network: Package drop', 0, 'Deterministic', 1800, 'Constant time', 600);
r = run_dependbench(varch(), dependbench_conditions(), f, 1, 'exogenous', exo);
ok = compare(fid, r, ref) && ok;
st = r.signals.controller__methane_stale; ps = ref.signals.controller_methane_stale;
vprint(fid, '  methane reading reported expired: Simulink %g..%g s (%d decisions), Python %g..%g s (%d decisions)\n', st.time(find(st.values, 1)), st.time(find(st.values, 1, 'last')), sum(st.values ~= 0), ...
    ps.time(find(ps.values, 1)), ps.time(find(ps.values, 1, 'last')), sum(ps.values ~= 0));
ok = vcheck(fid, isequal(st.time(st.values ~= 0), ps.time(ps.values ~= 0)), 'the reading is reported expired at the same decisions on both sides') && ok;
vprint(fid, '  messages dropped: Simulink %d, Python %d\n', r.metrics.messages_dropped, ref.metrics.messages_dropped);
ok = vcheck(fid, r.metrics.messages_dropped == ref.metrics.messages_dropped, 'the same number of messages is lost') && ok;

word = 'COMPLETED (identical environments confirmed; differences reported above)'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV08 %s\n', word);
fclose(fid);
end

function ok = compare(fid, r, ref)
% Prints the main quantities of the two executions side by side. Python stamps the state reached at the
% end of a step, and a quantity that held during a step, with the END of the step; Simulink stamps a
% quantity with the instant at which it holds. The comparison is made at the whole seconds 1 .. horizon.
ok = true;
S = r.signals; R = ref.signals; h = r.provenance.fixed_step_s;
tp = R.sump_level_m.time(:); dtp = tp(2) - tp(1);                        % the Python physics step
[~, at] = ismember(tp, S.sump__level_m.time);
% --- the environment
py_inflow = R.sump_inflow_total_m3_s.values(:);                          % during the step that ends at tp
sim_inflow = interp1(S.sump__inflow_total_m3_s.time, S.sump__inflow_total_m3_s.values, tp - dtp, 'previous');   % held over its inflow step
d_inflow = max(abs(py_inflow - sim_inflow));
[~, at_h] = ismember(tp, S.methane__emitted_m3.time);
py_emitted = cumsum(R.methane_emission_m3_s.values(:)) * dtp;            % step means x step
d_emitted = max(abs(py_emitted - S.methane__emitted_m3.values(at_h)));
same_start = S.sump__level_m.values(1) == ref.initial.water_level_m && abs(S.methane__concentration_pct.values(1) - ref.initial.methane_pct) < 1e-12;
ok = vcheck(fid, d_inflow < 1e-15 && d_emitted < 1e-9 && same_start, ...
    'identical environment: same initial state, inflow of every step equal (largest difference %.2g m3/s), cumulative methane emission equal (%.2g m3)', d_inflow, d_emitted) && ok;
vprint(fid, '  computing time of the execution alone: Simulink %.2f s, Python %.3f s\n', r.provenance.wall_time_s, ref.wall_time_s);
% --- trajectories
d_level = S.sump__level_m.values(at) - R.sump_level_m.values(:);
d_conc = S.methane__concentration_pct.values(at) - R.methane_concentration_pct.values(:);
d_speed = S.pump__speed_fraction.values(at) - R.pump_speed_fraction.values(:);
vprint(fid, '  %-34s %14s %14s\n', sprintf('trajectory (every %g s)', dtp), 'largest |diff|', 'mean |diff|');
vprint(fid, '  %-34s %14.3g %14.3g\n', 'water level [m]', max(abs(d_level)), mean(abs(d_level)));
vprint(fid, '  %-34s %14.3g %14.3g\n', 'methane concentration [%]', max(abs(d_conc)), mean(abs(d_conc)));
vprint(fid, '  %-34s %14.3g %14.3g\n', 'rotor speed [1]', max(abs(d_speed)), mean(abs(d_speed)));
% --- controller
codes = containers.Map({'Stopped', 'Ready', 'Running', 'WaterLowStopped', 'MethaneHighStopped'}, 0:4);
py_state = cellfun(@(s) codes(s), R.controller_state.values(:));
py_time = R.controller_state.time(:);
same_grid = isequal(py_time, S.controller__state.time);
n_diff = NaN; if same_grid, n_diff = sum(py_state ~= S.controller__state.values); end
vprint(fid, '  controller decisions: %d on both sides (%d); decisions with a different state: %d\n', numel(py_time), same_grid, n_diff);
sim_changes = changes_of(S.controller__state.time, S.controller__state.values); py_changes = changes_of(py_time, py_state);
vprint(fid, '  changes of state (time: new state), Simulink | Python:\n');
names = {'Stopped', 'Ready', 'Running', 'WaterLowStopped', 'MethaneHighStopped'};
for i = 1:max(size(sim_changes, 1), size(py_changes, 1))
    a = ''; b = '';
    if i <= size(sim_changes, 1), a = sprintf('%6g: %s', sim_changes(i, 1), names{sim_changes(i, 2) + 1}); end
    if i <= size(py_changes, 1), b = sprintf('%6g: %s', py_changes(i, 1), names{py_changes(i, 2) + 1}); end
    mark = ''; if ~strcmp(a, b), mark = '   <- differs'; end
    if i <= 14 || ~strcmp(a, b), vprint(fid, '      %-30s | %-30s%s\n', a, b, mark); end
end
if max(size(sim_changes, 1), size(py_changes, 1)) > 14, vprint(fid, '      (%d changes on the Simulink side, %d on the Python side; identical ones beyond the 14th are not listed)\n', size(sim_changes, 1), size(py_changes, 1)); end
same_sequence = isequal(sim_changes(:, 2), py_changes(:, 2));
shift = NaN; if same_sequence, shift = max(abs(sim_changes(:, 1) - py_changes(:, 1))); end
vprint(fid, '  same sequence of states: %d; largest difference between the times of corresponding changes: %g s\n', same_sequence, shift);
% --- motor: instants at which the electrical state changes
e = S.pump__energized; sim_sw = e.time(find(diff(e.values) ~= 0) + 1);
pe = R.pump_energized.values(:); py_sw = tp(find(diff(pe) ~= 0) + 1) - dtp;     % start of the first step with the new state
if numel(sim_sw) == numel(py_sw) && ~isempty(sim_sw)
    vprint(fid, '  motor switching instants: %d on both sides; Simulink minus Python: %s s (first %d)\n', numel(sim_sw), mat2str((sim_sw(1:min(end, 8)) - py_sw(1:min(end, 8)))'), min(8, numel(sim_sw)));
else
    vprint(fid, '  motor switching instants: %d (Simulink), %d (Python)\n', numel(sim_sw), numel(py_sw));
end
% --- descriptive quantities
vprint(fid, '  %-34s %14s %14s %14s\n', 'quantity', 'Simulink', 'Python', 'difference');
list = {'water_incoming_m3', 'water_removed_m3', 'peak_water_level_m', 'final_water_level_m', 'time_above_flood_level_s', 'pump_electrical_energy_kwh', 'motor_energized_s', ...
    'pump_discharging_s', 'motor_energization_changes', 'peak_methane_pct', 'final_methane_pct', 'methane_time_above_1pct_s', 'motor_energized_above_1pct_s', ...
    'methane_emitted_m3', 'methane_exhausted_m3', 'ventilation_air_volume_m3', 'controller_transitions', 'messages_sent', 'messages_delivered', 'messages_dropped'};
for i = 1:numel(list)
    a = r.metrics.(list{i}); b = ref.metrics.(list{i});
    vprint(fid, '  %-34s %14.6g %14.6g %14.3g\n', list{i}, a, b, a - b);
end
vprint(fid, '  balance residuals: water %.2g m3 (Simulink) %.2g m3 (Python); methane %.2g m3 (Simulink) %.2g m3 (Python)\n', r.metrics.water_balance_residual_m3, ...
    ref.metrics.water_balance_residual_m3, r.metrics.methane_mass_balance_residual_m3, ref.metrics.methane_mass_balance_residual_m3);
if isfield(S, 'interlock__gate_open') && isfield(R, 'interlock_gate_open')
    g = S.interlock__gate_open; [~, gs] = ismember(tp - dtp, g.time);
    vprint(fid, '  interlock gate: steps during which the gate state differs: %d of %d\n', sum(g.values(gs) ~= R.interlock_gate_open.values(:)), numel(tp));
end
end

function c = changes_of(t, s)
k = [1; find(diff(s) ~= 0) + 1];
c = [t(k), s(k)];
end

function ref = python_reference(settings, here, work, tag, seed, arch_json, cond_json, faults_json)
out = fullfile(work, ['python_reference_' tag '.json']);
run_python(settings, sprintf('"%s" --out "%s" --seed %d --architecture ''%s'' --conditions ''%s'' --faults ''%s''', ...
    fullfile(fileparts(here), 'python', 'reference_run.py'), out, seed, arch_json, cond_json, faults_json));
ref = jsondecode(fileread(out));
end

function run_python(settings, arguments)
% the reference implementation is only read; Python is told not to write compiled files into it
[status, text] = system(sprintf('PYTHONDONTWRITEBYTECODE=1 "%s" %s', settings.python, arguments));
if status ~= 0, error('dependbench:verification', 'The Python reference could not be run: %s', text); end
end
