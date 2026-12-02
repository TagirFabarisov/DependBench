function profile = dependbench_parameters()
%DEPENDBENCH_PARAMETERS  The model profile of the mine-pump CPS: every parameter in one place.
%
%   profile = dependbench_parameters()
%
%   The names and the values are those of the Python reference implementation
%   (dependbench.profiles, profile "minepump_v2_illustrative", version 2.0; see
%   docs/REFERENCE_TABLES.md). A Python key "pump.rated_flow_m3_s" is the MATLAB field
%   profile.parameters.pump.rated_flow_m3_s.
%
%   EVERY NUMBER BELOW IS AN ILLUSTRATIVE BENCHMARK PARAMETER. None is measured mine
%   data; none has been validated against an experiment.
%
%   Fields of the result
%     id, version, status        identity of the profile (as in Python)
%     parameters                 values that do not depend on a variant (nested structure)
%     variants                   variants.<decision>.<option> = cell {key, value; ...}
%     scenarios                  scenarios.<name> = inflow statistics and methane release rate
%     table                      one row per parameter: key, value, unit, variant, meaning
%     environment_prefixes       keys that belong to the environment (changed through
%                                conditions.overrides); all others belong to components
%                                (changed through architecture.overrides)

profile.id = 'minepump_v2_illustrative';
profile.version = '2.0';
profile.status = 'illustrative_not_validated';
profile.environment_prefixes = {'station.', 'methane.', 'sump.'};

% key, value, unit, meaning
base = {
    % ---- environment
    'station.volume_m3',                 300.0,            'm3',   'ventilated volume of the pump station'
    'methane.background_m3_s',           0.0045,           'm3/s', 'steady methane emission into the station'
    'methane.initial_mean_pct',          0.5,              '%',    'mean of the initial methane concentration'
    'methane.initial_std_pct',           0.1,              '%',    'spread of the initial methane concentration'
    'methane.release_duration_s',        120.0,            's',    'duration of a stochastic release episode, rectangular'
    'methane.release_volume_scale_m3',   1.5,              'm3',   'scale of the exponential law of a release''s methane volume'
    'methane.release_volume_cap_m3',     4.5,              'm3',   'cap of a release''s methane volume: min(Exp(scale), cap); a design proposal, not a geological maximum'
    'sump.area_m2',                      10.0,             'm2',   'cross-section of the sump'
    'sump.initial_level_mean_m',         1.5,              'm',    'mean of the initial water level'
    'sump.initial_level_std_m',          0.3,              'm',    'spread of the initial water level'
    'sump.inflow_correlation_time_s',    -1.0 / log(0.99), 's',    'correlation time of the slow inflow variation, -1/ln(0.99) s'
    'sump.surge_rate_per_s',             1.0 / 5400.0,     '1/s',  'rate of sudden water influx events (Poisson in physical time)'
    'sump.surge_volume_mean_m3',         3.0,              'm3',   'mean volume of a surge (exponential)'
    'sump.flood_level_m',                3.0,              'm',    'level above which time is reported as overflow (an observation, no physical diversion)'
    % ---- components
    'ventilation.passive_flow_m3_s',     0.0,              'm3/s', 'air flow that remains when the ventilation is not available'
    'ventilation.response_time_s',       0.0,              's',    'first-order response time of the air flow; 0 = immediate'
    'pump.shutoff_head_m',               12.0,             'm',    'head at full speed and zero flow, H0'
    'pump.static_head_m',                4.0,              'm',    'static head the pump works against, Hs'
    'controller.period_s',               5.0,              's',    'period of the supervisory controller''s decisions'
    'controller.stuck_after_s',          3600.0,           's',    'time in one state after which the controller''s stuck status flag is raised (a status only)'
    'interlock.response_delay_s',        0.0,              's',    'delay between the interlock''s decision and its gate'
    };

