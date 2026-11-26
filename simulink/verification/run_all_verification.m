function results = run_all_verification(which)
%RUN_ALL_VERIFICATION  Run the verification scripts of the Simulink implementation and keep their logs.
%
%   run_all_verification            all scripts
%   run_all_verification([4 6])     only V04 and V06
%
%   Each script writes verification/logs/<name>.log; a summary goes to verification/logs/summary.log.
%   Run from the folder simulink/ (or with it on the path) after build_riskcps_model.

here = fileparts(mfilename('fullpath'));
addpath(here); addpath(fileparts(here));
riskcps_setup();
scripts = {'v01_methane_closed_form', 'v02_balances', 'v03_pump', 'v04_controller', 'v05_architectures', 'v06_faults', 'v07_pair', 'v08_python_comparison', 'v09_environment_statistics', 'v10_common_faults'};
if nargin < 1 || isempty(which), which = 1:numel(scripts); end
results = table('Size', [0 3], 'VariableTypes', {'string', 'string', 'double'}, 'VariableNames', {'script', 'outcome', 'seconds'});
for i = which
    started = tic;
    try
        passed = feval(scripts{i});
        outcome = "PASSED"; if ~passed, outcome = "FAILED"; end
    catch e
        outcome = "ERROR: " + string(strrep(e.message, newline, ' '));
        fprintf('%s\n', getReport(e, 'extended'));
        fclose('all');
    end
    results(end + 1, :) = {string(scripts{i}), outcome, toc(started)}; %#ok<AGROW>
end
if isequal(which, 1:numel(scripts)), name = 'summary.log'; else, name = 'summary_partial.log'; end
fid = fopen(fullfile(here, 'logs', name), 'w');
release = matlabRelease;
vprint(fid, 'Verification of the Simulink implementation of the mine-pump CPS\n%s, MATLAB %s Update %d\n\n', char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm')), release.Release, release.Update);
for i = 1:height(results), vprint(fid, '%-28s %-10s %6.1f s\n', results.script(i), results.outcome(i), results.seconds(i)); end
fclose(fid);
end
