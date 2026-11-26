function s = riskcps_setkey(s, key, value)
%RISKCPS_SETKEY  Set the field named by a dotted key ("pump.rated_flow_m3_s") in a nested structure.
parts = strsplit(key, '.');
s = setfield(s, parts{:}, value);
end
