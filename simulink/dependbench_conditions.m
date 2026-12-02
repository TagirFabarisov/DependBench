function cond = dependbench_conditions(varargin)
%DEPENDBENCH_CONDITIONS  The environment of an execution: the same settings as Python's Conditions.
%
%   cond = dependbench_conditions()                              nominal scenario, 7200 s
%   cond = dependbench_conditions('scenario', 'high_methane')    with changes (name, value pairs)
%
%   profile                     'minepump_v2_illustrative'
%   scenario                    'nominal' | 'low_demand' | 'high_demand' | 'high_methane'
%   horizon_s                   duration of the execution [s]                       (7200)
%   physics_dt_s                grid of the generated water inflow [s]              (1)
%   inflow_mean_m3_s, inflow_std_m3_s, methane_release_rate_per_s
%                               replace the scenario's values when not empty
%   stochastic_releases         false: only the release events listed below occur   (true)
%   release_events              [onset_s, duration_s, total_volume_m3] per row
%   ventilation_schedule        [time_s, requested_flow_m3_s] per row: from that time on, that
%                               air flow is requested (an external input)
%   initial_level_m, initial_methane_pct   fix the initial state instead of drawing it
%   methane_thresholds_pct      levels for which time at or above is reported       (1.0)
%   overrides                   environmental parameters, {'station.volume_m3', 400; ...}
%
%   In the Python implementation physics_dt_s is also the step of the physics; here the physical
%   states are integrated by the solver with the fixed step of dependbench_settings, and physics_dt_s
%   is only the grid on which the inflow is piecewise constant.

profile = dependbench_parameters();
cond = struct('profile', profile.id, 'scenario', 'nominal', 'horizon_s', 7200.0, 'physics_dt_s', 1.0, ...
    'inflow_mean_m3_s', [], 'inflow_std_m3_s', [], 'methane_release_rate_per_s', [], 'stochastic_releases', true, ...
    'release_events', zeros(0, 3), 'ventilation_schedule', zeros(0, 2), 'initial_level_m', [], 'initial_methane_pct', [], ...
    'methane_thresholds_pct', 1.0);
cond.overrides = cell(0, 2);

if nargin == 1 && isstruct(varargin{1})
    names = fieldnames(varargin{1}); values = struct2cell(varargin{1});
else
    if mod(nargin, 2) ~= 0, error('dependbench:InvalidConditions', 'Conditions are given as name, value pairs.'); end
    names = varargin(1:2:end); values = varargin(2:2:end);
end
for i = 1:numel(names)
    if ~(ischar(names{i}) || isstring(names{i})) || ~isfield(cond, names{i})
        error('dependbench:InvalidConditions', 'Unknown condition "%s". Known: %s.', char(string(names{i})), strjoin(fieldnames(cond), ', '));
    end
    cond.(char(names{i})) = values{i};
end

% ---- validation
if ~strcmp(cond.profile, profile.id), error('dependbench:InvalidConditions', 'Unknown model profile "%s"; known profile: %s.', cond.profile, profile.id); end
cond.scenario = char(cond.scenario);
if ~isfield(profile.scenarios, cond.scenario)
    error('dependbench:InvalidConditions', 'Unknown scenario "%s"; known scenarios: %s.', cond.scenario, strjoin(fieldnames(profile.scenarios), ', '));
end
cond.horizon_s = number('horizon_s', cond.horizon_s, 0, true, false);
cond.physics_dt_s = number('physics_dt_s', cond.physics_dt_s, 0, true, false);
n = cond.horizon_s / cond.physics_dt_s;
if abs(n - round(n)) > 1e-9 * max(1, n) || round(n) < 1
    error('dependbench:InvalidConditions', 'horizon_s (%g) must be a whole number of steps of physics_dt_s (%g s).', cond.horizon_s, cond.physics_dt_s);
end
for name = {'inflow_mean_m3_s', 'inflow_std_m3_s', 'methane_release_rate_per_s', 'initial_level_m', 'initial_methane_pct'}
    cond.(name{1}) = number(name{1}, cond.(name{1}), 0, false, true);
end
if ~isempty(cond.initial_methane_pct) && cond.initial_methane_pct > 100
    error('dependbench:InvalidConditions', 'initial_methane_pct is a percentage by volume (0..100), got %g.', cond.initial_methane_pct);
end
if ~(islogical(cond.stochastic_releases) && isscalar(cond.stochastic_releases))
    error('dependbench:InvalidConditions', 'stochastic_releases must be true or false.');
end
ev = cond.release_events;
if isempty(ev), ev = zeros(0, 3); end
if ~isnumeric(ev) || size(ev, 2) ~= 3 || any(~isfinite(ev(:))) || any(ev(:, 1) < 0) || any(ev(:, 2) <= 0) || any(ev(:, 3) < 0)
    error('dependbench:InvalidConditions', 'release_events must have rows [onset_s >= 0, duration_s > 0, total_volume_m3 >= 0].');
end
cond.release_events = double(ev);
vs = cond.ventilation_schedule;
if isempty(vs), vs = zeros(0, 2); end
if ~isnumeric(vs) || size(vs, 2) ~= 2 || any(~isfinite(vs(:))) || any(vs(:) < 0)
    error('dependbench:InvalidConditions', 'ventilation_schedule must have rows [time_s >= 0, requested_flow_m3_s >= 0].');
end
cond.ventilation_schedule = sortrows(double(vs));
thr = cond.methane_thresholds_pct;
if ~isnumeric(thr) || any(~isfinite(thr(:))) || any(thr(:) < 0), error('dependbench:InvalidConditions', 'methane_thresholds_pct must be non-negative numbers.'); end
cond.methane_thresholds_pct = unique([thr(:)', 1.0]);       % the 1 % level is always reported, as in Python
cond.overrides = dependbench_check_overrides(cond.overrides, 'environment', 'dependbench:InvalidConditions');
env = dependbench_environment_values(cond);
if env.methane.release_volume_cap_m3 > env.station.volume_m3
    error('dependbench:InvalidConditions', 'methane.release_volume_cap_m3 cannot exceed station.volume_m3.');
end
end

function v = number(name, value, low, strict, allow_empty)
if isempty(value) && allow_empty, v = []; return, end
if ~isnumeric(value) || ~isscalar(value) || ~isfinite(value)
    error('dependbench:InvalidConditions', '%s must be a finite number.', name);
end
v = double(value);
if v < low || (strict && v == low)
    relation = '>=';
    if strict, relation = '>'; end
    error('dependbench:InvalidConditions', '%s must be %s %g, got %g.', name, relation, low, v);
end
end
