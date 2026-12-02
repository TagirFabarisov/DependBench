function name = vlogfolder(new)
%VLOGFOLDER  Name of the folder (inside verification/) to which the logs of a run are written.
%   'logs_of_my_run' unless run_all_verification(..., 'record') has chosen 'logs' for this MATLAB session.
if nargin > 0, setappdata(0, 'dependbench_verification_logs', new); end
name = 'logs_of_my_run';
if isappdata(0, 'dependbench_verification_logs'), name = getappdata(0, 'dependbench_verification_logs'); end
end
