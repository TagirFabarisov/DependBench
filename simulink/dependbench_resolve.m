function [P, X] = dependbench_resolve(arch, cond, exo, settings)
%DEPENDBENCH_RESOLVE  Everything the Simulink model reads for one execution: parameters P and inputs X.
%
%   [P, X] = dependbench_resolve(arch, cond, exo, settings)
%
%   P  every parameter as it will be used: the profile (dependbench_parameters), the variants selected
%      by the architecture, then the overrides. The names are the Python names:
%      P.pump.rated_flow_m3_s, P.water_sensor.period_s, P.architecture.water_high_m, ...
%      P.sim holds the few quantities derived for the fixed-step model (delays in solver steps,
%      sample-time offsets, policies as 0/1).
%   X  the environment as signals for the model: initial state, inflow, methane release rate and
%      ventilation request as [time, value] series, and the seeds of the sensors' noise.
%
%   The blocks of the model refer to P and X only; nothing is read from the base workspace.

profile = dependbench_parameters();
P = struct();
% ---- components: profile, variants selected by the architecture, overrides
names = fieldnames(profile.parameters);
for i = 1:numel(names), P.(names{i}) = profile.parameters.(names{i}); end
decisions = fieldnames(profile.variants);
for i = 1:numel(decisions)
    chosen = profile.variants.(decisions{i}).(arch.(decisions{i}));
    for j = 1:size(chosen, 1), P = dependbench_setkey(P, chosen{j, 1}, chosen{j, 2}); end
end
for i = 1:size(arch.overrides, 1), P = dependbench_setkey(P, arch.overrides{i, 1}, arch.overrides{i, 2}); end
% ---- environment: profile, scenario, overrides
env = dependbench_environment_values(cond);
P.station = env.station; P.methane = env.methane; P.sump = env.sump;
P.environment = struct('inflow_mean_m3_s', env.inflow_mean_m3_s, 'inflow_std_m3_s', env.inflow_std_m3_s, ...
    'methane_release_rate_per_s', env.methane_release_rate_per_s);
P.architecture = rmfield(arch, 'overrides');
P.architecture.interlock_release_pct = arch.interlock_inhibit_pct - arch.interlock_hysteresis_pct;

% ---- checks that concern the modelled system (as in Python)
if P.pump.shutoff_head_m <= P.pump.static_head_m
    error('dependbench:InvalidArchitecture', 'pump.shutoff_head_m must exceed pump.static_head_m (otherwise the pump can never deliver).');
end
if P.ventilation.passive_flow_m3_s > P.ventilation.nominal_flow_m3_s
    error('dependbench:InvalidArchitecture', 'ventilation.passive_flow_m3_s must not exceed ventilation.nominal_flow_m3_s.');
end
% ---- checks that concern this implementation
h = settings.fixed_step_s;
if P.pump.tau_up_s <= 0 || P.pump.tau_down_s <= 0
    error('dependbench:Simulink', ['The Simulink implementation integrates the rotor speed as a continuous state and needs ' ...
        'pump.tau_up_s > 0 and pump.tau_down_s > 0 (the Python implementation also accepts 0 = immediate).']);
end
timed = {'water_sensor.period_s', P.water_sensor.period_s; 'methane_sensor.period_s', P.methane_sensor.period_s; ...
    'interlock_sensor.period_s', P.interlock_sensor.period_s; 'controller.period_s', P.controller.period_s; ...
    'link.latency_s', P.link.latency_s; 'interlock.response_delay_s', P.interlock.response_delay_s; ...
    'physics_dt_s', cond.physics_dt_s; 'horizon_s', cond.horizon_s};
for i = 1:size(timed, 1)
    k = timed{i, 2} / h;
    if abs(k - round(k)) > 1e-9
        error('dependbench:Simulink', ['%s = %g s is not a whole number of solver steps of %g s. ' ...
            'Choose a smaller step with dependbench_settings(''fixed_step_s'', ...).'], timed{i, 1}, timed{i, 2}, h);
    end
end
steps = @(seconds) round(seconds / h);
P.sim.fixed_step_s = h;
P.sim.link_delay_steps = steps(P.link.latency_s);
P.sim.water_input_offset_s = mod(steps(P.link.latency_s), steps(P.water_sensor.period_s)) * h;
P.sim.methane_input_offset_s = mod(steps(P.link.latency_s), steps(P.methane_sensor.period_s)) * h;
P.sim.command_received_offset_s = mod(steps(P.link.latency_s), steps(P.controller.period_s)) * h;
P.sim.sensor_link_period_s = gcd(steps(P.water_sensor.period_s), steps(P.methane_sensor.period_s)) * h;
P.sim.interlock_delay_steps = steps(P.interlock.response_delay_s);
P.sim.methane_fail_safe = double(strcmp(arch.methane_stale_policy, 'fail_safe_on_timeout'));
P.sim.water_fail_safe = double(strcmp(arch.water_stale_policy, 'fail_safe_on_timeout'));
P.sim.command_fail_safe = double(strcmp(arch.command_stale_policy, 'fail_safe_on_timeout'));
P.sim.interlock_fail_safe = double(strcmp(arch.interlock_stale_policy, 'fail_safe_on_timeout'));
P.sim.interlock_gate_initial = double(~P.sim.interlock_fail_safe);     % before the first delayed decision arrives
P.sim.ventilation_has_lag = double(P.ventilation.response_time_s > 0);
P.sim.ventilation_tau_s = P.ventilation.response_time_s;
if ~P.sim.ventilation_has_lag, P.sim.ventilation_tau_s = 1; end       % the unused branch stays well defined

% ---- the environment as signals
if nargin < 3 || isempty(exo), X = struct(); return, end
n = exo.n_steps; dt = exo.dt;
if abs(n * dt - cond.horizon_s) > 1e-9 || abs(dt - cond.physics_dt_s) > 1e-12
    error('dependbench:InvalidConditions', 'The environment covers %g s on a grid of %g s; the conditions ask for %g s on %g s.', n * dt, dt, cond.horizon_s, cond.physics_dt_s);
end
t = (0:n - 1)' * dt;
X.dt = dt;
X.initial_level_m = exo.initial_level_m;
X.initial_methane_pct = exo.initial_methane_pct;
X.sensor_noise_seed = exo.sensor_noise_seed;
X.sim.inflow_background = [t, exo.inflow_m3_s(:)];
X.sim.inflow_total = [t, exo.inflow_m3_s(:) + exo.surge_m3(:) / dt];
nh = steps(cond.horizon_s);
th = (0:nh - 1)' * h;
released = zeros(nh, 1);          % methane released by the events during each solver step [m3]
for i = 1:height(exo.releases)
    a = exo.releases.onset_s(i); b = a + exo.releases.duration_s(i);
    overlap = max(0, min(th + h, b) - max(th, a));
    released = released + exo.releases.rate_m3_s(i) * overlap;
end
X.sim.release_rate = [th, released / h];
request = P.ventilation.nominal_flow_m3_s * ones(nh, 1);
for i = 1:size(exo.ventilation_schedule, 1)       % rows are sorted by time; an entry holds from its time on
    request(th >= exo.ventilation_schedule(i, 1) - 1e-12) = exo.ventilation_schedule(i, 2);
end
X.sim.ventilation_request = [th, request];
end
