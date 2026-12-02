function exo = dependbench_generate_exogenous(cond, seed)
%DEPENDBENCH_GENERATE_EXOGENOUS  Draw the environment of one execution from conditions and a seed.
%
%   exo = dependbench_generate_exogenous(cond, seed)
%
%   The result depends on the conditions and the seed only: not on the architecture and not on
%   faults. Passing the same exo to two executions is how a matched pair shares its environment.
%   The stochastic laws are those of the Python reference (dependbench.conditions.generate_exogenous):
%
%     initial water level       normal(mean, spread), drawn again while negative
%     background inflow         first-order autoregressive around the scenario mean with the
%                               correlation time of the profile, truncated at zero; one value per
%                               step of physics_dt_s
%     surges                    Poisson arrivals in continuous time, exponential volume, added in
%                               the step that contains the arrival
%     initial methane           normal(mean, spread), drawn again while outside 0..100 %
%     methane release events    Poisson onsets in continuous time, fixed duration, volume
%                               min(Exp(scale), cap); explicit events of the conditions are added
%
%   The random number generators are MATLAB's (one independent stream per process, combined
%   multiple recursive generator "mrg32k3a"), not NumPy's: for the same seed the REALISATION
%   DIFFERS from Python's, the statistical law is the same. To run the very same environment in
%   both implementations, export it from Python (python/export_exogenous.py) and load it with
%   dependbench_load_exogenous.
%
%   Fields: seed, dt, n_steps, initial_level_m, initial_methane_pct, inflow_m3_s (n-by-1, background
%   inflow of step k), surge_m3 (n-by-1, surge volume entering in step k), surges ([time_s, volume_m3]),
%   releases (table: event_id, onset_s, duration_s, total_volume_m3, rate_m3_s), ventilation_schedule,
%   sensor_noise_seed (seeds of the three sensors' noise generators), source ('matlab').

if ~(isnumeric(seed) && isscalar(seed) && seed >= 0 && seed == round(seed))
    error('dependbench:InvalidConditions', 'The seed must be a non-negative whole number.');
end
env = dependbench_environment_values(cond);
dt = cond.physics_dt_s; n = round(cond.horizon_s / dt);
names = {'initial_level', 'inflow', 'surge_times', 'surge_volumes', 'initial_methane', 'release_onsets', 'release_volumes', 'sensor_noise'};
stream = struct();
for i = 1:numel(names)          % one independent stream per process: adding a process never changes another's draws
    stream.(names{i}) = RandStream.create('mrg32k3a', 'NumStreams', numel(names), 'StreamIndices', i, 'Seed', seed);
end

% ---- water
if ~isempty(cond.initial_level_m)
    level0 = cond.initial_level_m;
else
    level0 = truncated_normal(stream.initial_level, env.sump.initial_level_mean_m, env.sump.initial_level_std_m, 0, inf, 'initial water level');
end
rho = exp(-dt / env.sump.inflow_correlation_time_s);
scale = env.inflow_std_m3_s * sqrt(1 - rho^2);
z = randn(stream.inflow, n, 1);
inflow = zeros(n, 1);
x = env.inflow_mean_m3_s;
for k = 1:n
    x = max(0, env.inflow_mean_m3_s + rho * (x - env.inflow_mean_m3_s) + scale * z(k));
    inflow(k) = x;
end
times = poisson_times(stream.surge_times, env.sump.surge_rate_per_s, cond.horizon_s);
volumes = -env.sump.surge_volume_mean_m3 * log(rand(stream.surge_volumes, numel(times), 1));
surge = zeros(n, 1);
for i = 1:numel(times)
    k = min(n - 1, floor(times(i) / dt));
    surge(k + 1) = surge(k + 1) + volumes(i);
end

% ---- methane
if ~isempty(cond.initial_methane_pct)
    m0 = cond.initial_methane_pct;
else
    m0 = truncated_normal(stream.initial_methane, env.methane.initial_mean_pct, env.methane.initial_std_pct, 0, 100, 'initial methane concentration');
end
onsets = poisson_times(stream.release_onsets, env.methane_release_rate_per_s, cond.horizon_s);
vols = -env.methane.release_volume_scale_m3 * log(rand(stream.release_volumes, numel(onsets), 1));
vols = min(vols, env.methane.release_volume_cap_m3);
event_id = cell(0, 1); onset_s = zeros(0, 1); duration_s = zeros(0, 1); total_volume_m3 = zeros(0, 1);
for i = 1:numel(onsets)
    event_id{end + 1, 1} = sprintf('stochastic-%04d', i); %#ok<AGROW>
    onset_s(end + 1, 1) = onsets(i); duration_s(end + 1, 1) = env.methane.release_duration_s; total_volume_m3(end + 1, 1) = vols(i); %#ok<AGROW>
end
for i = 1:size(cond.release_events, 1)
    event_id{end + 1, 1} = sprintf('scheduled-%04d', i); %#ok<AGROW>
    onset_s(end + 1, 1) = cond.release_events(i, 1); duration_s(end + 1, 1) = cond.release_events(i, 2); total_volume_m3(end + 1, 1) = cond.release_events(i, 3); %#ok<AGROW>
end
releases = table(event_id, onset_s, duration_s, total_volume_m3);
releases.rate_m3_s = releases.total_volume_m3 ./ releases.duration_s;
releases = sortrows(releases, {'onset_s', 'event_id'});

exo.seed = seed;
exo.dt = dt;
exo.n_steps = n;
exo.initial_level_m = level0;
exo.initial_methane_pct = m0;
exo.inflow_m3_s = inflow;
exo.surge_m3 = surge;
exo.surges = [times(:), volumes(:)];
exo.releases = releases;
exo.ventilation_schedule = cond.ventilation_schedule;
exo.sensor_noise_seed = struct('water_sensor', randi(stream.sensor_noise, 2^31 - 2), ...
    'methane_sensor', randi(stream.sensor_noise, 2^31 - 2), 'interlock_sensor', randi(stream.sensor_noise, 2^31 - 2));
exo.source = 'matlab';
end

function x = truncated_normal(stream, mu, sigma, low, high, what)
% a normal draw kept only if it lies in the physical range (drawn again, never clipped)
if sigma <= 0
    if mu < low || mu > high, error('dependbench:InvalidConditions', '%s: mean %g is outside the physical range.', what, mu); end
    x = mu; return
end
for i = 1:1000
    x = mu + sigma * randn(stream);
    if x >= low && x <= high, return, end
end
error('dependbench:InvalidConditions', '%s: no value in the physical range in 1000 draws.', what);
end

function times = poisson_times(stream, rate, horizon)
times = zeros(0, 1);
if rate <= 0, return, end
t = 0;
while true
    t = t - log(rand(stream)) / rate;
    if t >= horizon, return, end
    times(end + 1, 1) = t; %#ok<AGROW>
end
end
