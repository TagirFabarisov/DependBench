% Run in Simulink every architecture exported by export_for_simulink.py (specification section 14).
%
%   From the repository root, in MATLAB R2024b:   run('paper/experiments/run_simulink_transfer.m')
%
% Nothing in the diagram is edited: each architecture is instantiated from the exported decisions
% (dependbench_architecture), run in the exported environments, with the exported fault if there is one.
% Written to paper/data/simulink/: results_<file>.json (the metrics of every run, under Python's names),
% parameters_<label>.json (every parameter as resolved by the Simulink side for that architecture, for
% comparison with Python's), and simulink_log.txt.
here = fileparts(mfilename('fullpath'));
root = fileparts(fileparts(here));
data = fullfile(root, 'paper', 'data', 'simulink');
cd(fullfile(root, 'simulink'));
dependbench_setup;
if ~isfile('dependbench_minepump.slx'), build_dependbench_model; end
manifest = jsondecode(fileread(fullfile(data, 'transfer_manifest.json')));
names = fieldnames(manifest.files);
fid = fopen(fullfile(data, 'simulink_log.txt'), 'w');
release = matlabRelease;
fprintf(fid, 'MATLAB %s Update %d, %s\n', release.Release, release.Update, char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm')));
for i = 1:numel(names)
    file = fullfile(data, manifest.files.(names{i}));
    started = tic;
    results = run_dependbench_transfer(file, 'out', fullfile(data, ['results_' names{i} '.json']));
    fprintf(fid, '%-12s %3d executions in %6.1f s\n', names{i}, height(results), toc(started));
    fprintf('%-12s %3d executions in %6.1f s\n', names{i}, height(results), toc(started));
end
t = dependbench_transfer(fullfile(data, manifest.files.F0));
for i = 1:numel(t.architectures)
    P = dependbench_resolve(t.architectures{i}, t.conditions, t.environments{1}, dependbench_settings());
    out = fopen(fullfile(data, ['parameters_' t.labels{i} '.json']), 'w');
    fprintf(out, '%s', jsonencode(P, 'PrettyPrint', true));
    fclose(out);
end
fprintf(fid, 'finished\n');
fclose(fid);
