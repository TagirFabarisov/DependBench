function ok = v10_common_faults()
%V10_COMMON_FAULTS  One fault scenario, written once, applied on the Simulink side as on the Python side.
%
%   The file examples/common_fault_scenario.json is read here by dependbench_common_faults and in Python by
%   dependbench.adapters.common_faults.faults_from_common (tests/test_adapters.py runs it there and finds the
%   intervals 600..900, 1200..1500, 1800..2400, 2400..2700 s and 30 lost messages).
fid = vopen('v10_common_faults', 'V10  A common fault scenario for both implementations');
ok = true;
here = fileparts(fileparts(mfilename('fullpath')));
file = fullfile(here, 'examples', 'common_fault_scenario.json');
scenario = jsondecode(fileread(file));
faults = dependbench_common_faults(file);
vprint(fid, 'Scenario file: examples/common_fault_scenario.json, %d faults (kinds: offset, forced_value, held_value, absent).\n', numel(faults));
r = run_dependbench(dependbench_architecture(), dependbench_conditions('horizon_s', 3600), faults, 1);
list = scenario.faults; if isstruct(list), list = num2cell(list); end
vprint(fid, '\n  %-28s %-14s %-26s %10s %12s %12s\n', 'point', 'kind', 'toolbox fault', 'start [s]', 'first active', 'last active');
for i = 1:numel(list)
    f = list{i}; row = r.faults(i, :);
    vprint(fid, '  %-28s %-14s %-26s %10g %12g %12g\n', f.point, f.kind, row.type{1}, f.start_s, row.first_active_s, row.last_active_s);
    ok = vcheck(fid, row.activated && row.first_active_s == f.start_s, '%s: active from the scheduled instant', f.name) && ok;
    ok = vcheck(fid, row.last_active_s < f.start_s + f.duration_s && row.last_active_s >= f.start_s + f.duration_s - 10, ...
        '%s: active until the end of its %g s (last execution of the injector inside the window)', f.name, f.duration_s) && ok;
end
ok = vcheck(fid, isempty(r.unconfigured_injectors_active), 'no other injector active') && ok;
ok = vcheck(fid, r.metrics.messages_dropped == 30, 'the 30 methane messages of the 300 s window are lost (%g lost), as on the Python side', r.metrics.messages_dropped) && ok;
bad = struct('schema', 'dependbench-common-faults-1', 'faults', struct('point', 'methane_sensor.reading_pct', 'kind', 'noise', 'start_s', 100, 'duration_s', 10));
refused = false; try, dependbench_common_faults(bad); catch, refused = true; end
ok = vcheck(fid, refused, 'a kind that does not mean the same in both libraries (noise) is refused') && ok;
vprint(fid, '\n%s\n', vresult(ok));
fclose(fid);
end

function s = vresult(ok)
if ok, s = 'V10 PASSED'; else, s = 'V10 FAILED'; end
end
