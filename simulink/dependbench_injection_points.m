function points = dependbench_injection_points(arch, P)
%DEPENDBENCH_INJECTION_POINTS  The injection points of the mine-pump CPS and which of them an architecture has.
%
%   points = dependbench_injection_points()            all 27 points, marked for the default architecture
%   points = dependbench_injection_points(arch)        marked for the given architecture (column "active")
%   points = dependbench_injection_points(arch, P)     also the period and offset [s] at which each injector
%                                                  is executed (P from dependbench_resolve)
%
%   A point has the SAME NAME as in the Python reference implementation (dependbench.injection_points()).
%   At each point of the Simulink model sits one block of the fault-injection toolbox (FIBlock), named
%   after the point; "number" is the key under which the toolbox keeps that block's injector.
%
%   Columns
%     number         key of the injector in the toolbox's global map "finjectors"
%     point          name of the point (as in Python)
%     from, to       components between which the value passes
%     kind           'float'   a number: any fault type of the toolbox acts on the value
%                    'boolean' 0 or 1: the value after the injector is read as "not zero"
%                    'message' the delivery of messages on a link: while the injector's fault is
%                              active, messages sent on the link are not delivered
%     unit
%     may_be_absent  true: the value NaN at this point means "nothing passed" (a reading that is not
%                    sent, a command that does not arrive); false: NaN is refused
%     exists_when    'always' or the architecture decision that the point needs
%     active         whether the given architecture has the point
%     executes       when the injector block is executed (one execution per ...)
%     sample_time    the block's sample time as written in the model
%     meaning        what passes

