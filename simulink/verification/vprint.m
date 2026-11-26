function vprint(fid, varargin)
%VPRINT  Write a line to the verification log and to the screen.
fprintf(fid, varargin{:});
fprintf(varargin{:});
end
