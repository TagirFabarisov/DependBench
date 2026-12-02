function ok = v09_environment_statistics()
%V09_ENVIRONMENT_STATISTICS  The environment generator follows the stochastic laws of the reference.
%
%   The realisations differ from Python's for the same seed (other random generators); what must
%   agree is the law. Sample statistics over many seeds are compared with their theoretical values;
%   a check passes when the statistic lies within four standard errors of the value.
fid = vopen('v09_environment_statistics', 'V09  Stochastic laws of the environment generator (dependbench_generate_exogenous)');
ok = true;
n = 400;
% the same sample statistics from the Python generator (seeds 1..n), where Python is available
settings = dependbench_settings(); py = [];
if isfile(settings.python)
    work = fullfile(settings.work_folder, 'comparison'); if ~isfolder(work), mkdir(work); end
    file = fullfile(work, 'python_environment_statistics.json');
    [status, text] = system(sprintf('PYTHONDONTWRITEBYTECODE=1 "%s" "%s" --out "%s" --seeds %d', settings.python, ...
        fullfile(fileparts(fileparts(mfilename('fullpath'))), 'python', 'environment_statistics.py'), file, n));
    if status == 0, py = jsondecode(fileread(file)); else, vprint(fid, 'Python statistics not available: %s\n', text); end
end
for sc = {'nominal', 'high_methane', 'low_demand'}
    cond = dependbench_conditions('scenario', sc{1});
    env = dependbench_environment_values(cond);
    level0 = zeros(n, 1); m0 = zeros(n, 1); mean_in = zeros(n, 1); n_surge = zeros(n, 1); n_rel = zeros(n, 1);
    surge_vol = []; rel_vol = []; rel_dur = []; gaps = []; sxx = 0; s60 = 0; s00 = 0; count = 0; mu = env.inflow_mean_m3_s;
    for seed = 1:n
        x = dependbench_generate_exogenous(cond, seed);
        level0(seed) = x.initial_level_m; m0(seed) = x.initial_methane_pct;
        mean_in(seed) = mean(x.inflow_m3_s);
        dev = x.inflow_m3_s - mu;                       % deviations from the scenario mean, pooled over all seeds
        sxx = sxx + sum(dev.^2); count = count + numel(dev);
        s60 = s60 + sum(dev(1:end - 60) .* dev(61:end)); s00 = s00 + sum(dev(1:end - 60).^2);
        n_surge(seed) = size(x.surges, 1); n_rel(seed) = height(x.releases);
        surge_vol = [surge_vol; x.surges(:, 2)]; rel_vol = [rel_vol; x.releases.total_volume_m3]; rel_dur = [rel_dur; x.releases.duration_s]; %#ok<AGROW>
        gaps = [gaps; diff(x.releases.onset_s)]; %#ok<AGROW>
    end
    vprint(fid, '\nScenario %s, %d seeds, 7200 s each\n', sc{1}, n);
    vprint(fid, '  %-46s %12s %12s %10s\n', 'statistic', 'sample', 'law', 'std. error');
    scale = env.methane.release_volume_scale_m3; cap = env.methane.release_volume_cap_m3;
    mean_capped = scale * (1 - exp(-cap / scale));
    var_capped = 2 * scale^2 * (1 - exp(-cap / scale) * (1 + cap / scale)) - mean_capped^2;
    rows = {
        'initial water level, mean [m]',            mean(level0), env.sump.initial_level_mean_m, env.sump.initial_level_std_m / sqrt(n)
        'initial water level, spread [m]',          std(level0), env.sump.initial_level_std_m, env.sump.initial_level_std_m / sqrt(2 * n)
        'initial methane, mean [%]',                mean(m0), env.methane.initial_mean_pct, env.methane.initial_std_pct / sqrt(n)
        'initial methane, spread [%]',              std(m0), env.methane.initial_std_pct, env.methane.initial_std_pct / sqrt(2 * n)
        'surges per execution',                     mean(n_surge), env.sump.surge_rate_per_s * 7200, sqrt(env.sump.surge_rate_per_s * 7200 / n)
        'surge volume, mean [m3]',                  mean(surge_vol), env.sump.surge_volume_mean_m3, env.sump.surge_volume_mean_m3 / sqrt(numel(surge_vol))
        'methane releases per execution',           mean(n_rel), env.methane_release_rate_per_s * 7200, sqrt(env.methane_release_rate_per_s * 7200 / n)
        'release volume min(Exp(1.5), 4.5), mean [m3]', mean(rel_vol), mean_capped, sqrt(var_capped / numel(rel_vol))
        'time between release onsets, mean [s] (*)', mean(gaps), NaN, NaN
        };
    within = true;
    for i = 1:size(rows, 1)
        vprint(fid, '  %-46s %12.5g %12.5g %10.2g\n', rows{i, :});
        if ~isnan(rows{i, 3}), within = (abs(rows{i, 2} - rows{i, 3}) <= 4 * rows{i, 4}) && within; end
    end
    sd_in = sqrt(sxx / count); r60 = s60 / s00;
    vprint(fid, '  background inflow (law without the truncation at zero in brackets): mean %.6f m3/s (%.6f), spread about the scenario mean\n    %.5f m3/s (%.5f), correlation at a lag of 60 s %.3f (%.3f)\n', ...
        mean(mean_in), env.inflow_mean_m3_s, sd_in, env.inflow_std_m3_s, r60, exp(-60 / env.sump.inflow_correlation_time_s));
    vprint(fid, '  largest release volume %.4f m3 (cap %.1f m3); every release lasts %g s; smallest inflow %.3g m3/s\n', max(rel_vol), cap, unique(rel_dur), min(mean_in));
    ok = vcheck(fid, within, 'every statistic with a law lies within four standard errors of it') && ok;
    ok = vcheck(fid, max(rel_vol) <= cap && all(rel_dur == env.methane.release_duration_s) && all(level0 >= 0) && all(m0 >= 0), 'volumes capped, durations fixed, initial state in its physical range') && ok;
    if isempty(py)
        vprint(fid, '  (Python not available: the inflow statistics are compared with the law without truncation only loosely)\n');
        ok = vcheck(fid, abs(r60 - exp(-60 / env.sump.inflow_correlation_time_s)) < 0.05 && abs(sd_in / env.inflow_std_m3_s - 1) < 0.08 && abs(mean(mean_in) / env.inflow_mean_m3_s - 1) < 0.03, ...
            'inflow mean, spread and 60 s correlation near the law without truncation') && ok;
    else
        q = py.(sc{1});
        vprint(fid, '  the same statistics from the Python generator (seeds 1..%d): mean %.6f m3/s, spread %.5f m3/s, correlation %.3f;\n    surges %.4g and releases %.4g per execution, mean volumes %.4g m3 and %.4g m3, initial level %.4f m (spread %.4f), initial methane %.4f %% (%.4f)\n', ...
            q.seeds, q.inflow_mean, q.inflow_spread, q.inflow_correlation_60s, q.surges_per_execution, q.releases_per_execution, q.surge_volume_mean, q.release_volume_mean, ...
            q.initial_level_mean, q.initial_level_spread, q.initial_methane_mean, q.initial_methane_spread);
        ok = vcheck(fid, abs(mean(mean_in) / q.inflow_mean - 1) < 0.02 && abs(sd_in / q.inflow_spread - 1) < 0.03 && abs(r60 - q.inflow_correlation_60s) < 0.03, ...
            'background inflow: mean within 2 %%, spread within 3 %% and 60 s correlation within 0.03 of the Python sample (both include the truncation at zero)') && ok;
    end