if nargin < 1 || isempty(arch), arch = dependbench_architecture(); end
h = 'P.sim.fixed_step_s';
ws = 'P.water_sensor.period_s'; ms = 'P.methane_sensor.period_s'; is = 'P.interlock_sensor.period_s'; c = 'P.controller.period_s';
rows = {
    'ventilation.request_m3_s',        'ventilation', 'ventilation', 'float', 'm3/s', false, 'always', 'solver step', h, 'air flow asked from the ventilation'
    'ventilation.available',           'ventilation', 'ventilation', 'boolean', '-', false, 'always', 'solver step', h, 'whether the ventilation can run (power, mechanical availability)'
    'ventilation.actual_m3_s',         'ventilation', 'methane_zone', 'float', 'm3/s', false, 'always', 'solver step', h, 'fresh-air flow delivered to the station'
    'pump.command_received',           'command_link', 'pump_motor', 'boolean', '-', true, 'always', 'command arriving at the pump', ['[' c ', P.sim.command_received_offset_s]'], 'the command word as it arrives at the pump'
    'pump.power_available',            'pump_motor', 'pump_motor', 'boolean', '-', false, 'always', 'solver step', h, 'whether electrical supply is available to the motor'
    'pump.capacity_m3_s',              'pump_hydraulics', 'sump', 'float', 'm3/s', false, 'always', 'solver step', h, 'the pump''s rated discharge (loss of effectiveness, seizure)'
    'controller.water_input_m',        'water_link', 'supervisory_controller', 'float', 'm', true, 'always', 'water reading arriving at the controller', ['[' ws ', P.sim.water_input_offset_s]'], 'the water reading as it reaches the controller'
    'controller.methane_input_pct',    'methane_link', 'supervisory_controller', 'float', '%', true, 'always', 'methane reading arriving at the controller', ['[' ms ', P.sim.methane_input_offset_s]'], 'the methane reading as it reaches the controller'
    'controller.command',              'supervisory_controller', 'command_link', 'boolean', '-', true, 'always', 'controller decision', c, 'the command word as the controller issues it (1 = ON)'
    'command_link.payload',            'command_link', 'pump_motor', 'boolean', '-', false, 'always', 'command sent', c, 'the command value inside messages on command_link'
    'command_link.message',            'command_link', 'pump_motor', 'message', '-', true, 'always', 'command sent', c, 'delivery of messages on command_link (loss)'
    'water_link.payload_m',            'water_link', 'supervisory_controller', 'float', 'm', false, 'topology = independent', 'water reading sent', ws, 'the water_level value inside messages on water_link'
    'water_link.message',              'water_link', 'supervisory_controller', 'message', '-', true, 'topology = independent', 'water reading sent', ws, 'delivery of messages on water_link (loss)'
    'methane_link.payload_pct',        'methane_link', 'supervisory_controller', 'float', '%', false, 'topology = independent', 'methane reading sent', ms, 'the methane value inside messages on methane_link'
    'methane_link.message',            'methane_link', 'supervisory_controller', 'message', '-', true, 'topology = independent', 'methane reading sent', ms, 'delivery of messages on methane_link (loss)'
    'water_sensor.input_m',            'sump', 'water_sensor', 'float', 'm', false, 'always', 'sample of water_sensor', ws, 'the true value entering water_sensor (plant-to-sensor boundary)'
    'water_sensor.reading_m',          'water_sensor', 'water_link', 'float', 'm', true, 'always', 'sample of water_sensor', ws, 'the reading leaving water_sensor'
    'methane_sensor.input_pct',        'methane_zone', 'methane_sensor', 'float', '%', false, 'always', 'sample of methane_sensor', ms, 'the true value entering methane_sensor (plant-to-sensor boundary)'
    'methane_sensor.reading_pct',      'methane_sensor', 'methane_link', 'float', '%', true, 'always', 'sample of methane_sensor', ms, 'the reading leaving methane_sensor'
    'interlock.sensor_input_pct',      'methane_interlock_sensor', 'methane_interlock_gate', 'float', '%', true, 'interlock = local', 'sample of interlock_sensor', is, 'the interlock sensor''s reading as it reaches the interlock'
    'interlock.enable',                'methane_interlock_gate', 'methane_interlock_gate', 'boolean', '-', false, 'interlock = local', 'solver step', h, 'the interlock''s decision before the gate (1 = power permitted)'
    'interlock.gate',                  'methane_interlock_gate', 'pump_motor', 'boolean', '-', false, 'interlock = local', 'solver step', h, 'the state of the gate in the motor''s supply (1 = lets power through)'
    'interlock_sensor.input_pct',      'methane_zone', 'methane_interlock_sensor', 'float', '%', false, 'interlock = local', 'sample of interlock_sensor', is, 'the true value entering interlock_sensor (plant-to-sensor boundary)'
    'interlock_sensor.reading_pct',    'methane_interlock_sensor', 'methane_interlock_gate', 'float', '%', true, 'interlock = local', 'sample of interlock_sensor', is, 'the reading leaving interlock_sensor'
    'sensor_link.water_payload_m',     'sensor_link', 'supervisory_controller', 'float', 'm', false, 'topology = shared', 'water reading sent', ws, 'the water_level value inside messages on sensor_link'
    'sensor_link.methane_payload_pct', 'sensor_link', 'supervisory_controller', 'float', '%', false, 'topology = shared', 'methane reading sent', ms, 'the methane value inside messages on sensor_link'
    'sensor_link.message',             'sensor_link', 'supervisory_controller', 'message', '-', true, 'topology = shared', 'reading sent on the shared link', 'P.sim.sensor_link_period_s', 'delivery of messages on sensor_link (loss)'
    };
points = cell2table(rows, 'VariableNames', {'point', 'from', 'to', 'kind', 'unit', 'may_be_absent', 'exists_when', 'executes', 'sample_time', 'meaning'});
points.number = (1:height(points))';
active = true(height(points), 1);
for i = 1:height(points)
    switch points.exists_when{i}
        case 'topology = independent', active(i) = strcmp(arch.comm_topology, 'independent');
        case 'topology = shared',      active(i) = strcmp(arch.comm_topology, 'shared');
        case 'interlock = local',      active(i) = strcmp(arch.methane_interlock, 'local');
    end
end
points.active = active;
points = points(:, {'number', 'point', 'from', 'to', 'kind', 'unit', 'may_be_absent', 'exists_when', 'active', 'executes', 'sample_time', 'meaning'});
if nargin >= 2 && ~isempty(P)
    period = zeros(height(points), 1); offset = zeros(height(points), 1);
    for i = 1:height(points)
        st = eval(points.sample_time{i});      % the expression refers to P, as in the model
        period(i) = st(1);
        if numel(st) > 1, offset(i) = st(2); end
    end
    points.period_s = period; points.offset_s = offset;
end
end
