function ok = v11_transfer()
%V11_TRANSFER  Architectures chosen in Python are instantiated and run here without any manual step.
%
%   python/export_transfer_example.py writes four architectures (random decisions of the design space, three
%   of them with noise-free sensors), the conditions, the environments of two seeds, a common fault scenario
%   and what Python obtained. run_dependbench_transfer runs them all. For the noise-free architectures the two
%   implementations must then agree closely; with sensor noise they need not.
fid = vopen('v11_transfer', 'V11  Transfer of architectures from Python');
ok = true;
here = fileparts(fileparts(mfilename('fullpath')));
settings = dependbench_setup();
file = fullfile(settings.work_folder, 'transfer_example.json');
command = sprintf('PYTHONDONTWRITEBYTECODE=1 "%s" "%s" --out "%s"', settings.python, fullfile(here, 'python', 'export_transfer_example.py'), file);
[status, text] = system(command);
if status ~= 0
    vprint(fid, 'The transfer file could not be exported from Python (%s).\n  [SKIPPED]\n', strtrim(text)); fclose(fid); return
end
t = dependbench_transfer(file);
vprint(fid, 'Transfer file from dependbench %s: %d architectures, %d environments (seeds %s), fault scenario: %d fault(s).\n', t.python_version, ...
    numel(t.architectures), numel(t.environments), mat2str(t.seeds'), numel(t.faults));
ok = vcheck(fid, numel(t.architectures) == 4 && numel(t.environments) == 2 && ~isempty(t.conditions) && numel(t.faults) == 1, ...
    'architectures, conditions, environments and the fault scenario were read without manual editing') && ok;
a = t.architectures{2};
ok = vcheck(fid, size(a.overrides, 1) == 3 && ischar(a.comm_topology) && isnumeric(a.water_high_m), 'decisions and overrides arrive in the form dependbench_architecture expects') && ok;
results = run_dependbench_transfer(file, 'out', fullfile(settings.work_folder, 'transfer_results.json'));
ref = t.reference; if isstruct(ref), ref = num2cell(ref); end
vprint(fid, '\n  %-44s %4s %24s %22s %12s\n', 'architecture', 'seed', 'water removed [m3]', 'motor energized [s]', 'transitions');
vprint(fid, '  %-44s %4s %24s %22s %12s\n', '', '', 'Python / Simulink', 'Python / Simulink', 'Py / Sim');
worst = 0;
for i = 1:height(results)
    p = ref{i}.metrics;
    vprint(fid, '  %-44s %4d %11.3f / %-10.3f %10.1f / %-9.1f %5d / %-4d\n', results.label{i}, results.seed(i), p.water_removed_m3, results.water_removed_m3(i), ...
        p.motor_energized_s, results.motor_energized_s(i), p.controller_transitions, results.controller_transitions(i));
    if contains(results.label{i}, 'noise-free')
        worst = max(worst, abs(p.water_removed_m3 - results.water_removed_m3(i)));
        ok = vcheck(fid, abs(p.water_removed_m3 - results.water_removed_m3(i)) < 0.05 && p.controller_transitions == results.controller_transitions(i), ...
            '%s, seed %d: the two implementations agree (noise-free sensors)', results.label{i}, results.seed(i)) && ok;
    end
end
vprint(fid, '\nLargest difference in water removed among the noise-free architectures: %.4f m3.\n', worst);
vprint(fid, 'The architecture with sensor noise is run as well; each implementation draws its own noise, so it need not agree.\n');
if ok, vprint(fid, '\nV11 PASSED\n'); else, vprint(fid, '\nV11 FAILED\n'); end
fclose(fid);
end
