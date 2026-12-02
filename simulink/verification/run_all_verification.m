function results = run_all_verification(which, mode)
%RUN_ALL_VERIFICATION  Run the verification scripts of the Simulink implementation and keep their logs.
%
%   run_all_verification                  all scripts (about two minutes)
%   run_all_verification([4 6])           only V04 and V06
%   run_all_verification([], 'record')    all scripts, replacing the record supplied with the repository
%
%   Each script writes verification/logs_of_my_run/<name>.log, with a summary in summary.log (summary_partial.log
%   when only some scripts were run). The record supplied with the repository is in verification/logs/ and is not
%   touched unless 'record' is given; compare the two folders. Run after dependbench_setup and build_dependbench_model.
%   V08, V09 and V11 compare with the Python implementation and need its interpreter (dependbench_settings: python).

here = fileparts(mfilename('fullpath'));
addpath(here); addpath(fileparts(here));
dependbench_setup();
if nargin >= 2 && strcmp(mode, 'record'), vlogfolder('logs'); else, vlogfolder('logs_of_my_run'); end
scripts = {'v01_methane_closed_form', 'v02_balances', 'v03_pump', 'v04_controller', 'v05_architectures', 'v06_faults', 'v07_pair', 'v08_python_comparison', 'v09_environment_statistics', 'v10_common_faults', 'v11_transfer'};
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
if ~isfolder(fullfile(here, vlogfolder())), mkdir(fullfile(here, vlogfolder())); end
fid = fopen(fullfile(here, vlogfolder(), name), 'w');
release = matlabRelease;
vprint(fid, 'Verification of the Simulink implementation of the mine-pump CPS\n%s, MATLAB %s Update %d\n\n', char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm')), release.Release, release.Update);
settings = dependbench_settings();
vprint(fid, 'Fault-injection toolbox: %s\n\n', toolbox_name(settings.fiblock_path));
for i = 1:height(results), vprint(fid, '%-28s %-10s %6.1f s\n', results.script(i), results.outcome(i), results.seconds(i)); end
fclose(fid);
end

function name = toolbox_name(folder)
% The last part of the toolbox folder (the whole path can be a personal one and is not written to the record).
[~, name] = fileparts(folder);
end
