function results = run_dependbench_transfer(file, varargin)
%RUN_DEPENDBENCH_TRANSFER  Run, in Simulink, every architecture of a transfer file exported from Python.
%
%   results = run_dependbench_transfer('selected.json')
%   results = run_dependbench_transfer('selected.json', 'out', 'simulink_results.json')
%
%   The file is written by dependbench.adapters.simulink.export_transfer. Each architecture is run in each
%   exported environment (the environment Python generates for that seed), under the exported
%   conditions, with the exported fault scenario if there is one. Nothing in the diagram is edited.
%   A fault's start time is read as in Python: from the first execution of its injector at or after it.
%   If no environment was exported, each architecture is run once in an environment generated here
%   (seed 0) under the exported or the default conditions.
%
%   results   a table with one row per architecture and seed: label, architecture_id, seed, faulted,
%             and the physical metrics under the names Python uses. With 'out' the same rows are
%             written as JSON, which dependbench.adapters.simulink.load_simulink_results reads in Python.
%
%   The two implementations are not numerically equivalent: each draws its own sensor noise. Compare
%   behaviour over several seeds, or make the sensors noise-free in the architecture's overrides.

opt = struct('out', '');
for i = 1:2:numel(varargin), opt.(varargin{i}) = varargin{i + 1}; end
t = dependbench_transfer(file);
cond = t.conditions; if isempty(cond), cond = dependbench_conditions(); end
runs = max(1, numel(t.environments));
rows = cell(0, 1);
for i = 1:numel(t.architectures)
    for j = 1:runs
        if isempty(t.environments)
            seed = 0; r = run_dependbench(t.architectures{i}, cond, t.faults, seed, 'align_fault_starts', true);
        else
            seed = t.seeds(j); r = run_dependbench(t.architectures{i}, cond, t.faults, seed, 'exogenous', t.environments{j}, 'align_fault_starts', true);
        end
        row = struct('label', t.labels{i}, 'architecture_id', t.architecture_ids{i}, 'seed', seed, 'faulted', ~isempty(t.faults));
        names = fieldnames(r.metrics);
        for k = 1:numel(names), row.(names{k}) = r.metrics.(names{k}); end
        rows{end + 1, 1} = row; %#ok<AGROW>
    end
end
results = struct2table([rows{:}]', 'AsArray', true);
if ~isempty(opt.out)
    payload = struct('schema', 'dependbench-simulink-results-1', 'source', dependbench_file_name(file), 'matlab', version, 'rows', {[rows{:}]'});
    fid = fopen(opt.out, 'w'); fprintf(fid, '%s', jsonencode(payload)); fclose(fid);
end
end

function name = dependbench_file_name(file)
% The name of the transfer file without its folder (a folder can be a personal path and is not written to the results).
[~, base, ext] = fileparts(file);
name = [base ext];
end
