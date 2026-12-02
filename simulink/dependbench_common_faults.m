function faults = dependbench_common_faults(scenario)
%DEPENDBENCH_COMMON_FAULTS  A fault scenario written once for both implementations of the exemplar.
%
%   faults = dependbench_common_faults('examples/common_fault_scenario.json')
%   faults = dependbench_common_faults(struct)          % the decoded content of such a file
%
%   The file is the one read by the Python side (dependbench.adapters.common_faults.faults_from_common):
%
%     {"schema": "dependbench-common-faults-1",
%      "faults": [{"name": "readings lost", "point": "methane_link.message", "kind": "absent", "start_s": 600, "duration_s": 300},
%                 {"name": "reads low", "point": "methane_sensor.reading_pct", "kind": "offset", "value": -0.3, "start_s": 1200, "duration_s": null}]}
%
%   Only the four kinds of fault that mean the same in the two fault libraries are covered, each started at a
%   given time and lasting a given time ("duration_s": null = until the end):
%
%     kind            toolbox fault used here                               FIBlock-Python
%     offset          'Sensor: Offset', value                               Bias(value)
%     forced_value    'Network: Package drop', value                        StuckAt(value)
%     held_value      'Sensor: Stuck-at fault'                              Freeze()
%     absent          'Network: Package drop' (value NaN at a value point)  PacketLoss(1.0)
%
%   Noise, delay, gain, drift, bit flips, repeated messages and randomly timed faults are left out on purpose:
%   the two libraries differ there (docs/SIMULINK_PYTHON_CORRESPONDENCE.md, section 2.4). Use dependbench_fault
%   directly for those. The result is a fault scenario for run_dependbench / run_dependbench_pair.

if ischar(scenario) || isstring(scenario)
    scenario = jsondecode(fileread(char(scenario)));
end
if ~isstruct(scenario) || ~isfield(scenario, 'schema') || ~any(strcmp(scenario.schema, {'dependbench-common-faults-1', 'riskcps-common-faults-1'})) || ~isfield(scenario, 'faults')
    error('dependbench:InvalidFault', 'A common fault scenario has "schema": "dependbench-common-faults-1" and a list "faults".');
end
list = scenario.faults;
if isstruct(list), list = num2cell(list); end          % jsondecode gives a structure array when all entries have the same fields
faults = [];
for i = 1:numel(list)
    f = list{i};
    for need = {'point', 'kind', 'start_s'}
        if ~isfield(f, need{1}), error('dependbench:InvalidFault', 'Fault %d of the common scenario lacks "%s".', i, need{1}); end
    end
    value = 0;
    if isfield(f, 'value') && ~isempty(f.value), value = double(f.value); end
    switch char(f.kind)
        case 'offset',       type = 'Sensor: Offset';
        case 'forced_value', type = 'Network: Package drop';
        case 'held_value',   type = 'Sensor: Stuck-at fault';
        case 'absent'
            type = 'Network: Package drop';
            if endsWith(char(f.point), '.message'), value = 0; else, value = NaN; end
        otherwise
            error('dependbench:InvalidFault', ['Fault %d: kind "%s" is not one of offset, forced_value, held_value, absent ' ...
                '(the kinds that mean the same in both fault libraries).'], i, char(f.kind));
    end
    if any(strcmp(char(f.kind), {'offset', 'forced_value'})) && (~isfield(f, 'value') || isempty(f.value))
        error('dependbench:InvalidFault', 'Fault %d: kind "%s" needs a value.', i, char(f.kind));
    end
    if ~isfield(f, 'duration_s') || isempty(f.duration_s)
        one = dependbench_fault(f.point, type, value, 'Deterministic', f.start_s, 'Infinite time', 0);
    else
        one = dependbench_fault(f.point, type, value, 'Deterministic', f.start_s, 'Constant time', f.duration_s);
    end
    faults = [faults, one]; %#ok<AGROW>
end
end
