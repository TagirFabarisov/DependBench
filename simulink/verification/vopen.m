function fid = vopen(name, title)
%VOPEN  Open the log of one verification script.
%   A run writes to verification/logs_of_my_run/<name>.log, so that the record supplied with the repository
%   (verification/logs/) stays as it is and the two can be compared. run_all_verification(..., 'record')
%   writes the supplied record itself.
folder = fullfile(fileparts(mfilename('fullpath')), vlogfolder());
if ~isfolder(folder), mkdir(folder); end
fid = fopen(fullfile(folder, [name '.log']), 'w');
release = matlabRelease;
vprint(fid, '%s\n%s\n', title, repmat('=', 1, numel(title)));
vprint(fid, 'Script: verification/%s.m   Date: %s   MATLAB %s Update %d\n\n', name, char(datetime('now', 'Format', 'yyyy-MM-dd HH:mm')), release.Release, release.Update);
end
