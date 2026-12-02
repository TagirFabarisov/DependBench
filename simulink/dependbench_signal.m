function [time, values, info] = dependbench_signal(result, name)
%DEPENDBENCH_SIGNAL  A recorded signal of an execution by its name, e.g. 'sump.level_m'.
%
%   [time, values, info] = dependbench_signal(result, 'methane.concentration_pct')
%
%   The name is the one used in the Python implementation ("." between component and quantity).
%   info holds the unit, the nature of the quantity and how its samples are to be read.

field = strrep(name, '.', '__');
if ~isfield(result.signals, field)
    error('dependbench:UnknownSignal', 'No signal "%s" in this execution. Recorded signals: %s.', name, ...
        strjoin(cellfun(@(f) result.signals.(f).name, fieldnames(result.signals), 'UniformOutput', false)', ', '));
end
info = result.signals.(field);
time = info.time; values = info.values;
end
