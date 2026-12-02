function overrides = dependbench_check_overrides(overrides, side, errid)
%DEPENDBENCH_CHECK_OVERRIDES  Validate parameter overrides and return them as an N-by-2 cell {key, value}.
%
%   side = 'component'    keys that belong to components (architecture.overrides)
%   side = 'environment'  keys that belong to the environment (conditions.overrides)
%   Keys are the dotted parameter names of dependbench_parameters, e.g. 'pump.rated_flow_m3_s'.

profile = dependbench_parameters();
if isempty(overrides), overrides = cell(0, 2); return, end
if isstruct(overrides)
    error(errid, 'overrides are given as a cell array {''key'', value; ...} with the dotted parameter names.');
end
if ~iscell(overrides), error(errid, 'overrides must be a cell array {''key'', value; ...}.'); end
if size(overrides, 2) ~= 2 || (size(overrides, 1) == 1 && ischar(overrides{1, 2}))
    overrides = reshape(overrides, 2, [])';       % a flat list of pairs
end
known = unique(profile.table.parameter);
is_env = @(k) any(cellfun(@(p) strncmp(k, p, numel(p)), profile.environment_prefixes));
for i = 1:size(overrides, 1)
    key = char(overrides{i, 1}); value = overrides{i, 2};
    overrides{i, 1} = key;
    ok_side = (strcmp(side, 'environment') && is_env(key)) || (strcmp(side, 'component') && ~is_env(key));
    if ~any(strcmp(key, known)) || ~ok_side
        settable = known(cellfun(@(k) is_env(k) == strcmp(side, 'environment'), known));
        error(errid, 'Unknown %s parameter "%s" in overrides. Settable: %s.', side, key, strjoin(settable', ', '));
    end
    if ~isnumeric(value) || ~isscalar(value) || ~isfinite(value) || value < 0
        error(errid, 'Override "%s" must be a finite, non-negative number.', key);
    end
    overrides{i, 2} = double(value);
end
end
