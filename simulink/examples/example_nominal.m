%EXAMPLE_NOMINAL  One fault-free execution of the mine-pump CPS and what it returns.
%
%   Run from the folder simulink/:   run('examples/example_nominal.m')
%   (build_dependbench_model must have been run once, so that dependbench_minepump.slx exists).

addpath(fileparts(fileparts(mfilename('fullpath'))));
dependbench_setup();

arch = dependbench_architecture('methane_interlock', 'local');          % the default architecture plus the independent interlock
cond = dependbench_conditions('scenario', 'high_methane', 'horizon_s', 3600);
result = run_dependbench(arch, cond, [], 1);                             % no faults, seed 1

names = fieldnames(result.metrics);                                  % descriptive quantities, names as in Python
for i = 1:numel(names), fprintf('%-36s %12.6g %s\n', names{i}, result.metrics.(names{i}), result.metric_units.(names{i})); end
disp(result.messages);                                               % messages per link
disp(dependbench_injection_points(arch));                                % the injection points this architecture has

[t, level] = dependbench_signal(result, 'sump.level_m');
[~, methane] = dependbench_signal(result, 'methane.concentration_pct');
[~, energized] = dependbench_signal(result, 'pump.energized');
state = result.signals.controller__state;                            % one value per decision, with state names
[td, reading] = dependbench_signal(result, 'methane_sensor.reading_pct'); % a measured value, not the true one

figure('Name', 'Mine-pump CPS: nominal execution');
subplot(3, 1, 1); plot(t, level); ylabel('water level [m]'); yline([arch.water_low_m arch.water_high_m], ':');
subplot(3, 1, 2); plot(t, methane, td, reading, '.'); ylabel('methane [%]'); legend('true', 'sensor reading'); yline(arch.methane_inhibit_pct, ':');
subplot(3, 1, 3); stairs(t, energized); hold on; stairs(state.time, state.values / 4, '--'); ylabel('motor / state'); xlabel('time [s]');
legend('motor energized', 'controller state (0..4, scaled)');
