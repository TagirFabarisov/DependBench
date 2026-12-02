function arch = dependbench_architecture(varargin)
%DEPENDBENCH_ARCHITECTURE  The architecture of one mine-pump CPS: the same decisions as Python's Architecture.
%
%   arch = dependbench_architecture()                                  the documented default
%   arch = dependbench_architecture('methane_interlock', 'local', ...) with changes (name, value pairs)
%   arch = dependbench_architecture(struct_with_some_decisions)        from a structure
%   info = dependbench_architecture('-decisions')                      table of the decisions and their options
%
%   Decisions (names, options and defaults as in dependbench.Architecture):
%     comm_topology           'independent' | 'shared'     one link per sensor, or both sensors on one link
%     methane_interlock       'none' | 'local'             optional independent protection
%     water_sensor            'basic' | 'precise'
%     methane_sensor          'basic' | 'precise'
%     interlock_sensor        'basic' | 'precise'
%     link                    'fast' | 'slow'
%     pump                    'standard' | 'large'
%     ventilation             'baseline'
%     methane_stale_policy    'fail_safe_on_timeout' | 'hold_last'
%     water_stale_policy      'hold_last' | 'fail_safe_on_timeout'
%     command_stale_policy    'fail_safe_on_timeout' | 'hold_last'
%     interlock_stale_policy  'fail_safe_on_timeout' | 'hold_last'
%     water_high_m 2.0, water_low_m 1.0                    [m]  controller starts / stops pumping
%     methane_inhibit_pct 0.8, methane_release_pct 0.6     [%]  controller inhibits / allows the pump
%     interlock_inhibit_pct 0.9, interlock_hysteresis_pct 0.2   [%, % points]
%     methane_timeout_s 25, water_timeout_s 30, command_timeout_s 25, interlock_timeout_s 25   [s]
%     overrides               component parameters, {'pump.rated_flow_m3_s', 0.025; ...}
%
%   Constraints (checked here, as in Python): water_low_m < water_high_m;
%   methane_release_pct < methane_inhibit_pct; 0 <= interlock_hysteresis_pct <= interlock_inhibit_pct.

FAIL_SAFE = 'fail_safe_on_timeout'; HOLD_LAST = 'hold_last';
% decision, options, default, structural, meaning
categorical = {
    'comm_topology',          {'independent', 'shared'}, 'independent', true,  'one link per sensor, or both sensors on one shared link (a common dependency)'
    'methane_interlock',      {'none', 'local'},         'none',        true,  'optional independent protection: own methane sensor and a gate on the motor supply'
    'water_sensor',           {'basic', 'precise'},      'basic',       false, 'water-level sensor variant (sampling period, noise)'
    'methane_sensor',         {'basic', 'precise'},      'basic',       false, 'the controller''s methane sensor variant'
    'interlock_sensor',       {'basic', 'precise'},      'basic',       false, 'the interlock''s own methane sensor variant, chosen independently'
    'link',                   {'fast', 'slow'},          'fast',        false, 'latency of every communication link'
    'pump',                   {'standard', 'large'},     'standard',    false, 'pump variant (rated flow, rated power, rotor time constants)'
    'ventilation',            {'baseline'},              'baseline',    false, 'ventilation variant (rated fresh-air flow); other flows through overrides'
    'methane_stale_policy',   {FAIL_SAFE, HOLD_LAST},    FAIL_SAFE,     false, 'what the controller does when its methane reading is older than the timeout'
    'water_stale_policy',     {HOLD_LAST, FAIL_SAFE},    HOLD_LAST,     false, 'what the controller does when its water reading is older than the timeout'
    'command_stale_policy',   {FAIL_SAFE, HOLD_LAST},    FAIL_SAFE,     false, 'what the pump does when its last command is older than the timeout'
    'interlock_stale_policy', {FAIL_SAFE, HOLD_LAST},    FAIL_SAFE,     false, 'what the interlock does when its own reading is older than the timeout'
    };
