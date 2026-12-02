%EXAMPLE_FAULT_PAIR  A fault scenario given from a script, run as a matched pair in one environment.
%
%   Run from the folder simulink/:   run('examples/example_fault_pair.m')

addpath(fileparts(fileparts(mfilename('fullpath'))));
dependbench_setup();

arch = dependbench_architecture();                                       % independent links, no interlock
cond = dependbench_conditions('scenario', 'high_methane', 'horizon_s', 3600);

% A fault = fault type + fault event + fault effect at an injection point (names as in Python).
faults = [ ...
    dependbench_fault('methane_sensor.reading_pct', 'Sensor: Offset', -0.4, 'Deterministic', 600, 'Constant time', 1800), ...   % sensor reads 0.4 % low
    dependbench_fault('command_link.message', 'Network: Package drop', 0, 'Deterministic', 2700, 'Constant time', 120), ...     % commands lost for 2 minutes
    dependbench_fault('pump.capacity_m3_s', 'Network: Package drop', 0.01, 'Failure probability', 0.001, 'Mean Time To Repair', 60)];  % random loss of half the capacity

pair = run_dependbench_pair(arch, cond, faults, 5, 'fault_seed', 42);

fprintf('Same environment in both executions: %d\n', pair.environment_identical);
disp(pair.faulty.faults);                                            % the faults with the evidence of their activation
disp(pair.metric_differences(pair.metric_differences.difference ~= 0, :));

flag = pair.faulty.fault_flags.pump__capacity_m3_s;                  % the toolbox's flag of one injector
[t, m0] = dependbench_signal(pair.nominal, 'methane.concentration_pct');
[~, e0] = dependbench_signal(pair.nominal, 'pump.energized');
[~, e1] = dependbench_signal(pair.faulty, 'pump.energized');
figure('Name', 'Mine-pump CPS: matched pair');
subplot(3, 1, 1); plot(t, m0); ylabel('methane [%] (same in both)'); yline(arch.methane_inhibit_pct, ':');
subplot(3, 1, 2); stairs(t, [e0, e1 + 1.2]); ylabel('motor energized'); legend('fault-free', 'with faults (shifted)');
subplot(3, 1, 3); stairs(flag.time, flag.flag); ylabel('flag of pump.capacity\_m3\_s'); xlabel('time [s]');
