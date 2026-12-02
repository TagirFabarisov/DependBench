function arch = varch(varargin)
%VARCH  An architecture with noise-free sensors (so that an execution has no random input at all).
%   Further component overrides can be given as 'overrides', {'key', value; ...}.
extra = cell(0, 2);
i = find(strcmp(varargin(1:2:end), 'overrides'));
if ~isempty(i)
    extra = varargin{2 * i}; varargin([2 * i - 1, 2 * i]) = [];
    if size(extra, 2) ~= 2, extra = reshape(extra, 2, [])'; end
end
quiet = {'water_sensor.noise_std_m', 0; 'methane_sensor.noise_std_pct', 0; 'interlock_sensor.noise_std_pct', 0};
arch = dependbench_architecture(varargin{:}, 'overrides', [quiet; extra]);
end
