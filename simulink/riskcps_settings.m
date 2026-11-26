function settings = riskcps_settings(varargin)
%RISKCPS_SETTINGS  Settings of the Simulink implementation that are not part of the modelled system.
%
%   settings = riskcps_settings()                       the defaults
%   settings = riskcps_settings('fixed_step_s', 0.25)   with changes (name, value pairs)
%
%   fiblock_path   folder of the owner's MATLAB fault-injection toolbox (FIBlockLib.slx, FIInit.m,
%                  Fault_injection/). The toolbox is used from where it is and is never modified.
%                  The environment variable RISKCPS_FIBLOCK_PATH, if set, replaces the default.
%   fixed_step_s   step of the fixed-step solver. Every period and latency of the model must be a
%                  whole number of these steps (0.5 s suits the documented variants).
%   solver         fixed-step integration method for the continuous physical states.
%   model          name of the Simulink model.
%   work_folder    where Simulink puts its generated files (simulation cache, generated code).
%   python         Python interpreter of the reference implementation (used only by the optional
%                  helpers in python/ and by the comparison in verification/).
%   reference_root folder of the Python reference implementation (the repository root).

here = fileparts(mfilename('fullpath'));
settings.fiblock_path = '/Users/tagir.fabarisov/Documents/MATLAB/RLFI';
if ~isempty(getenv('RISKCPS_FIBLOCK_PATH')), settings.fiblock_path = getenv('RISKCPS_FIBLOCK_PATH'); end
settings.fixed_step_s = 0.5;
settings.solver = 'ode4';
settings.model = 'riskcps_minepump';
settings.work_folder = fullfile(here, 'work');
if ~isempty(getenv('RISKCPS_WORK_FOLDER')), settings.work_folder = getenv('RISKCPS_WORK_FOLDER'); end
settings.reference_root = fileparts(here);
settings.python = fullfile(settings.reference_root, '.venv', 'bin', 'python');
if mod(numel(varargin), 2) ~= 0, error('riskcps:settings', 'Settings are given as name, value pairs.'); end
for i = 1:2:numel(varargin)
    if ~isfield(settings, varargin{i})
        error('riskcps:settings', 'Unknown setting "%s". Known settings: %s.', varargin{i}, strjoin(fieldnames(settings), ', '));
    end
    settings.(varargin{i}) = varargin{i + 1};
end
end