% decision, default, unit, meaning
numerical = {
    'water_high_m',             2.0,  'm',        'controller starts pumping at or above'
    'water_low_m',              1.0,  'm',        'controller stops pumping at or below'
    'methane_inhibit_pct',      0.8,  '%',        'controller inhibits the pump at or above'
    'methane_release_pct',      0.6,  '%',        'controller allows the pump again at or below'
    'interlock_inhibit_pct',    0.9,  '%',        'interlock cuts the motor supply at or above'
    'interlock_hysteresis_pct', 0.2,  '% points', 'interlock releases at or below inhibit minus this'
    'methane_timeout_s',        25.0, 's',        'age at or beyond which the controller''s methane reading is expired'
    'water_timeout_s',          30.0, 's',        'age at or beyond which the controller''s water reading is expired'
    'command_timeout_s',        25.0, 's',        'age at or beyond which the pump''s last command is expired'
    'interlock_timeout_s',      25.0, 's',        'age at or beyond which the interlock''s own reading is expired'
    };

if nargin == 1 && ischar(varargin{1}) && strcmp(varargin{1}, '-decisions')
    decision = [categorical(:, 1); numerical(:, 1)];
    kind = [repmat({'categorical'}, size(categorical, 1), 1); repmat({'numerical'}, size(numerical, 1), 1)];
    options = [cellfun(@(o) strjoin(o, ', '), categorical(:, 2), 'UniformOutput', false); repmat({'-'}, size(numerical, 1), 1)];
    default = [categorical(:, 3); cellfun(@(v) sprintf('%g', v), numerical(:, 2), 'UniformOutput', false)];
    unit = [repmat({'-'}, size(categorical, 1), 1); numerical(:, 3)];
    meaning = [categorical(:, 5); numerical(:, 4)];
    arch = table(decision, kind, options, default, unit, meaning);
    return
end

arch = struct();
for i = 1:size(categorical, 1), arch.(categorical{i, 1}) = categorical{i, 3}; end
for i = 1:size(numerical, 1), arch.(numerical{i, 1}) = numerical{i, 2}; end
arch.overrides = cell(0, 2);

% ---- the changes asked for
if nargin == 1 && isstruct(varargin{1})
    given = varargin{1};
    names = fieldnames(given); values = struct2cell(given);
else
    if mod(nargin, 2) ~= 0, error('dependbench:InvalidArchitecture', 'Architecture decisions are given as name, value pairs.'); end
    names = varargin(1:2:end); values = varargin(2:2:end);
end
for i = 1:numel(names)
    if ~(ischar(names{i}) || isstring(names{i})) || ~isfield(arch, names{i})
        error('dependbench:InvalidArchitecture', 'Unknown architecture decision "%s". Known decisions: %s.', char(string(names{i})), strjoin(fieldnames(arch), ', '));
    end
    arch.(char(names{i})) = values{i};
end

% ---- validation
for i = 1:size(categorical, 1)
    name = categorical{i, 1}; value = arch.(name);
    if isstring(value) && isscalar(value), value = char(value); arch.(name) = value; end
    if ~ischar(value) || ~any(strcmp(value, categorical{i, 2}))
        error('dependbench:InvalidArchitecture', '%s must be one of: %s.', name, strjoin(categorical{i, 2}, ', '));
    end
end
for i = 1:size(numerical, 1)
    name = numerical{i, 1}; value = arch.(name);
    if ~isnumeric(value) || ~isscalar(value) || ~isfinite(value)
        error('dependbench:InvalidArchitecture', '%s must be a finite number in %s.', name, numerical{i, 3});
    end
    arch.(name) = double(value);
    if value < 0 || (value == 0 && ~strcmp(name, 'interlock_hysteresis_pct'))
        error('dependbench:InvalidArchitecture', '%s must be positive, got %g.', name, value);
    end
end
for name = {'methane_inhibit_pct', 'methane_release_pct', 'interlock_inhibit_pct'}
    if arch.(name{1}) > 100, error('dependbench:InvalidArchitecture', '%s is a percentage by volume (0..100), got %g.', name{1}, arch.(name{1})); end
end
if arch.water_low_m >= arch.water_high_m
    error('dependbench:InvalidArchitecture', 'water_low_m (%g) must be below water_high_m (%g).', arch.water_low_m, arch.water_high_m);
end
if arch.methane_release_pct >= arch.methane_inhibit_pct
    error('dependbench:InvalidArchitecture', 'methane_release_pct (%g) must be below methane_inhibit_pct (%g).', arch.methane_release_pct, arch.methane_inhibit_pct);
end
if arch.interlock_hysteresis_pct > arch.interlock_inhibit_pct
    error('dependbench:InvalidArchitecture', 'interlock_hysteresis_pct must not exceed interlock_inhibit_pct (the release level would be negative).');
end
arch.overrides = dependbench_check_overrides(arch.overrides, 'component', 'dependbench:InvalidArchitecture');
end
