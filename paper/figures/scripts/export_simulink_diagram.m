% Export the diagram of the Simulink model as instantiated for architecture A2 (no simulation is run).
%
%   From the repository root, in MATLAB R2024b:   run('paper/figures/scripts/export_simulink_diagram.m')
%
% The architecture is read from the transfer file written by paper/experiments/export_for_simulink.py; its
% decisions select the two variant subsystems exactly as run_riskcps does for an execution, and the parameters
% resolved for it are put into the model workspace. The diagram is then updated (compiled, not simulated) and
% printed. The structure, the variants and the parameters are not touched by hand and the model file is not saved.
% For legibility in print, three display settings are changed in memory only: the miniature previews of the
% subsystems' contents are switched off, the port labels drawn on subsystem blocks are hidden, below the top level
% the names of the port blocks are hidden, the font of the block names is enlarged, and the explanatory note at the
% top of the top level is left out. The files *_as_displayed.* are the same diagrams without these display settings.
here = fileparts(mfilename('fullpath'));
root = fileparts(fileparts(fileparts(here)));
data = fullfile(root, 'paper', 'data', 'simulink');
out = fullfile(data, 'diagram_A2');
cd(fullfile(root, 'simulink'));
riskcps_setup;
t = riskcps_transfer(fullfile(data, 'transfer_F0.json'));
arch = t.architectures{strcmp(t.labels, 'A2')};
[P, X] = riskcps_resolve(arch, t.conditions, t.environments{1}, riskcps_settings());
mdl = 'riskcps_minepump';
load_system(mdl);
ws = get_param(mdl, 'ModelWorkspace');
assignin(ws, 'P', P); assignin(ws, 'X', X);
set_param([mdl '/Network/sensor communication'], 'LabelModeActiveChoice', arch.comm_topology);
set_param([mdl '/Protection/methane interlock'], 'LabelModeActiveChoice', arch.methane_interlock);
updated = true;
try, set_param(mdl, 'SimulationCommand', 'update'); catch e, updated = false; disp(e.message); end
systems = {mdl, 'top'; [mdl '/Network'], 'network'; [mdl '/Network/sensor communication'], 'sensor_communication'; ...
           [mdl '/Network/sensor communication/' arch.comm_topology], 'sensor_communication_active'; [mdl '/Protection'], 'protection'; ...
           [mdl '/Protection/methane interlock'], 'methane_interlock'; [mdl '/Protection/methane interlock/' arch.methane_interlock], 'methane_interlock_active'; ...
           [mdl '/Control'], 'control'; [mdl '/Actuators'], 'actuators'; [mdl '/Sensors'], 'sensors'; [mdl '/Physical processes'], 'physical_processes'};
for i = 1:size(systems, 1)                      % first exactly as the model displays them
    print(['-s' systems{i, 1}], '-dpdf', fullfile(out, [systems{i, 2} '_as_displayed.pdf']));
    print(['-s' systems{i, 1}], '-dpng', '-r200', fullfile(out, [systems{i, 2} '_as_displayed.png']));
end
notes = find_system(mdl, 'SearchDepth', 1, 'FindAll', 'on', 'Type', 'annotation');   % the two lines of text for users of the model
delete(notes);                                                                        % (in memory only; the file is not saved)
for i = 1:size(systems, 1)                      % then with the display settings for print
    blocks = find_system(systems{i, 1}, 'SearchDepth', 1, 'MatchFilter', @Simulink.match.allVariants, 'Type', 'block');
    blocks = blocks(~strcmp(blocks, systems{i, 1}));
    for k = 1:numel(blocks)
        if strcmp(get_param(blocks{k}, 'BlockType'), 'SubSystem')
            try, set_param(blocks{k}, 'ContentPreviewEnabled', 'off'); catch, end
            try, set_param(blocks{k}, 'ShowPortLabels', 'none'); catch, end
        elseif i > 1 && any(strcmp(get_param(blocks{k}, 'BlockType'), {'Inport', 'Outport'}))
            try, set_param(blocks{k}, 'ShowName', 'off'); catch, end
        end
        sizes = containers.Map({'top', 'sensor_communication_active', 'methane_interlock_active'}, {26, 22, 18});
        font = 20; if isKey(sizes, systems{i, 2}), font = sizes(systems{i, 2}); end
        try, set_param(blocks{k}, 'FontSize', font); catch, end
    end
    print(['-s' systems{i, 1}], '-dpdf', fullfile(out, [systems{i, 2} '.pdf']));
    print(['-s' systems{i, 1}], '-dpng', '-r200', fullfile(out, [systems{i, 2} '.png']));
end
info = struct('architecture', 'A2', 'architecture_id', t.architecture_ids{strcmp(t.labels, 'A2')}, 'transfer_file', 'transfer_F0.json', ...
              'sensor_communication', get_param([mdl '/Network/sensor communication'], 'LabelModeActiveChoice'), ...
              'methane_interlock', get_param([mdl '/Protection/methane interlock'], 'LabelModeActiveChoice'), 'diagram_updated', updated, ...
              'pump_rated_flow_m3_s', P.pump.rated_flow_m3_s, 'matlab', version, 'simulated', false);
fid = fopen(fullfile(out, 'diagram_A2.json'), 'w'); fprintf(fid, '%s', jsonencode(info, 'PrettyPrint', true)); fclose(fid);
close_system(mdl, 0);
disp(info);
