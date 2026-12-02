function pair = run_dependbench_pair(arch, cond, faults, seed, varargin)
%RUN_DEPENDBENCH_PAIR  A matched pair: the same architecture in the same environment, without and with faults.
%
%   pair = run_dependbench_pair(arch, cond, faults, seed)
%   pair = run_dependbench_pair(arch, cond, faults, seed, 'exogenous', exo, 'fault_seed', n, 'settings', settings)
%
%   The environment (initial state, inflow, surges, methane releases, ventilation schedule) and the
%   seeds of the sensors' noise are made once and given to both executions.
%
%   pair.nominal, pair.faulty    results of run_dependbench
%   pair.exogenous               the shared environment
%   pair.shared                  what was compared to confirm that the two executions had the same
%                                environment (the recorded external inputs and the initial state),
%                                with pair.environment_identical = true when all are equal
%   pair.metric_differences      table: metric, nominal, faulty, faulty - nominal

if nargin < 1, arch = []; end
if nargin < 2 || isempty(cond), cond = dependbench_conditions(); end
if nargin < 3, faults = []; end
if nargin < 4 || isempty(seed), seed = 0; end
exo = [];
for i = 1:2:numel(varargin)
    if strcmp(varargin{i}, 'exogenous'), exo = varargin{i + 1}; varargin([i, i + 1]) = []; break, end
end
cond = dependbench_conditions(cond);
if isempty(exo), exo = dependbench_generate_exogenous(cond, seed); end
pair.nominal = run_dependbench(arch, cond, [], seed, 'exogenous', exo, varargin{:});
pair.faulty = run_dependbench(arch, cond, faults, seed, 'exogenous', exo, varargin{:});
pair.exogenous = exo;

a = pair.nominal.signals; b = pair.faulty.signals;
shared = struct();
shared.initial_level_m = a.sump__level_m.values(1) == b.sump__level_m.values(1);
shared.initial_methane_pct = a.methane__concentration_pct.values(1) == b.methane__concentration_pct.values(1);
shared.inflow_total = isequal(a.sump__inflow_total_m3_s.values, b.sump__inflow_total_m3_s.values);
shared.inflow_background = isequal(a.sump__inflow_background_m3_s.values, b.sump__inflow_background_m3_s.values);
shared.methane_emission = isequal(a.methane__emission_m3_s.values, b.methane__emission_m3_s.values);
shared.surges = isequal(a.sump__surge_m3.values, b.sump__surge_m3.values);
shared.sensor_noise_seeds = isequal(pair.nominal.exogenous.sensor_noise_seed, pair.faulty.exogenous.sensor_noise_seed);
pair.shared = shared;
pair.environment_identical = all(structfun(@(x) x, shared));

names = fieldnames(pair.nominal.metrics);
nominal = cellfun(@(n) pair.nominal.metrics.(n), names);
faulty = cellfun(@(n) pair.faulty.metrics.(n), names);
pair.metric_differences = table(names, nominal, faulty, faulty - nominal, 'VariableNames', {'metric', 'nominal', 'faulty', 'difference'});
end
