function settings = dependbench_setup(settings)
%DEPENDBENCH_SETUP  Prepare a MATLAB session for the Simulink implementation of the mine-pump CPS.
%
%   dependbench_setup            with the default settings
%   dependbench_setup(settings)  with settings from dependbench_settings(...)
%
%   Adds this folder, its verification scripts and the fault-injection toolbox to the MATLAB path (the toolbox stays where
%   it is and is not modified) and directs Simulink's generated files to the work folder.

if nargin < 1 || isempty(settings), settings = dependbench_settings(); end
here = fileparts(mfilename('fullpath'));
addpath(here);
addpath(fullfile(here, 'verification'));
if isempty(settings.fiblock_path) || ~isfile(fullfile(settings.fiblock_path, 'FIBlockLib.slx'))
    error('dependbench:setup', ['The MATLAB fault-injection toolbox FIBlock was not found (FIBlockLib.slx; looked in "%s"). ' ...
        'Download it from https://github.com/TagirFabarisov/FIBlock and either put the folder, named FIBlock, beside this ' ...
        'repository or inside simulink/, or give its location: dependbench_setup(dependbench_settings(''fiblock_path'', ''...'')), ' ...
        'or the environment variable DEPENDBENCH_FIBLOCK_PATH.'], settings.fiblock_path);
end
addpath(settings.fiblock_path);
addpath(fullfile(settings.fiblock_path, 'Fault_injection'));
if ~isfolder(settings.work_folder), mkdir(settings.work_folder); end
Simulink.fileGenControl('set', 'CacheFolder', settings.work_folder, 'CodeGenFolder', settings.work_folder, 'createDir', true);
end
