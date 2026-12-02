function exo = dependbench_load_exogenous(file)
%DEPENDBENCH_LOAD_EXOGENOUS  Load an environment exported from the Python reference implementation.
%
%   exo = dependbench_load_exogenous('environment.json')
%   exo = dependbench_load_exogenous(decoded_structure)        % e.g. one environment of a transfer file
%
%   The file is written by python/export_exogenous.py from dependbench.generate_exogenous(conditions, seed).
%   The result has the fields of dependbench_generate_exogenous and can be given to run_dependbench through
%   the option 'exogenous', so that one identical environment (initial state, inflow of every step,
%   surges, methane release events, ventilation schedule) is run in both implementations.
%   The sensors' noise is not part of the environment: it is drawn inside each implementation.

if isstruct(file), data = file; else, data = jsondecode(fileread(file)); end       % a file, or its decoded content
exo.seed = data.seed;
exo.dt = data.dt;
exo.n_steps = data.n_steps;
exo.initial_level_m = data.initial_level_m;
exo.initial_methane_pct = data.initial_methane_pct;
exo.inflow_m3_s = data.inflow_m3_s(:);
exo.surge_m3 = data.surge_m3(:);
exo.surges = reshape(data.surges, [], 2);
if isempty(data.releases)
    exo.releases = table(cell(0, 1), zeros(0, 1), zeros(0, 1), zeros(0, 1), zeros(0, 1), ...
        'VariableNames', {'event_id', 'onset_s', 'duration_s', 'total_volume_m3', 'rate_m3_s'});
else
    r = data.releases;
    exo.releases = table({r.event_id}', [r.onset_s]', [r.duration_s]', [r.total_volume_m3]', [r.total_volume_m3]' ./ [r.duration_s]', ...
        'VariableNames', {'event_id', 'onset_s', 'duration_s', 'total_volume_m3', 'rate_m3_s'});
end
exo.ventilation_schedule = reshape(data.ventilation_schedule, [], 2);
stream = RandStream.create('mrg32k3a', 'NumStreams', 8, 'StreamIndices', 8, 'Seed', data.seed);
exo.sensor_noise_seed = struct('water_sensor', randi(stream, 2^31 - 2), 'methane_sensor', randi(stream, 2^31 - 2), ...
    'interlock_sensor', randi(stream, 2^31 - 2));
exo.source = 'python';
if isfield(data, 'exogenous_scenario_id'), exo.python_exogenous_scenario_id = data.exogenous_scenario_id; end
if isfield(data, 'conditions'), exo.python_conditions = data.conditions; end
end
