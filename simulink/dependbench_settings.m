function settings = dependbench_settings(varargin)
%DEPENDBENCH_SETTINGS  Settings of the Simulink implementation that are not part of the modelled system.
%
%   settings = dependbench_settings()                       the defaults
%   settings = dependbench_settings('fixed_step_s', 0.25)   with changes (name, value pairs)
%
%   fiblock_path   folder of the MATLAB fault-injection toolbox FIBlock (FIBlockLib.slx, FIInit.m,
%                  Fault_injection/), obtained from https://github.com/TagirFabarisov/FIBlock. The
%                  toolbox is used from where it is and is never modified. Without this setting it is
%                  looked for, in this order: in the environment variable DEPENDBENCH_FIBLOCK_PATH; on the
%                  MATLAB path; in a folder named FIBlock or RLFI inside this folder, beside this
%                  repository, or in MATLAB's user folder (userpath).
%   fixed_step_s   step of the fixed-step solver. Every period and latency of the model must be a
%                  whole number of these steps (0.5 s suits the documented variants).
%   solver         fixed-step integration method for the continuous physical states.
%   model          name of the Simulink model.
%   work_folder    where Simulink puts its generated files (simulation cache, generated code).
%   python         Python interpreter in which the Python implementation is installed (used only by
%                  the optional helpers in python/ and by the comparisons in verification/). Default:
%                  the environment .venv in the repository root; the environment variable
%                  DEPENDBENCH_PYTHON, if set, replaces it.
%   reference_root folder of the Python reference implementation (the repository root).

here = fileparts(mfilename('fullpath'));
settings.fiblock_path = find_fiblock(here);
settings.fixed_step_s = 0.5;
settings.solver = 'ode4';
settings.model = 'dependbench_minepump';
settings.work_folder = fullfile(here, 'work');
if ~isempty(getenv('DEPENDBENCH_WORK_FOLDER')), settings.work_folder = getenv('DEPENDBENCH_WORK_FOLDER'); end
settings.reference_root = fileparts(here);
if ispc, settings.python = fullfile(settings.reference_root, '.venv', 'Scripts', 'python.exe');
else, settings.python = fullfile(settings.reference_root, '.venv', 'bin', 'python'); end
if ~isempty(getenv('DEPENDBENCH_PYTHON')), settings.python = getenv('DEPENDBENCH_PYTHON'); end
if mod(numel(varargin), 2) ~= 0, error('dependbench:settings', 'Settings are given as name, value pairs.'); end
for i = 1:2:numel(varargin)
    if ~isfield(settings, varargin{i})
        error('dependbench:settings', 'Unknown setting "%s". Known settings: %s.', varargin{i}, strjoin(fieldnames(settings), ', '));
    end
    settings.(varargin{i}) = varargin{i + 1};
end
end

function folder = find_fiblock(here)
% The first place where FIBlockLib.slx is found; empty if it is found nowhere (dependbench_setup then says what to do).
folder = getenv('DEPENDBENCH_FIBLOCK_PATH');
if ~isempty(folder), return, end
onpath = which('FIBlockLib.slx');
if ~isempty(onpath), folder = fileparts(onpath); return, end
roots = {here, fileparts(fileparts(here)), userpath};
names = {'FIBlock', 'RLFI'};
for i = 1:numel(roots)
    for j = 1:numel(names)
        candidate = fullfile(roots{i}, names{j});
        if ~isempty(roots{i}) && isfile(fullfile(candidate, 'FIBlockLib.slx')), folder = candidate; return, end
    end
end
folder = '';
end