end
vprint(fid, '\n(*) within one execution of 7200 s, so shorter than 1/rate; listed for information.\n');

vprint(fid, '\nThe same seed gives the same environment; processes draw from separate streams:\n');
a = dependbench_generate_exogenous(dependbench_conditions(), 5); b = dependbench_generate_exogenous(dependbench_conditions(), 5);
ok = vcheck(fid, isequal(a, b), 'two calls with seed 5 are identical') && ok;
c = dependbench_generate_exogenous(dependbench_conditions('scenario', 'high_methane'), 5);
ok = vcheck(fid, isequal(a.inflow_m3_s, c.inflow_m3_s) && isequal(a.surges, c.surges) && a.initial_level_m == c.initial_level_m && height(c.releases) ~= height(a.releases), ...
    'changing the methane release rate changes the releases only: inflow, surges and initial level stay the same') && ok;
d = dependbench_generate_exogenous(dependbench_conditions('release_events', [100 60 1]), 5);
ok = vcheck(fid, height(d.releases) == height(a.releases) + 1 && isequal(d.inflow_m3_s, a.inflow_m3_s), 'an explicit release event is added to the stochastic ones') && ok;

word = 'PASSED'; if ~ok, word = 'FAILED'; end
vprint(fid, '\nV09 %s\n', word);
fclose(fid);
end
