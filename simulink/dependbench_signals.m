function signals = dependbench_signals(arch)
%DEPENDBENCH_SIGNALS  The observable quantities of the Simulink implementation, with the names of both sides.
%
%   signals = dependbench_signals()        for the default architecture
%   signals = dependbench_signals(arch)    column "exists" says whether the architecture has the signal
%
%   Columns
%     name       the name of the signal: the Python name (dependbench.signal_registry()) where the
%                signal corresponds to one of the Python implementation
%     field      the same name with "." written as "__": the name of the signal line in the
%                Simulink model, of the logged signal, and of the field in result.signals
%     unit
%     nature     physical (true plant state), measured (a reading), control, electrical, external
%     sampling   how the samples are to be read (see below)
%     in_python  true: Python records a signal of this name and meaning; false: Simulink only
%     exists     whether the given architecture has the signal
%     meaning
%
%   Sampling on the Simulink side (time stamps are the instants at which the value holds):
%     'state'    value of a continuous physical state at the sample's time, every solver step
%     'instant'  value of a continuously varying quantity at the sample's time, every solver step
%     'held'     value at the sample's time, constant until the next sample: one sample per solver
%                step (the two inflow signals: one sample per inflow step, physics_dt_s)
%     'decision' one value per controller decision, at the decision's time
%     'event'    one value per occurrence, at the time of the occurrence
%   Python stamps a quantity that holds during a step with the END of that step; here it is
%   stamped with the instant from which it holds.

