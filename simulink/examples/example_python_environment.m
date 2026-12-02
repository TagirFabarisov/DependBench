%EXAMPLE_PYTHON_ENVIRONMENT  Run the environment of a Python execution in Simulink.
%
%   Run from the folder simulink/:   run('examples/example_python_environment.m')
%
%   The environment (initial state, inflow of every step, surges, methane releases) is exported from
%   the Python reference implementation and given to the Simulink model, so that both implementations
%   can be run in one identical environment. The sensors' noise is drawn inside each implementation.

addpath(fileparts(fileparts(mfilename('fullpath'))));
settings = dependbench_setup();

file = fullfile(settings.work_folder, 'example_environment.json');
command = sprintf('PYTHONDONTWRITEBYTECODE=1 "%s" "%s" --out "%s" --seed 3 --conditions ''{"scenario": "high_demand", "horizon_s": 3600}''', ...
    settings.python, fullfile(fileparts(fileparts(mfilename('fullpath'))), 'python', 'export_exogenous.py'), file);
[status, text] = system(command);
if status ~= 0, error('The environment could not be exported from Python: %s', text); end

exo = dependbench_load_exogenous(file);
cond = dependbench_conditions('scenario', 'high_demand', 'horizon_s', 3600);     % the same conditions as given to Python
result = run_dependbench([], cond, [], 3, 'exogenous', exo);

fprintf('Environment %s from Python: initial level %.3f m, %d surges, %d methane release events\n', exo.python_exogenous_scenario_id, ...
    exo.initial_level_m, size(exo.surges, 1), height(exo.releases));
fprintf('Simulink: water incoming %.3f m3, peak level %.3f m, peak methane %.3f %%\n', result.metrics.water_incoming_m3, ...
    result.metrics.peak_water_level_m, result.metrics.peak_methane_pct);
