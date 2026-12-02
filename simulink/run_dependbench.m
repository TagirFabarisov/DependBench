function result = run_dependbench(arch, cond, faults, seed, varargin)
%RUN_DEPENDBENCH  One execution of the mine-pump CPS in Simulink.
%
%   result = run_dependbench()                                   default architecture, nominal conditions, seed 0
%   result = run_dependbench(arch, cond, faults, seed)
%   result = run_dependbench(arch, cond, faults, seed, 'exogenous', exo, 'fault_seed', n, 'settings', settings)
%
%   arch     architecture (dependbench_architecture); [] = the default
%   cond     conditions (dependbench_conditions); [] = nominal scenario, 7200 s
%   faults   fault scenario: structure array of dependbench_fault(...), or a cell array with one row
%            {point, type, value, event, event value, effect, effect value} per fault; [] = none
%   seed     fixes the whole environment (initial state, inflow, surges, methane releases) and the
%            sensors' noise
%
%   Options
%     'exogenous'   an environment made beforehand (dependbench_generate_exogenous, dependbench_load_exogenous);
%                   the seed is then used for nothing but the default fault seed
%     'align_fault_starts'  true: the start time of a deterministic fault is read as "from the first
%                   execution of its injector at or after this time" (as the Python implementation
%                   reads it) and a constant duration is shortened by the shift; default false: a
%                   start time that is not an execution instant of the injector is refused
%     'fault_seed'  seed of MATLAB's global random generator, from which the fault-injection toolbox
%                   takes all its random draws; default: the seed
%     'settings'    dependbench_settings(...)
%
%   Result (a structure)
%     signals       one field per recorded signal (name with "." written as "__"), each with
%                   name, time, values, unit, nature, sampling, in_python, meaning; see dependbench_signals
%     metrics       descriptive physical quantities and counts, with the names of the Python
%                   implementation; metric_units gives their units
%     fault_flags   for every injection point of the architecture: time and the toolbox's flag
%                   (1 while the injector's fault is active)
%     faults        the configured faults with the evidence of their activation
%     messages      per link and kind of content: messages offered, sent, dropped, delivered
%     architecture, conditions, exogenous, parameters, provenance
%
%   The execution reports what happened. It evaluates nothing: there are no requirements, objectives
%   or verdicts in this implementation.

if nargin < 1 || isempty(arch), arch = dependbench_architecture(); end
if nargin < 2 || isempty(cond), cond = dependbench_conditions(); end
if nargin < 3, faults = []; end
if nargin < 4 || isempty(seed), seed = 0; end
opt = struct('exogenous', [], 'fault_seed', [], 'settings', [], 'align_fault_starts', false);
for i = 1:2:numel(varargin)
    if ~isfield(opt, varargin{i}), error('dependbench:run', 'Unknown option "%s". Options: exogenous, fault_seed, settings, align_fault_starts.', varargin{i}); end
    opt.(varargin{i}) = varargin{i + 1};
end
settings = opt.settings; if isempty(settings), settings = dependbench_settings(); end
arch = dependbench_architecture(arch); cond = dependbench_conditions(cond);
exo = opt.exogenous; if isempty(exo), exo = dependbench_generate_exogenous(cond, seed); end
fault_seed = opt.fault_seed; if isempty(fault_seed), fault_seed = seed; end
if ~(isnumeric(fault_seed) && isscalar(fault_seed) && fault_seed >= 0 && fault_seed == round(fault_seed))
    error('dependbench:run', 'fault_seed must be a non-negative whole number.');
end

dependbench_setup(settings);
mdl = settings.model;
here = fileparts(mfilename('fullpath'));
if ~bdIsLoaded(mdl)
    if ~isfile(fullfile(here, [mdl '.slx'])), error('dependbench:run', 'The model %s.slx does not exist yet: run build_dependbench_model first.', mdl); end
    load_system(fullfile(here, [mdl '.slx']));
end
[P, X] = dependbench_resolve(arch, cond, exo, settings);
h = settings.fixed_step_s;

% ---- the injection points of this architecture and their blocks
points = dependbench_injection_points(arch, P);
blocks = find_system(mdl, 'LookUnderMasks', 'none', 'FollowLinks', 'off', 'MatchFilter', @Simulink.match.allVariants, 'Tag', 'dependbench_injection_point');
block_of = containers.Map(get_param(blocks, 'Name'), blocks);
faults = normalise_faults(faults);

in = Simulink.SimulationInput(mdl);
in = in.setVariable('P', P, 'Workspace', mdl);
in = in.setVariable('X', X, 'Workspace', mdl);
in = in.setBlockParameter([mdl '/Network/sensor communication'], 'LabelModeActiveChoice', arch.comm_topology);
in = in.setBlockParameter([mdl '/Protection/methane interlock'], 'LabelModeActiveChoice', arch.methane_interlock);
in = in.setModelParameter('StopTime', num2str(cond.horizon_s, 17), 'FixedStep', num2str(h, 17), 'Solver', settings.solver);
% all random draws of the fault-injection toolbox come from MATLAB's global generator: seed it at the start
in = in.setModelParameter('StartFcn', sprintf('rng(%d, ''twister'');', fault_seed));

% ---- the fault scenario: written into the injectors' parameters for this execution only
mask_type = containers.Map({'Sensor: Offset', 'Sensor: Noise', 'Sensor: Stuck-at fault', 'Network: Package drop', 'Hardware: Bit flips', 'Network: Time delay'}, ...
    {'Bias/Offset', 'Noise', 'Stuck-at', 'Package drop', 'Bit flips', 'Time delay'});
for i = 1:numel(faults)
    f = faults(i);
    row = find(strcmp(points.point, f.point));
    if isempty(row)
        error('dependbench:UnknownInjectionPoint', 'There is no injection point "%s". Points: %s.', f.point, strjoin(points.point', ', '));
    end
    if ~points.active(row)
        error('dependbench:UnavailableInjectionPoint', 'The injection point "%s" does not exist in this architecture (it needs %s).', f.point, points.exists_when{row});
    end
    if sum(strcmp({faults.point}, f.point)) > 1
        error('dependbench:InvalidFault', 'More than one fault at "%s": one injector sits at each point.', f.point);
    end
    if strcmp(points.kind{row}, 'message') && ~strcmp(f.type, 'Network: Package drop')
        error('dependbench:UnsupportedFaultAtPoint', ['"%s" is the delivery of messages on a link: the only fault there is ''Network: Package drop'' ' ...
            '(messages sent while the fault is active are not delivered). To change the value inside a message use the link''s payload point.'], f.point);
    end
    if isnan(f.value) && ~(points.may_be_absent(row) && strcmp(f.type, 'Network: Package drop'))
        error('dependbench:UnsupportedFaultAtPoint', ['The value NaN ("nothing passes") is accepted only with ''Network: Package drop'' at a point ' ...
            'that may be absent; "%s" (%s) is not such a case.'], f.point, f.type);
    end
    event_value = f.event_value;
    effect_value = f.effect_value;
    if strcmp(f.event, 'Deterministic') && opt.align_fault_starts
        % "from the first execution of the injector at or after the given time", which is how the Python
        % implementation reads a start time; a constant duration is shortened by the shift so that the
        % fault still ends at the given start plus the given duration
        k = max(0, ceil((f.event_value - points.offset_s(row)) / points.period_s(row) - 1e-9));
        aligned = points.offset_s(row) + k * points.period_s(row);
        if strcmp(f.effect, 'Constant time')
            effect_value = f.effect_value - (aligned - f.event_value);
            if effect_value <= 0
                error('dependbench:InvalidFault', ['The fault at "%s" would last %g s from %g s, but its injector is next executed at %g s: ' ...
                    'nothing would be affected.'], f.point, f.effect_value, f.event_value, aligned);
            end
        end
        f.event_value = aligned;
    end
    if strcmp(f.event, 'Deterministic')
        % the toolbox starts a deterministic fault when the simulation time EQUALS the event value at an
        % execution of the injector: the time must be one of the instants at which this injector is executed
        k = (f.event_value - points.offset_s(row)) / points.period_s(row);
        if k < -1e-9 || abs(k - round(k)) > 1e-9 || f.event_value > cond.horizon_s
            first = points.offset_s(row) + points.period_s(row) * max(0, floor(k));
            error('dependbench:InvalidFault', ['The injector at "%s" is executed every %g s (first at %g s; one execution per %s). A deterministic ' ...
                'fault must start at one of these instants, within the horizon; %g s is not one. Nearest: %g s or %g s.'], f.point, points.period_s(row), ...
                points.offset_s(row), points.executes{row}, f.event_value, first, first + points.period_s(row));
        end
        event_value = round((round(k) * points.period_s(row) + points.offset_s(row)) / h) * h;      % the solver's own value of that instant
    end
    b = block_of(f.point);
    in = in.setBlockParameter(b, 'FInjEnable', 'on', b, 'FaultType', mask_type(f.type), b, 'FaultValue', num2str(f.value, 17), ...
        b, 'FaultEvent', f.event, b, 'EventValue', num2str(event_value, 17), b, 'FaultEffect', f.effect, b, 'EffectValue', num2str(effect_value, 17));
end

% ---- the execution
clock_start = tic;
out = sim(in);
wall_time = toc(clock_start);
logs = out.logsout;
logged = logs.getElementNames;

% ---- signals
registry = dependbench_signals(arch);
state_names = {'Stopped', 'Ready', 'Running', 'WaterLowStopped', 'MethaneHighStopped'};
result = struct();
result.signals = struct();
for i = 1:height(registry)
    if ~registry.exists(i), continue, end
    s = struct('name', registry.name{i}, 'time', [], 'values', [], 'unit', registry.unit{i}, 'nature', registry.nature{i}, ...
        'sampling', registry.sampling{i}, 'in_python', registry.in_python(i), 'meaning', registry.meaning{i});
    switch registry.logged_as{i}
        case 'exogenous'            % surges: at the end of the inflow step in which they entered
            k = find(exo.surge_m3 > 0);
            s.time = k * exo.dt; s.values = exo.surge_m3(k);
        case 'grid'
            [s.time, s.values] = logged_values(logs, registry.field{i});
        case 'decision'             % one value per decision; the first decision is one period after the start
            [t, v] = logged_values(logs, registry.field{i});
            keep = t > 0;
            s.time = t(keep); s.values = v(keep);
        case 'message'              % [value, sampling time, valid]: one entry per message that exists
            [t, v] = logged_values(logs, registry.field{i});
            keep = v(:, 3) ~= 0;
            s.time = t(keep); s.values = v(keep, 1); s.sampled_at = v(keep, 2);
    end
    if strcmp(registry.name{i}, 'controller.state'), s.state_names = state_names; s.labels = state_names(s.values + 1)'; end
    result.signals.(registry.field{i}) = s;
end

% ---- evidence of fault activation: the toolbox's flag of every injector
result.fault_flags = struct();
activated = false(height(points), 1); first_active = nan(height(points), 1); last_active = nan(height(points), 1); executions = zeros(height(points), 1);
for i = 1:height(points)
    if ~points.active(i), continue, end
    field = strrep(points.point{i}, '.', '__');
    [t, v] = logged_values(logs, ['fflag__' field]);
    result.fault_flags.(field) = struct('point', points.point{i}, 'time', t, 'flag', v, 'period_s', points.period_s(i), 'offset_s', points.offset_s(i));
    on = v ~= 0;
    activated(i) = any(on); executions(i) = sum(on);
    if any(on), first_active(i) = t(find(on, 1)); last_active(i) = t(find(on, 1, 'last')); end
end
n = numel(faults);
ft = table(cell(n, 1), cell(n, 1), zeros(n, 1), cell(n, 1), zeros(n, 1), cell(n, 1), zeros(n, 1), false(n, 1), nan(n, 1), nan(n, 1), zeros(n, 1), ...
    'VariableNames', {'point', 'type', 'value', 'event', 'event_value', 'effect', 'effect_value', 'activated', 'first_active_s', 'last_active_s', 'executions_active'});
for i = 1:n
    row = find(strcmp(points.point, faults(i).point));
    ft(i, :) = {faults(i).point, faults(i).type, faults(i).value, faults(i).event, faults(i).event_value, faults(i).effect, faults(i).effect_value, ...
        activated(row), first_active(row), last_active(row), executions(row)};
end
result.faults = ft;
configured = ismember(points.point, {faults.point}');
result.unconfigured_injectors_active = points.point(points.active & ~configured & activated);   % must be empty

% ---- messages on the links
link = {}; kind = {}; offered = []; sent = []; dropped = []; delivered = [];
for i = 1:numel(logged)
    if strncmp(logged{i}, 'traffic__', 9)
        parts = strsplit(logged{i}, '__');
        [t, v] = logged_values(logs, logged{i});
        is_sent = v(:, 2) ~= 0;
        link{end + 1, 1} = parts{2}; kind{end + 1, 1} = parts{3}; %#ok<AGROW>
        offered(end + 1, 1) = sum(v(:, 1) ~= 0); sent(end + 1, 1) = sum(is_sent); %#ok<AGROW>
        dropped(end + 1, 1) = sum(v(:, 1) ~= 0 & ~is_sent); %#ok<AGROW>
        delivered(end + 1, 1) = sum(is_sent & t + P.link.latency_s <= cond.horizon_s + 1e-9); %#ok<AGROW>
    end
end
result.messages = sortrows(table(link, kind, offered, sent, dropped, delivered), {'link', 'kind'});

% ---- descriptive quantities (names and definitions of the Python implementation)
S = result.signals;
level = S.sump__level_m.values; conc = S.methane__concentration_pct.values;
energized = S.pump__energized.values(1:end - 1) ~= 0;       % electrical state during each solver step
m = struct(); u = struct();
    function put(name, value, unit), m.(name) = value; u.(name) = unit; end
put('water_incoming_m3', S.sump__water_incoming_m3.values(end), 'm3');
put('water_removed_m3', S.sump__water_removed_m3.values(end), 'm3');
put('water_balance_residual_m3', P.sump.area_m2 * (level(end) - level(1)) - (m.water_incoming_m3 - m.water_removed_m3), 'm3');
put('peak_water_level_m', max(level), 'm');
put('final_water_level_m', level(end), 'm');
put('time_above_flood_level_s', h * sum(level(2:end) > P.sump.flood_level_m), 's');
put('pump_electrical_energy_kwh', P.pump.rated_power_kw * h * sum(energized) / 3600, 'kWh');
put('motor_energized_s', h * sum(energized), 's');
put('pump_discharging_s', h * sum(diff(S.sump__water_removed_m3.values) > 0), 's');
put('motor_energization_changes', sum(diff([false; energized]) ~= 0), 'count');
put('peak_methane_pct', max(conc), '%');
put('final_methane_pct', conc(end), '%');
for thr = cond.methane_thresholds_pct
    key = strrep(sprintf('%g', thr), '.', 'p');
    put(['methane_time_above_' key 'pct_s'], h * sum(conc(2:end) >= thr), 's');
    put(['motor_energized_above_' key 'pct_s'], h * sum(energized & conc(2:end) >= thr), 's');
end
put('methane_emitted_m3', S.methane__emitted_m3.values(end), 'm3');
put('methane_exhausted_m3', S.methane__exhausted_m3.values(end), 'm3');
put('methane_mass_balance_residual_m3', P.station.volume_m3 * (conc(end) - conc(1)) / 100 - (m.methane_emitted_m3 - m.methane_exhausted_m3), 'm3');
put('ventilation_air_volume_m3', S.ventilation__air_volume_m3.values(end), 'm3');
put('controller_transitions', sum(diff([0; S.controller__state.values]) ~= 0), 'count');
put('messages_sent', sum(result.messages.sent), 'count');
put('messages_delivered', sum(result.messages.delivered), 'count');
put('messages_dropped', sum(result.messages.dropped), 'count');
put('faults_configured', numel(faults), 'count');
put('faults_activated', sum(ft.activated), 'count');
result.metrics = m; result.metric_units = u;

result.architecture = arch;
result.conditions = cond;
result.exogenous = exo;
result.parameters = P;
release = matlabRelease;
result.provenance = struct('implementation', 'Simulink', 'model', mdl, 'model_profile', dependbench_parameters().id, ...
    'model_profile_version', dependbench_parameters().version, 'matlab_release', sprintf('%s Update %d', release.Release, release.Update), ...
    'solver', settings.solver, 'fixed_step_s', h, 'seed', seed, 'fault_seed', fault_seed, 'environment_source', exo.source, ...
    'fault_injection_toolbox', settings.fiblock_path, 'wall_time_s', wall_time, 'executed_at', char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm:ss')));
end

function [t, v] = logged_values(logs, name)
el = logs.getElement(name);
if isa(el, 'Simulink.SimulationData.Dataset')
    if el.numElements ~= 1, error('dependbench:run', 'Expected exactly one recorded signal named %s, found %d.', name, el.numElements); end
    el = el.getElement(1);
end
t = el.Values.Time; v = el.Values.Data;
if ndims(v) == 3, v = squeeze(v)'; end       % vector signals may be stored as 1-by-n-by-samples
end

function faults = normalise_faults(faults)
empty = struct('point', {}, 'type', {}, 'value', {}, 'event', {}, 'event_value', {}, 'effect', {}, 'effect_value', {});
if isempty(faults), faults = empty; return, end
if iscell(faults)
    if size(faults, 2) ~= 7 && numel(faults) == 7, faults = reshape(faults, 1, 7); end
    if size(faults, 2) ~= 7
        error('dependbench:InvalidFault', 'A fault scenario as a cell array has one row {point, type, value, event, event value, effect, effect value} per fault.');
    end
    list = empty;
    for i = 1:size(faults, 1), list(end + 1) = dependbench_fault(faults{i, :}); end %#ok<AGROW>
    faults = list; return
end
if ~isstruct(faults), error('dependbench:InvalidFault', 'A fault scenario is a structure array of dependbench_fault(...) or a cell array.'); end
list = empty;
for i = 1:numel(faults)
    f = faults(i);
    list(end + 1) = dependbench_fault(f.point, f.type, f.value, f.event, f.event_value, f.effect, f.effect_value); %#ok<AGROW>
end
faults = list;
end