if nargin < 1 || isempty(arch), arch = dependbench_architecture(); end
% name, unit, nature, sampling, in_python, needs, kind of logged data, meaning
rows = {
    'sump.level_m',                   'm',    'physical',   'state',    true,  '', 'grid',     'true water level'
    'sump.inflow_background_m3_s',    'm3/s', 'external',   'held',     true,  '', 'grid',     'slowly varying water inflow, surges excluded'
    'sump.inflow_total_m3_s',         'm3/s', 'external',   'held',     true,  '', 'grid',     'all water entering, surges included (a surge is spread over the inflow step that contains it)'
    'sump.surge_m3',                  'm3',   'external',   'event',    true,  '', 'exogenous','volume of a surge, at the end of the inflow step in which it entered'
    'sump.water_incoming_m3',         'm3',   'physical',   'state',    false, '', 'grid',     'water that has entered the sump since the start (integral of the total inflow)'
    'sump.water_removed_m3',          'm3',   'physical',   'state',    false, '', 'grid',     'water that the pump has removed since the start (integral of the discharge)'
    'ventilation.request_m3_s',       'm3/s', 'control',    'held',     true,  '', 'grid',     'air flow requested (after any fault on the request)'
    'ventilation.available',          '-',    'electrical', 'held',     true,  '', 'grid',     'ventilation available (1) or not (0)'
    'ventilation.raw_actual_m3_s',    'm3/s', 'physical',   'held',     true,  '', 'grid',     'actual air flow before it is confined to [0, rated flow] (differs only under a fault)'
    'ventilation.actual_m3_s',        'm3/s', 'physical',   'held',     true,  '', 'grid',     'fresh-air flow used by the methane balance'
    'ventilation.air_volume_m3',      'm3',   'physical',   'state',    false, '', 'grid',     'fresh air delivered since the start (integral of the actual flow)'
    'methane.concentration_pct',      '%',    'physical',   'state',    true,  '', 'grid',     'true methane concentration by volume (not a sensor reading)'
    'methane.emission_m3_s',          'm3/s', 'external',   'held',     true,  '', 'grid',     'methane entering the station (background plus active releases), mean over the solver step'
    'methane.emitted_m3',             'm3',   'physical',   'state',    false, '', 'grid',     'methane that has entered the station since the start (integral of the emission)'
    'methane.exhausted_m3',           'm3',   'physical',   'state',    false, '', 'grid',     'methane carried out with the air since the start (integral of (Q + q) c)'
    'pump.command',                   '-',    'control',    'held',     true,  '', 'grid',     'command last delivered to the pump, ON = 1 (may be old)'
    'pump.command_age_s',             's',    'control',    'held',     true,  '', 'grid',     'age of the command last delivered, from its creation; NaN before the first command'
    'pump.energized',                 '-',    'electrical', 'held',     true,  '', 'grid',     'motor actually supplied with power'
    'pump.power_kw',                  'kW',   'electrical', 'held',     true,  '', 'grid',     'electrical input'
    'pump.speed_fraction',            '1',    'physical',   'state',    true,  '', 'grid',     'rotor speed as a fraction of full speed'
    'pump.hydraulic_active',          '-',    'physical',   'instant',  true,  '', 'grid',     'pump able to deliver flow (speed above the cut-off)'
    'pump.discharge_m3_s',            'm3/s', 'physical',   'instant',  true,  '', 'grid',     'water actually leaving the sump at the sample''s time (Python: mean over the step)'
    'controller.water_input_m',       'm',    'measured',   'event',    true,  '', 'message',  'water reading as delivered to the controller'
    'controller.methane_input_pct',   '%',    'measured',   'event',    true,  '', 'message',  'methane reading as delivered to the controller'
    'controller.state',               '-',    'control',    'decision', true,  '', 'decision', 'controller state at each decision: 0 Stopped, 1 Ready, 2 Running, 3 WaterLowStopped, 4 MethaneHighStopped'
    'controller.command',             '-',    'control',    'decision', true,  '', 'message',  'command issued at each decision (1 = ON), after any fault on it'
    'controller.methane_stale',       '-',    'control',    'decision', true,  '', 'decision', 'methane reading expired at the decision'
    'controller.water_stale',         '-',    'control',    'decision', true,  '', 'decision', 'water reading expired at the decision'
    'controller.methane_age_s',       's',    'control',    'decision', true,  '', 'decision', 'age of the methane reading at the decision (NaN before the first)'
    'controller.water_age_s',         's',    'control',    'decision', true,  '', 'decision', 'age of the water reading at the decision (NaN before the first)'
    'controller.stuck',               '-',    'control',    'decision', true,  '', 'decision', 'status flag: longer than stuck_after in one state'
    'controller.water_effective_m',   'm',    'control',    'decision', false, '', 'decision', 'water value on which the decision is taken (-Inf: expired and not trusted)'
    'controller.methane_effective_pct','%',   'control',    'decision', false, '', 'decision', 'methane value on which the decision is taken (Inf: expired and not trusted)'
    'controller.readings_available',  '-',    'control',    'decision', false, '', 'decision', 'both readings have arrived at least once'
    'water_sensor.reading_m',         'm',    'measured',   'event',    true,  '', 'message',  'reading of water_sensor as sent (after noise and any fault); absent readings are not listed'
    'methane_sensor.reading_pct',     '%',    'measured',   'event',    true,  '', 'message',  'reading of methane_sensor as sent (after noise and any fault); absent readings are not listed'
    'interlock.sensor_reading_pct',   '%',    'measured',   'event',    true,  'interlock', 'message', 'methane reading as received by the interlock'
    'interlock.inhibit',              '-',    'control',    'held',     true,  'interlock', 'grid', 'interlock demands that the motor be without power (reading high, or expired under fail-safe)'
    'interlock.gate_open',            '-',    'electrical', 'held',     true,  'interlock', 'grid', 'gate lets power through to the motor (1)'
    'interlock.input_age_s',          's',    'control',    'held',     true,  'interlock', 'grid', 'age of the interlock''s reading (NaN before the first)'
    'interlock_sensor.reading_pct',   '%',    'measured',   'event',    true,  'interlock', 'message', 'reading of interlock_sensor as sent (after noise and any fault); absent readings are not listed'
    };
signals = cell2table(rows, 'VariableNames', {'name', 'unit', 'nature', 'sampling', 'in_python', 'needs', 'logged_as', 'meaning'});
signals.field = strrep(signals.name, '.', '__');
signals.exists = ~strcmp(signals.needs, 'interlock') | strcmp(arch.methane_interlock, 'local');
signals = signals(:, {'name', 'field', 'unit', 'nature', 'sampling', 'in_python', 'exists', 'logged_as', 'meaning'});
end
