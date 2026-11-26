function ok = vcheck(fid, condition, varargin)
%VCHECK  Record one check as PASS or FAIL.
ok = all(condition(:));
word = 'PASS'; if ~ok, word = 'FAIL'; end
vprint(fid, '  [%s] %s\n', word, sprintf(varargin{:}));
end
