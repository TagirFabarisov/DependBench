function env = dependbench_environment_values(cond)
%DEPENDBENCH_ENVIRONMENT_VALUES  Every environmental parameter as it will be used: profile, scenario, overrides.
%
%   env.station, env.methane, env.sump   as in dependbench_parameters, with conditions.overrides applied
%   env.inflow_mean_m3_s, env.inflow_std_m3_s, env.methane_release_rate_per_s   scenario values, or
%   the explicit values of the conditions; the release rate is 0 when stochastic_releases is false.

profile = dependbench_parameters();
env.station = profile.parameters.station;
env.methane = profile.parameters.methane;
env.sump = profile.parameters.sump;
for i = 1:size(cond.overrides, 1)
    env = dependbench_setkey(env, cond.overrides{i, 1}, cond.overrides{i, 2});
end
sc = profile.scenarios.(cond.scenario);
for name = {'inflow_mean_m3_s', 'inflow_std_m3_s', 'methane_release_rate_per_s'}
    if isempty(cond.(name{1})), env.(name{1}) = sc.(name{1}); else, env.(name{1}) = cond.(name{1}); end
end
if ~cond.stochastic_releases, env.methane_release_rate_per_s = 0; end
end
