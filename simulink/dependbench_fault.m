function fault = dependbench_fault(point, type, value, event, event_value, effect, effect_value)
%DEPENDBENCH_FAULT  One fault of a fault scenario: fault type, fault event and fault effect at an injection point.
%
%   fault = dependbench_fault(point, type, value, event, event_value, effect, effect_value)
%
%   point         name of the injection point (dependbench_injection_points), e.g. 'methane_sensor.reading_pct'
%   type, value   fault type of the toolbox and its value:
%                   'Sensor: Offset'           value is added
%                   'Sensor: Noise'            uniform noise within +- value per cent of the correct value
%                   'Sensor: Stuck-at fault'   the value at the moment of activation is held (value unused)
%                   'Network: Package drop'    the value is REPLACED by the constant "value"
%                   'Hardware: Bit flips'      "value" bits of the binary word are inverted
%                   'Network: Time delay'      the value is held and a lag remains afterwards (value unused)
%   event, event_value     when the fault starts:
%                   'Deterministic'            at the time event_value [s] (an instant at which the injector is executed)
%                   'Failure probability'      with probability event_value at each execution of the injector
%                   'Mean Time To Failure'     at a time drawn from a normal law around event_value [s]
%   effect, effect_value   how long it lasts:
%                   'Once'                     one execution (the toolbox keeps its flag raised afterwards)
%                   'Constant time'            effect_value seconds
%                   'Infinite time'            until the end
%                   'Mean Time To Repair'      a time drawn from a normal law around effect_value [s]
%
%   At a point of kind 'message' (e.g. 'methane_link.message') the fault type must be
%   'Network: Package drop': while the fault is active the messages sent on the link are not
%   delivered (the value is not used). At a point that may be absent, 'Network: Package drop' with
%   the value NaN makes the reading or command absent instead of replacing it.
%
%   A fault scenario is a structure array: faults = [dependbench_fault(...), dependbench_fault(...)].

if nargin < 7, effect_value = 0; end
types = {'Sensor: Offset', 'Bias/Offset'; 'Sensor: Noise', 'Noise'; 'Sensor: Stuck-at fault', 'Stuck-at'; ...
    'Network: Package drop', 'Package drop'; 'Hardware: Bit flips', 'Bit flips'; 'Network: Time delay', 'Time delay'};
events = {'Deterministic', 'Failure probability', 'Mean Time To Failure'};
effects = {'Once', 'Constant time', 'Infinite time', 'Mean Time To Repair'};
point = char(point); type = char(type); event = char(event); effect = char(effect);
row = find(strcmp(types(:, 1), type) | strcmp(types(:, 2), type));
if isempty(row), error('dependbench:InvalidFault', 'Unknown fault type "%s". Fault types: %s.', type, strjoin(types(:, 1)', ', ')); end
if ~any(strcmp(events, event)), error('dependbench:InvalidFault', 'Unknown fault event "%s". Fault events: %s.', event, strjoin(events, ', ')); end
if ~any(strcmp(effects, effect)), error('dependbench:InvalidFault', 'Unknown fault effect "%s". Fault effects: %s.', effect, strjoin(effects, ', ')); end
for v = {value, event_value, effect_value}
    if ~isnumeric(v{1}) || ~isscalar(v{1}), error('dependbench:InvalidFault', 'Fault value, event value and effect value must be single numbers.'); end
end
fault = struct('point', point, 'type', types{row, 1}, 'value', double(value), 'event', event, 'event_value', double(event_value), ...
    'effect', effect, 'effect_value', double(effect_value));
end
