function t = dependbench_transfer(file)
%DEPENDBENCH_TRANSFER  Read architectures (and what came with them) exported from the Python implementation.
%
%   t = dependbench_transfer('selected.json')
%
%   The file is written in Python by dependbench.adapters.simulink.export_transfer(path, architectures,
%   conditions, seeds, faults, reference). Nothing has to be edited by hand:
%
%     t.labels          names given to the architectures in Python
%     t.architectures   cell array of architectures, each ready for run_dependbench (dependbench_architecture)
%     t.architecture_ids  Python's identifiers of these architectures
%     t.conditions      the operating conditions (dependbench_conditions), or [] if none were exported
%     t.environments    cell array: the complete environment of each exported seed (dependbench_load_exogenous)
%     t.seeds           the seeds of these environments
%     t.faults          the common fault scenario (dependbench_common_faults), or []
%     t.reference       what the Python implementation obtained per architecture and seed, if exported
%
%   To run them all: run_dependbench_transfer(file). To study one as a model:
%     r = run_dependbench(t.architectures{1}, t.conditions, t.faults, t.seeds(1), 'exogenous', t.environments{1});
%   and open dependbench_minepump.slx.

data = jsondecode(fileread(file));
if ~isfield(data, 'schema') || ~any(strcmp(data.schema, {'dependbench-simulink-transfer-1', 'riskcps-simulink-transfer-1'}))
    error('dependbench:transfer', '%s is not a transfer file written by dependbench.adapters.simulink.export_transfer.', file);
end
list = data.architectures; if isstruct(list), list = num2cell(list); end
n = numel(list);
t = struct('labels', {cell(n, 1)}, 'architectures', {cell(n, 1)}, 'architecture_ids', {cell(n, 1)}, 'conditions', [], ...
    'environments', {{}}, 'seeds', [], 'faults', [], 'reference', [], 'python_version', '');
if isfield(data, 'dependbench_version') && ~isempty(data.dependbench_version), t.python_version = data.dependbench_version; end
if isfield(data, 'riskcps_version') && ~isempty(data.riskcps_version), t.python_version = data.riskcps_version; end   % files written under the former name
for i = 1:n
    a = list{i};
    s = a.decisions;
    s.overrides = pairs(a.overrides);
    t.labels{i} = a.label; t.architecture_ids{i} = a.architecture_id;
    t.architectures{i} = dependbench_architecture(s);
end
if isfield(data, 'conditions') && ~isempty(data.conditions)
    c = data.conditions; args = {};
    names = fieldnames(c);
    for k = 1:numel(names)
        v = c.(names{k});
        switch names{k}
            case 'overrides', v = pairs(v);
            case 'release_events', v = reshape(v, [], 3); if isempty(v), v = zeros(0, 3); end
            case 'ventilation_schedule', v = reshape(v, [], 2); if isempty(v), v = zeros(0, 2); end
        end
        args = [args, {names{k}, v}]; %#ok<AGROW>
    end
    t.conditions = dependbench_conditions(args{:});
end
env = []; if isfield(data, 'environments'), env = data.environments; end
if isstruct(env), env = num2cell(env); end
t.environments = cell(numel(env), 1); t.seeds = zeros(numel(env), 1);
for i = 1:numel(env)
    t.environments{i} = dependbench_load_exogenous(env{i});
    t.seeds(i) = env{i}.seed;
end
if isfield(data, 'faults') && ~isempty(data.faults), t.faults = dependbench_common_faults(data.faults); end
if isfield(data, 'reference') && ~isempty(data.reference), t.reference = data.reference; end
end

function p = pairs(v)
% [[key, value], ...] as decoded from JSON -> an N-by-2 cell array {key, value; ...}
p = cell(0, 2);
if isempty(v), return, end
if iscell(v) && size(v, 2) == 2 && ~iscell(v{1}), p = v; return, end
if ~iscell(v), v = num2cell(v, 2); end
for i = 1:numel(v)
    item = v{i};
    if iscell(item), p(end + 1, :) = {char(item{1}), item{2}}; else, p(end + 1, :) = {char(item(1)), item(2)}; end %#ok<AGROW>
end
end