% decision, option, key, value, unit, meaning
variant = {
    'water_sensor',     'basic',    'water_sensor.period_s',          10.0, 's',    'sampling period of the water-level sensor'
    'water_sensor',     'basic',    'water_sensor.noise_std_m',       0.05, 'm',    'standard deviation of the water-level sensor''s white noise'
    'water_sensor',     'precise',  'water_sensor.period_s',          5.0,  's',    'sampling period of the water-level sensor'
    'water_sensor',     'precise',  'water_sensor.noise_std_m',       0.01, 'm',    'standard deviation of the water-level sensor''s white noise'
    'methane_sensor',   'basic',    'methane_sensor.period_s',        10.0, 's',    'sampling period of the controller''s methane sensor'
    'methane_sensor',   'basic',    'methane_sensor.noise_std_pct',   0.05, '%',    'standard deviation of the methane sensor''s white noise'
    'methane_sensor',   'precise',  'methane_sensor.period_s',        5.0,  's',    'sampling period of the controller''s methane sensor'
    'methane_sensor',   'precise',  'methane_sensor.noise_std_pct',   0.01, '%',    'standard deviation of the methane sensor''s white noise'
    'interlock_sensor', 'basic',    'interlock_sensor.period_s',      10.0, 's',    'sampling period of the interlock''s own methane sensor'
    'interlock_sensor', 'basic',    'interlock_sensor.noise_std_pct', 0.05, '%',    'standard deviation of the interlock sensor''s white noise'
    'interlock_sensor', 'precise',  'interlock_sensor.period_s',      5.0,  's',    'sampling period of the interlock''s own methane sensor'
    'interlock_sensor', 'precise',  'interlock_sensor.noise_std_pct', 0.01, '%',    'standard deviation of the interlock sensor''s white noise'
    'link',             'slow',     'link.latency_s',                 2.0,  's',    'delay of every communication link'
    'link',             'fast',     'link.latency_s',                 0.5,  's',    'delay of every communication link'
    'pump',             'standard', 'pump.rated_flow_m3_s',           0.02, 'm3/s', 'discharge at full speed against the static head'
    'pump',             'standard', 'pump.rated_power_kw',            5.0,  'kW',   'electrical input while the motor is energized'
    'pump',             'standard', 'pump.tau_up_s',                  5.0,  's',    'time constant of the rotor speed while energized'
    'pump',             'standard', 'pump.tau_down_s',                5.0,  's',    'time constant of the rotor speed while not energized'
    'pump',             'large',    'pump.rated_flow_m3_s',           0.03, 'm3/s', 'discharge at full speed against the static head'
    'pump',             'large',    'pump.rated_power_kw',            8.0,  'kW',   'electrical input while the motor is energized'
    'pump',             'large',    'pump.tau_up_s',                  8.0,  's',    'time constant of the rotor speed while energized'
    'pump',             'large',    'pump.tau_down_s',                8.0,  's',    'time constant of the rotor speed while not energized'
    'ventilation',      'baseline', 'ventilation.nominal_flow_m3_s',  0.9,  'm3/s', 'fresh-air flow requested from and rated for the ventilation'
    };

% operating scenarios: inflow mean and spread (m3/s), methane release rate (1/s)
profile.scenarios.nominal      = struct('inflow_mean_m3_s', 0.005, 'inflow_std_m3_s', 0.002,  'methane_release_rate_per_s', 1/2400, 'description', 'reference water inflow and methane release rate');
profile.scenarios.low_demand   = struct('inflow_mean_m3_s', 0.003, 'inflow_std_m3_s', 0.0015, 'methane_release_rate_per_s', 1/2400, 'description', 'lower water inflow');
profile.scenarios.high_demand  = struct('inflow_mean_m3_s', 0.010, 'inflow_std_m3_s', 0.003,  'methane_release_rate_per_s', 1/2400, 'description', 'double water inflow');
profile.scenarios.high_methane = struct('inflow_mean_m3_s', 0.005, 'inflow_std_m3_s', 0.002,  'methane_release_rate_per_s', 1/900,  'description', 'frequent methane releases');

profile.parameters = struct();
for i = 1:size(base, 1)
    profile.parameters = dependbench_setkey(profile.parameters, base{i, 1}, base{i, 2});
end
profile.variants = struct();
for i = 1:size(variant, 1)
    d = variant{i, 1}; o = variant{i, 2};
    if ~isfield(profile.variants, d), profile.variants.(d) = struct(); end
    if ~isfield(profile.variants.(d), o), profile.variants.(d).(o) = cell(0, 2); end
    profile.variants.(d).(o)(end + 1, :) = variant(i, 3:4);
end

key = [base(:, 1); variant(:, 3)];
value = [base(:, 2); variant(:, 4)];
unit = [base(:, 3); variant(:, 5)];
meaning = [base(:, 4); variant(:, 6)];
var = [repmat({'-'}, size(base, 1), 1); strcat(variant(:, 1), '=', variant(:, 2))];
profile.table = table(key, cell2mat(value), unit, var, meaning, 'VariableNames', {'parameter', 'value', 'unit', 'variant', 'meaning'});
end
