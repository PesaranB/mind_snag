classdef Spike_sorting_GUI_KS4_V8 < matlab.apps.AppBase
% SPIKE_SORTING_GUI_KS4_V8 - Spike sorting curation GUI with auto-run support
%
%   Interactive mode (opens GUI window):
%       app = Spike_sorting_GUI_KS4_V8();
%
%   Headless auto-curation (hidden GUI, uses cfg):
%       Spike_sorting_GUI_KS4_V8.autoRun(cfg, day, rec, tower, np, grouped);
%
%   Changes from V7:
%     - Uses cfg-based paths (replaces lab-specific MONKEYDIR eval)
%     - Monkey_Dir field accepts a plain directory path
%     - Recording dropdown scans data directory (no dayrecs dependency)
%     - Static autoRun method for pipeline-driven headless curation
%     - Path construction uses fullfile throughout

    % ==================== UI Components ====================
    properties (Access = public)
        UIFigure                        matlab.ui.Figure
        GridLayout                      matlab.ui.container.GridLayout
        LabelSortingProgressPanel       matlab.ui.container.Panel
        GridLayout5                     matlab.ui.container.GridLayout
        UIAxes_Progress                 matlab.ui.control.UIAxes
        WaveformPTSHPanel               matlab.ui.container.Panel
        GridLayout9                     matlab.ui.container.GridLayout
        UIAxes_PSTH                     matlab.ui.control.UIAxes
        UIAxes_waveform                 matlab.ui.control.UIAxes
        PCVirtualizationPanel           matlab.ui.container.Panel
        GridLayout8                     matlab.ui.container.GridLayout
        PlayButton                      matlab.ui.control.Button
        Lamp                            matlab.ui.control.Lamp
        FrameEditField                  matlab.ui.control.EditField
        FrameEditFieldLabel             matlab.ui.control.Label
        BackwardButton                  matlab.ui.control.Button
        ForwardButton                   matlab.ui.control.Button
        UIAxes_PC3                      matlab.ui.control.UIAxes
        UIAxes_PC2                      matlab.ui.control.UIAxes
        UIAxes_PC1                      matlab.ui.control.UIAxes
        VisualizationConrtolPanel       matlab.ui.container.Panel
        GridLayout14                    matlab.ui.container.GridLayout
        UnsaveAllButton                 matlab.ui.control.Button
        Isolated_t_RatioEditField       matlab.ui.control.NumericEditField
        Isolated_t_RatioEditFieldLabel  matlab.ui.control.Label
        ISI_Violation_RateEditField     matlab.ui.control.NumericEditField
        ISI_Violation_RateEditFieldLabel  matlab.ui.control.Label
        MUADropDown                     matlab.ui.control.DropDown
        MUADropDownLabel                matlab.ui.control.Label
        GoodDropDown                    matlab.ui.control.DropDown
        GoodDropDownLabel               matlab.ui.control.Label
        KilosortoutputListBoxLabel      matlab.ui.control.Label
        Non_IsolatedDropDown            matlab.ui.control.DropDown
        Non_IsolatedDropDownLabel       matlab.ui.control.Label
        IsolatedDropDown                matlab.ui.control.DropDown
        IsolatedDropDownLabel           matlab.ui.control.Label
        LRatioEditField                 matlab.ui.control.NumericEditField
        LRatioEditFieldLabel            matlab.ui.control.Label
        SaveAllButton                   matlab.ui.control.Button
        MUACheckBox                     matlab.ui.control.CheckBox
        GoodCheckBox                    matlab.ui.control.CheckBox
        Non_IsolatedEditField           matlab.ui.control.NumericEditField
        IsolatedEditField               matlab.ui.control.NumericEditField
        MUALabelEditField               matlab.ui.control.NumericEditField
        GoodLabelEditField              matlab.ui.control.NumericEditField
        FilterButton                    matlab.ui.control.Button
        RefreshButton                   matlab.ui.control.Button
        FilteredouputListBoxLabel       matlab.ui.control.Label
        ClusterrelatedInformationPanel  matlab.ui.container.Panel
        GridLayout12                    matlab.ui.container.GridLayout
        ISI_VREditField                 matlab.ui.control.NumericEditField
        ISI_VREditFieldLabel            matlab.ui.control.Label
        DisplayAllButton                matlab.ui.control.StateButton
        Channel_num_EditField           matlab.ui.control.NumericEditField
        L_Ratio_9                       matlab.ui.control.NumericEditField
        L_Ratio_8                       matlab.ui.control.NumericEditField
        L_Ratio_5                       matlab.ui.control.NumericEditField
        L_Ratio_4                       matlab.ui.control.NumericEditField
        L_Ratio_7                       matlab.ui.control.NumericEditField
        L_Ratio_6                       matlab.ui.control.NumericEditField
        L_Ratio_3                       matlab.ui.control.NumericEditField
        L_Ratio_2                       matlab.ui.control.NumericEditField
        EditField_7                     matlab.ui.control.NumericEditField
        L_Ratio_1                       matlab.ui.control.NumericEditField
        ClusterButton_8                 matlab.ui.control.StateButton
        ClusterButton_7                 matlab.ui.control.StateButton
        ClusterButton_6                 matlab.ui.control.StateButton
        ClusterButton_5                 matlab.ui.control.StateButton
        ClusterButton_4                 matlab.ui.control.StateButton
        ClusterButton_3                 matlab.ui.control.StateButton
        ClusterButton_2                 matlab.ui.control.StateButton
        ClusterButton_1                 matlab.ui.control.StateButton
        UnitButton                      matlab.ui.control.StateButton
        NoiseButton                     matlab.ui.control.StateButton
        ChannelEditFieldLabel           matlab.ui.control.Label
        UIAxes_Correlogram              matlab.ui.control.UIAxes
        InputPanel                      matlab.ui.container.Panel
        GridLayout6                     matlab.ui.container.GridLayout
        Monkey_DirEditField             matlab.ui.control.EditField
        Monkey_DirEditFieldLabel        matlab.ui.control.Label
        GroupedrecsTextArea             matlab.ui.control.TextArea
        GroupedrecsTextAreaLabel        matlab.ui.control.Label
        LoadSortButton                  matlab.ui.control.Button
        GroupDropDown                   matlab.ui.control.DropDown
        GroupDropDownLabel              matlab.ui.control.Label
        DayEditField                    matlab.ui.control.EditField
        DayEditFieldLabel               matlab.ui.control.Label
        TotalClustersEditField          matlab.ui.control.NumericEditField
        TotalClustersEditFieldLabel     matlab.ui.control.Label
        CheckedEditField                matlab.ui.control.NumericEditField
        CheckedEditFieldLabel           matlab.ui.control.Label
        TowerDropDown                   matlab.ui.control.DropDown
        TowerDropDownLabel              matlab.ui.control.Label
        RecDropDown                     matlab.ui.control.DropDown
        RecDropDownLabel                matlab.ui.control.Label
        NPDropDown                      matlab.ui.control.DropDown
        NPDropDownLabel                 matlab.ui.control.Label
    end

    % ==================== App Data ====================
    properties (Access = public)
        cfg             % mind_snag config struct (used in auto mode)
        Day
        Monkey_dir
        rec
        NPs
        Towers
        NP
        Tower
        Group_Flag
        Goodclusters
        MUAclusters
        cids
        cgs
        clu
        selected_other_clusters
        unit_LRatios
        count_totals
        count_good
        count_MUA
        All_LRatios
        FrameNumber
        FrameLength
        nOther
        bin_edges
        ACG
        hasDip
        Lratio_UN_Isopercent
        SubClus
        SpikeTimes_Subrec
        grouped_rec_name
        GroupedRecs
        Channums
        Lratio_UOthers_Isopercent
        ViolationRate_Units
        ThisRec_FrameLength
        AllUnit
        AllNoise
        globalPCMax
        AllOther
    end

    % ==================== Path Helper ====================
    methods (Access = public)
        function p = buildSortDataPath(app, rec_this, clu_id)
        % Build SortData file path using current app state
            if app.Group_Flag == "Grouped"
                p = fullfile(app.Monkey_dir, app.Day, rec_this, ...
                    app.grouped_rec_name, 'KSsave_KS4', ...
                    ['rec' rec_this '.' app.Tower '.' num2str(app.NP) '.' ...
                     num2str(clu_id) '.' char(app.Group_Flag) '.SortData.mat']);
            else
                p = fullfile(app.Monkey_dir, app.Day, rec_this, ...
                    'KSsave_KS4', ...
                    ['rec' rec_this '.' app.Tower '.' num2str(app.NP) '.' ...
                     num2str(clu_id) '.' char(app.Group_Flag) '.SortData.mat']);
            end
        end

        function p = buildRasterDataPath(app, rec_this, clu_id)
        % Build RasterData file path using current app state
            if app.Group_Flag == "Grouped"
                p = fullfile(app.Monkey_dir, app.Day, rec_this, ...
                    app.grouped_rec_name, 'KSsave_KS4', ...
                    ['rec' rec_this '.' app.Tower '.' num2str(app.NP) '.' ...
                     num2str(clu_id) '.' char(app.Group_Flag) '.RasterData.mat']);
            else
                p = fullfile(app.Monkey_dir, app.Day, rec_this, ...
                    'KSsave_KS4', ...
                    ['rec' rec_this '.' app.Tower '.' num2str(app.NP) '.' ...
                     num2str(clu_id) '.' char(app.Group_Flag) '.RasterData.mat']);
            end
        end
    end

    % ==================== Core Methods ====================
    methods (Access = public)

        function checked_units_num = Isolated_unit_count(app)
            NumClu = length(app.cgs);
            checked_units_num = 0;
            for iNumClu = 1:NumClu
                thisclu = app.cids(iNumClu) + 1;
                SortDataFile = app.buildSortDataPath(app.rec, thisclu);
                load(SortDataFile);
                if SortData(1).UnitIso == 1
                    checked_units_num = checked_units_num + 1;
                end
            end
        end

        function singleClu_Check_and_Run(app)
            if isempty(app.GoodDropDown.Value) || app.GoodDropDown.Value == " "
                a = 0;
            else
                a = 1; app.clu = app.GoodDropDown.Value;
            end
            if isempty(app.MUADropDown.Value) || app.MUADropDown.Value == " "
                b = 0;
            else
                b = 1; app.clu = app.MUADropDown.Value;
            end
            if isempty(app.IsolatedDropDown.Value) || app.IsolatedDropDown.Value == " "
                c = 0;
            else
                c = 1; app.clu = app.IsolatedDropDown.Value;
            end
            if isempty(app.Non_IsolatedDropDown.Value) || app.Non_IsolatedDropDown.Value == " "
                d = 0;
            else
                d = 1; app.clu = app.Non_IsolatedDropDown.Value;
            end
            if sum([a,b,c,d] == 1) > 1
                uialert(app.UIFigure, 'More than 1 cluster selected', 'Selection Error');
                app.clear_all();
            else
                app.populateclusterinfor();
                app.channel_Id();
                app.NoiseButton.Value = 1;
                app.UnitButton.Value = 1;
                app.display_StaticFeatures();
                [app.AllUnit, app.AllNoise, app.AllOther] = app.getPCs();

                nFrames = app.FrameLength;
                pc1max = zeros(nFrames,1);
                pc2max = zeros(nFrames,1);
                pc3max = zeros(nFrames,1);
                for iFrame = 1:nFrames
                    Unit = app.AllUnit{iFrame};
                    if size(Unit,1) > 3
                        pc1max(iFrame) = max(abs(Unit(:,1)));
                        pc2max(iFrame) = max(abs(Unit(:,2)));
                        pc3max(iFrame) = max(abs(Unit(:,3)));
                    end
                end
                vals = [pc1max; pc2max; pc3max];
                vals = vals(~isnan(vals));
                cut = prctile(vals, 95);
                vals_clean = vals(vals < cut);
                app.globalPCMax = max(vals_clean) + 20;

                app.Display_TemporalChange(app.FrameNumber);
                app.Calculate_Plot_correlogram();
            end
        end

        function display_StaticFeatures(app)
            SortDataFile = app.buildSortDataPath(app.rec, app.clu);
            load(SortDataFile);
            if SortData(1).UnitIso == 1
                app.Lamp.Color = [0 1 0];
            else
                app.Lamp.Color = [0.9 0.9 0.9];
            end
            iFrame = 1;
            Unit = SortData(iFrame).Unit;
            Noise = SortData(iFrame).Noise;
            Other = SortData(iFrame).Other;
            app.nOther = length(Other);
            OtherClusters = SortData(iFrame).OtherClu;

            if isfield(SortData(iFrame),'CluWf')
                Unit_Wf = SortData(iFrame).CluWf;
                Noise_Wf = SortData(iFrame).NoiseWf;
                Other_Wf = SortData(iFrame).OtherCluWf;
            else
                Unit_Wf = []; Noise_Wf = []; Other_Wf = [];
            end

            cla(app.UIAxes_waveform);
            if ~isempty(Unit_Wf)
                if ~isempty(Noise_Wf)
                    line(app.UIAxes_waveform, 1:length(Noise_Wf), Noise_Wf, ...
                        'LineStyle', '-', 'LineWidth', 2, 'Color', app.NoiseButton.FontColor);
                end
                hold(app.UIAxes_waveform, 'on');
                if app.UnitButton.Value
                    if ~isempty(Unit_Wf)
                        line(app.UIAxes_waveform, 1:length(Unit_Wf), Unit_Wf, ...
                            'LineStyle', '-', 'LineWidth', 2, 'Color', app.UnitButton.FontColor);
                    end
                end
            end

            cla(app.UIAxes_PSTH);
            RasterDatafile = app.buildRasterDataPath(app.rec, app.clu);
            if exist(RasterDatafile, 'file')
                RasterData = load(RasterDatafile);
                RasterData = RasterData.RasterData;
            end
            [SortRT, Sort_sp] = app.sortKSSpX(RasterData.RT, RasterData.SpikeClu);
            SpikeCell = Sort_sp;
            bn = [-300 500];
            RasterSize = 6;
            tVal = -300:500;
            [X, Y] = app.getRatsers(SpikeCell, bn);
            if isempty(SpikeCell) || all(cellfun(@isempty, SpikeCell))
                Y = 0;
            end
            [rate, ~] = psth(SpikeCell, bn, 10, 80, [], 0);
            fac = 0;
            newY = Y + fac;
            normRate = rate ./ max(abs(rate), [], 2) * 5;
            newRate = normRate + fac;
            Y_SortRT = (1:length(SpikeCell)) .* 0.08 + fac;
            maxY = max(Y);
            fac = fac + maxY + 0.05;
            BL = [-300 0];
            indexRange = tVal >= BL(1) & tVal < BL(2);
            averageRate = mean(rate(indexRange));
            x_range = [0 450];

            hold(app.UIAxes_PSTH, 'on');
            if app.UnitButton.Value
                if ~(all(cellfun(@isempty, SpikeCell)) || isempty(SpikeCell))
                    text(app.UIAxes_PSTH, x_range(2), (max(newY)+min(newY))/2, ...
                        sprintf('Average Rate: %.2f', averageRate), ...
                        'FontSize', 15, 'BackgroundColor', 'white', 'FontWeight', 'bold');
                    plot(app.UIAxes_PSTH, X, newY, 'color', app.UnitButton.FontColor, ...
                        'Marker', '.', 'MarkerSize', RasterSize, 'linewidth', 2, 'linestyle', 'none');
                    plot(app.UIAxes_PSTH, SortRT, Y_SortRT, 'k^');
                    plot(app.UIAxes_PSTH, [0 0], [0 max(newY)], 'k');
                    plot(app.UIAxes_PSTH, tVal, newRate, 'k', 'linewidth', 2);
                    xlim(app.UIAxes_PSTH, [-350 670]);
                    ylim(app.UIAxes_PSTH, [-5 max(newY)+5]);
                end
            end

            for iOther = 1:min(app.nOther, 8)
                buttonName = sprintf('ClusterButton_%d', iOther);
                button = app.(buttonName);
                if app.DisplayAllButton.Value == 1 || button.Value == 1
                    if ~isempty(Unit_Wf)
                        line(app.UIAxes_waveform, 1:length(Unit_Wf), Other_Wf(iOther,:), ...
                            'LineStyle', '-', 'LineWidth', 2, 'Color', button.FontColor);
                    end
                    OtherClusID = OtherClusters(iOther);
                    OtherRasterDatafile = app.buildRasterDataPath(app.rec, OtherClusID);
                    if exist(OtherRasterDatafile, 'file')
                        OtherRasterData = load(OtherRasterDatafile);
                        OtherRasterData = OtherRasterData.RasterData;
                    end
                    if ~isempty(OtherRasterData.SpikeClu)
                        hold(app.UIAxes_PSTH, 'on');
                        [~, Othersort_sp] = app.sortKSSpX(OtherRasterData.RT, OtherRasterData.SpikeClu);
                        OtherSpikeCell = Othersort_sp;
                        [OtherX, OtherY] = app.getRatsers(OtherSpikeCell, bn);
                        [Otherrate, ~] = psth(OtherSpikeCell, bn, 10, 80, [], 0);
                        if ~(isempty(OtherSpikeCell) || (iscell(OtherSpikeCell) && all(cellfun(@isempty, OtherSpikeCell(:)))))
                            newOtherY = OtherY + fac;
                            normOtherRate = Otherrate ./ max(abs(Otherrate), [], 2) * 5;
                            newOtherRate = normOtherRate + fac;
                            Y_OtherSortRT = (1:length(OtherSpikeCell)) .* 0.08 + fac;
                            maxOtherY = max(OtherY);
                            fac = fac + maxOtherY + 0.05;
                            averageOtherRate = mean(Otherrate(indexRange));
                            text(app.UIAxes_PSTH, x_range(2), (max(newOtherY)+min(newOtherY))/2, ...
                                sprintf('Average Rate: %.2f', averageOtherRate), ...
                                'FontSize', 15, 'BackgroundColor', 'white', 'FontWeight', 'bold');
                            plot(app.UIAxes_PSTH, OtherX, newOtherY, 'color', button.FontColor, ...
                                'Marker', '.', 'MarkerSize', RasterSize, 'linewidth', 2, 'linestyle', 'none');
                            plot(app.UIAxes_PSTH, [0 0], [0 max(newOtherY)], 'k');
                            plot(app.UIAxes_PSTH, tVal, newOtherRate, 'k', 'linewidth', 2);
                            ylim(app.UIAxes_PSTH, [-1 max(newOtherY)+1]);
                        end
                    end
                end
            end
        end

        function [AllUnit, AllNoise, AllOther] = getPCs(app)
            AllUnit = {}; AllNoise = {}; AllOther = {};
            if app.Group_Flag == "Grouped"
                app.FrameLength = 0;
                for irec = 1:length(app.GroupedRecs)
                    thisrec = app.GroupedRecs{irec};
                    SortDataFile = app.buildSortDataPath(thisrec, app.clu);
                    clear SortData
                    SortData = load(SortDataFile);
                    SortData = SortData.SortData;
                    app.FrameLength = app.FrameLength + length(SortData);
                    for iF = 1:length(SortData)
                        AllUnit{end+1} = SortData(iF).Unit;
                        AllNoise{end+1} = SortData(iF).Noise;
                        AllOther{end+1} = SortData(iF).Other;
                    end
                end
                app.nOther = length(SortData(1).OtherClu);
            else
                SortDataFile = app.buildSortDataPath(app.rec, app.clu);
                SortData = load(SortDataFile);
                SortData = SortData.SortData;
                app.FrameLength = length(SortData);
                for iF = 1:length(SortData)
                    AllUnit{end+1} = SortData(iF).Unit;
                    AllNoise{end+1} = SortData(iF).Noise;
                    AllOther{end+1} = SortData(iF).Other;
                end
                app.nOther = length(SortData(1).OtherClu);
            end
        end

        function Display_TemporalChange(app, iFrame)
            globalMax = app.globalPCMax;
            Unit = app.AllUnit{iFrame};
            Noise = app.AllNoise{iFrame};
            Other = app.AllOther{iFrame};
            app.FrameEditField.Value = num2str(iFrame);
            cla(app.UIAxes_PC1); cla(app.UIAxes_PC2); cla(app.UIAxes_PC3);
            NSKIP = 1; Dim1 = 1; Dim2 = 2; Dim3 = 3;

            if size(Noise,1) > 3
                line(app.UIAxes_PC1, Noise(1:NSKIP:end,Dim1), Noise(1:NSKIP:end,Dim2), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.NoiseButton.FontColor);
            end
            hold(app.UIAxes_PC1,'on');
            if app.UnitButton.Value && size(Unit,1) > 3
                line(app.UIAxes_PC1, Unit(1:NSKIP:end,Dim1), Unit(1:NSKIP:end,Dim2), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.UnitButton.FontColor);
            end

            if size(Noise,1) > 3
                line(app.UIAxes_PC2, Noise(1:NSKIP:end,Dim1), Noise(1:NSKIP:end,Dim3), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.NoiseButton.FontColor);
            end
            hold(app.UIAxes_PC2,'on');
            if app.UnitButton.Value && size(Unit,1) > 3
                line(app.UIAxes_PC2, Unit(1:NSKIP:end,Dim1), Unit(1:NSKIP:end,Dim3), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.UnitButton.FontColor);
            end

            if size(Noise,1) > 3
                line(app.UIAxes_PC3, Noise(1:NSKIP:end,Dim2), Noise(1:NSKIP:end,Dim3), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.NoiseButton.FontColor);
            end
            hold(app.UIAxes_PC3,'on');
            if app.UnitButton.Value && size(Unit,1) > 3
                line(app.UIAxes_PC3, Unit(1:NSKIP:end,Dim2), Unit(1:NSKIP:end,Dim3), ...
                    'LineStyle','none','Marker','.','Markersize',10,'Color',app.UnitButton.FontColor);
            end

            for iOther = 1:min(app.nOther, 8)
                buttonName = sprintf('ClusterButton_%d', iOther);
                button = app.(buttonName);
                if app.DisplayAllButton.Value == 1 || button.Value == 1
                    if size(Other{iOther},1) > 3
                        line(app.UIAxes_PC1, Other{iOther}(1:NSKIP:end,Dim1), Other{iOther}(1:NSKIP:end,Dim2), ...
                            'LineStyle','none','Marker','.','Markersize',10,'Color',button.FontColor);
                        line(app.UIAxes_PC2, Other{iOther}(1:NSKIP:end,Dim1), Other{iOther}(1:NSKIP:end,Dim3), ...
                            'LineStyle','none','Marker','.','Markersize',10,'Color',button.FontColor);
                        line(app.UIAxes_PC3, Other{iOther}(1:NSKIP:end,Dim2), Other{iOther}(1:NSKIP:end,Dim3), ...
                            'LineStyle','none','Marker','.','Markersize',10,'Color',button.FontColor);
                    end
                end
            end
            set(app.UIAxes_PC1, 'xlim', [-globalMax globalMax], 'ylim', [-globalMax globalMax]);
            set(app.UIAxes_PC2, 'xlim', [-globalMax globalMax], 'ylim', [-globalMax globalMax]);
            set(app.UIAxes_PC3, 'xlim', [-globalMax globalMax], 'ylim', [-globalMax globalMax]);
            pause(1);
        end

        function populateclusterinfor(app)
            SortDataFile = app.buildSortDataPath(app.rec, app.clu);
            load(SortDataFile);
            AllOtherclus = SortData(1).OtherClu;
            nOtherLocal = length(AllOtherclus);
            for i = 1:min(nOtherLocal, 8)
                buttonName = sprintf('ClusterButton_%d', i);
                app.(buttonName).Text = num2str(AllOtherclus(i));
            end
            for i = min(nOtherLocal+1, 8):8
                app.(sprintf('ClusterButton_%d', i)).Text = '';
            end
            app.populate_Lratio(1, app.clu);
        end

        function channel_Id(app)
            channel_ind = find(app.SubClus == str2num(app.clu));
            clus_channel = app.Channums(channel_ind);
            app.Channel_num_EditField.Value = double(clus_channel);
        end

        function [sortedRT, sortedSpx] = sortKSSpX(~, RT, spX)
            if ~isempty(RT)
                [sortedRT, sortRTind] = sort(RT, 'ascend');
                sortedSpx = cell(length(sortRTind), 1);
                for i = 1:length(sortRTind)
                    sortedSpx{i} = spX{sortRTind(i)};
                end
            else
                sortedRT = [];
                sortedSpx = spX;
            end
        end

        function [X, Y] = getRatsers(~, SpikeCell, bn)
            nTr = length(SpikeCell);
            dT = 0.08;
            Start = bn(1);
            X = []; Y = [];
            for iTr = 1:nTr
                x = SpikeCell{iTr};
                if size(x,1) == 1, x = x'; end
                x = (x + Start)';
                y = ones(1, length(x)) * (iTr * dT);
                X = [X x]; Y = [Y y];
            end
        end

        function clear_all(app)
            if ~isempty(app.GoodDropDown.Items) && ~isempty(app.MUADropDown.Items)
                app.GoodDropDown.Value = ' ';
                app.MUADropDown.Value = ' ';
                if ~isempty(app.IsolatedDropDown.Items)
                    app.IsolatedDropDown.Value = ' ';
                end
                if ~isempty(app.Non_IsolatedDropDown.Items)
                    app.Non_IsolatedDropDown.Value = ' ';
                end
            end
            for iOther = 1:min(app.nOther, 8)
                app.(sprintf('L_Ratio_%d', iOther)).Value = [];
                btn = app.(sprintf('ClusterButton_%d', iOther));
                btn.Value = 0; btn.Text = ' ';
            end
            app.NoiseButton.Value = 0;
            app.UnitButton.Value = 0;
            app.DisplayAllButton.Value = 0;
            uiAxesWithTag = findall(0, 'Tag', 'figure');
            for i = 1:numel(uiAxesWithTag), cla(uiAxesWithTag(i)); end
        end

        function Calculate_L_ratio(app)
            app.All_LRatios = cell(length(app.cids), 1);
            app.Lratio_UN_Isopercent = cell(length(app.cids), 1);
            myClus = app.cids + 1;

            for iUnit = 1:length(myClus)
                myClu = myClus(iUnit);
                if ~ismember(myClu, app.SubClus)
                    app.All_LRatios{iUnit} = NaN;
                    continue;
                end
                SortDataFile = app.buildSortDataPath(app.rec, myClu);
                load(SortDataFile);
                app.ThisRec_FrameLength = length(SortData);
                OtherIds = SortData(1).OtherClu;
                app.nOther = length(OtherIds);
                if app.nOther == 0
                    app.unit_LRatios = cell(1, 1);
                else
                    app.unit_LRatios = cell(app.nOther + 1, 1);
                end

                Uni_Noise_LRatios_All = [];
                for iFrame = 1:app.ThisRec_FrameLength
                    pcFeat_unit = SortData(iFrame).Unit;
                    pcFeat_noise = SortData(iFrame).Noise;
                    if ~isempty(pcFeat_unit) && size(pcFeat_unit, 1) > size(pcFeat_unit, 2)
                        all_spikes = [pcFeat_unit; pcFeat_noise];
                        D2 = mahal(all_spikes, pcFeat_unit);
                        noise_distances = D2(size(pcFeat_unit, 1)+1:end);
                        p = size(pcFeat_unit, 2);
                        L_sum = sum(1 - chi2cdf(noise_distances, p)) + eps;
                        Current_Lratio_Noise = L_sum / size(pcFeat_unit, 1);
                    else
                        Current_Lratio_Noise = NaN;
                    end
                    Uni_Noise_LRatios_All = [Uni_Noise_LRatios_All Current_Lratio_Noise];
                end
                app.unit_LRatios{1} = Uni_Noise_LRatios_All;

                if app.nOther ~= 0
                    for i = 1:app.nOther
                        Uni_Other_LRatios_All = [];
                        OtherClu = OtherIds(i);
                        OtherSortDataFile = app.buildSortDataPath(app.rec, OtherClu);
                        OtherSortData = load(OtherSortDataFile);
                        for iFrame = 1:app.ThisRec_FrameLength
                            if length(OtherSortData.SortData) == 1 && isempty(OtherSortData.SortData.Unit)
                                Current_Lratio_Other = NaN;
                            else
                                pcFeat_unit = SortData(iFrame).Unit;
                                pcFeat_otherClu = OtherSortData.SortData(iFrame).Unit;
                                if ~isempty(pcFeat_unit) && size(pcFeat_unit, 1) > size(pcFeat_unit, 2)
                                    all_spikes = [pcFeat_unit; pcFeat_otherClu];
                                    D2 = mahal(all_spikes, pcFeat_unit);
                                    OtherClu_distances = D2(size(pcFeat_unit, 1)+1:end);
                                    p = size(pcFeat_unit, 2);
                                    L_sum = sum(1 - chi2cdf(OtherClu_distances, p)) + eps;
                                    Current_Lratio_Other = L_sum / size(pcFeat_unit, 1);
                                else
                                    Current_Lratio_Other = NaN;
                                end
                            end
                            Uni_Other_LRatios_All = [Uni_Other_LRatios_All Current_Lratio_Other];
                        end
                        app.unit_LRatios{i+1} = Uni_Other_LRatios_All;
                    end
                end
                app.All_LRatios{iUnit} = app.unit_LRatios;
            end
        end

        function RelabelwithFilterCondition(app)
            if app.GoodCheckBox.Value == 0 && app.MUACheckBox.Value == 0
                uialert(app.UIFigure, 'Please select a label filter first, then click Filter again.', 'Input not enough');
            else
                app.count_total = 0;
                app.count_good = 0;
                app.count_MUA = 0;
                app.IsolatedDropDown.Items = " ";
                app.Non_IsolatedDropDown.Items = " ";
                GoodIso = " "; MUAIso = " ";
                GoodNon_Iso = " "; MUANon_Iso = " ";

                if ~isempty(app.ISI_Violation_RateEditField.Value)
                    app.calculate_ISI_Violations();
                end

                myClus = app.cids + 1;
                for i = 1:length(myClus)
                    myClu = myClus(i);
                    if ~ismember(myClu, app.SubClus), continue; end
                    if isempty(app.ISI_Violation_RateEditField.Value)
                        dipexist = true;
                    else
                        dipexist = app.hasDip{i};
                    end

                    UnitLratios = app.All_LRatios{i};
                    if iscell(UnitLratios)
                        UnitLratios = cellfun(@single, UnitLratios, 'UniformOutput', false);
                        UnitLratiosMatrix = cell2mat(UnitLratios);
                    else
                        UnitLratiosMatrix = single(UnitLratios);
                    end

                    if isempty(app.LRatioEditField.Value)
                        GoodLRatio = true;
                    else
                        Iso_Filter = all((UnitLratiosMatrix < app.LRatioEditField.Value) | isnan(UnitLratiosMatrix), 1);
                        Iso_Framecount = sum(Iso_Filter);
                        Iso_FrameRatio = Iso_Framecount / app.ThisRec_FrameLength;
                        GoodLRatio = (Iso_FrameRatio >= app.Isolated_t_RatioEditField.Value);
                    end

                    if GoodLRatio && dipexist
                        app.count_total = app.count_total + 1;
                        app.IsolatedDropDown.Items = [app.IsolatedDropDown.Items num2str(myClu)];
                    else
                        app.Non_IsolatedDropDown.Items = [app.Non_IsolatedDropDown.Items num2str(myClu)];
                    end

                    if all(ismember(myClu, app.Goodclusters)) && GoodLRatio && dipexist
                        app.count_good = app.count_good + 1;
                        GoodIso = [GoodIso num2str(myClu)];
                    else
                        GoodNon_Iso = [GoodNon_Iso num2str(myClu)];
                    end

                    if all(ismember(myClu, app.MUAclusters)) && GoodLRatio && dipexist
                        app.count_MUA = app.count_MUA + 1;
                        MUAIso = [MUAIso num2str(myClu)];
                    else
                        MUANon_Iso = [MUANon_Iso num2str(myClu)];
                    end
                end

                if app.GoodCheckBox.Value == 1 && app.MUACheckBox.Value == 0
                    app.IsolatedEditField.Value = app.count_good;
                    app.Non_IsolatedEditField.Value = length(app.SubClus) - app.count_good;
                    app.IsolatedDropDown.Items = GoodIso;
                    app.Non_IsolatedDropDown.Items = GoodNon_Iso;
                elseif app.MUACheckBox.Value == 1 && app.GoodCheckBox.Value == 0
                    app.IsolatedEditField.Value = app.count_MUA;
                    app.Non_IsolatedEditField.Value = length(app.SubClus) - app.count_MUA;
                    app.IsolatedDropDown.Items = MUAIso;
                    app.Non_IsolatedDropDown.Items = MUANon_Iso;
                elseif app.MUACheckBox.Value == 1 && app.GoodCheckBox.Value == 1
                    app.IsolatedEditField.Value = app.count_total;
                    app.Non_IsolatedEditField.Value = length(app.SubClus) - app.count_total;
                end
            end
        end

        function Plot_Progress_map(app)
            cla(app.UIAxes_Progress);
            IsoMap = 2 * ones(round(length(app.cgs)/15) + 2, 15);
            for i = 1:length(app.cgs)
                Myclu = app.cids(i) + 1;
                SortDataPath = app.buildSortDataPath(app.rec, Myclu);
                load(SortDataPath);
                if SortData(1).UnitIso == 1
                    IsoMap(i) = 0;
                end
            end
            imagesc(app.UIAxes_Progress, IsoMap);
        end

        function Calculate_Plot_correlogram(app)
            spiketimes = app.SpikeTimes_Subrec(:,1);
            spikeTemplates = app.SpikeTimes_Subrec(:,2);
            myspikes = find(spikeTemplates == str2num(app.clu));
            if ~isempty(myspikes)
                mySpikeCell = spiketimes(myspikes);
                bin_size = 0.001;
                window_size = 0.1;
                time_diff = pdist2(mySpikeCell, mySpikeCell, @minus);
                valid_diffs = time_diff;
                valid_diffs(logical(eye(size(valid_diffs)))) = NaN;
                valid_diffs = valid_diffs(:);
                valid_diffs = valid_diffs(~isnan(valid_diffs) & valid_diffs ~= 0);
                valid_diffs = valid_diffs(abs(valid_diffs) <= window_size / 2);
                app.bin_edges = -window_size/2 : bin_size : window_size/2;
                app.ACG = histcounts(valid_diffs, app.bin_edges);
                binCenters = (app.bin_edges(1:end-1) + app.bin_edges(2:end)) / 2 * 1000;
            end
            bar(app.UIAxes_Correlogram, binCenters, app.ACG, 'histc');
            xlabel(app.UIAxes_Correlogram, 'Time Lag (ms)');
            ylabel(app.UIAxes_Correlogram, 'Spike pair count');
            title(app.UIAxes_Correlogram, 'Autocorrelogram (ACG)');

            sortedSpikeTimes = sort(mySpikeCell);
            isis = diff(sortedSpikeTimes);
            refractory_threshold = 0.001;
            st1 = sort(mySpikeCell(:));
            T = max(st1) - min(st1);
            N = length(sortedSpikeTimes);
            lambda = N / T;
            numViolations = sum(isis < refractory_threshold);
            expected_violations = 2 * refractory_threshold * lambda * N;
            violationRate = numViolations / expected_violations;
            if isnan(violationRate)
                app.ISI_VREditField.Value = [];
            else
                app.ISI_VREditField.Value = violationRate;
            end
        end

        function calculate_ISI_Violations(app)
            myClus = app.cids + 1;
            NPcluDataFile = fullfile(app.Monkey_dir, app.Day, app.rec, ...
                ['rec' app.rec '.' app.Tower '.' num2str(app.NP) '.' char(app.Group_Flag) '.NPclu.mat']);
            load(NPcluDataFile);
            spiketimes = NPclu(:,1);
            spikeTemplates = NPclu(:,2);
            for i = 1:length(app.cids)
                myClu = myClus(i);
                myspikes = find(spikeTemplates == myClu);
                if ~isempty(myspikes)
                    mySpikeCell = spiketimes(myspikes);
                    sortedSpikeTimes = sort(mySpikeCell);
                    isis = diff(sortedSpikeTimes);
                    refractory_threshold = 0.001;
                    st1 = sort(mySpikeCell(:));
                    T = max(st1) - min(st1);
                    N = length(sortedSpikeTimes);
                    lambda = N / T;
                    numViolations = sum(isis < refractory_threshold);
                    expected_violations = 2 * refractory_threshold * lambda * N;
                    violationRate = numViolations / expected_violations;
                    app.ViolationRate_Units{i} = violationRate;
                    app.hasDip{i} = violationRate < app.ISI_Violation_RateEditField.Value;
                else
                    app.hasDip{i} = NaN;
                end
            end
        end

        function populate_Lratio(app, iFrame, clu)
            Clus = app.cids + 1;
            ind = find(Clus == str2double(clu));
            LRatios_Clu = app.All_LRatios{ind};
            nLR = length(LRatios_Clu);
            for i = 1:min(nLR, 8)
                buttonName = sprintf('L_Ratio_%d', i);
                button = app.(buttonName);
                Current_LNRatio = LRatios_Clu{i}(iFrame);
                if isnan(Current_LNRatio)
                    button.Value = [];
                else
                    button.Value = double(round(Current_LNRatio, 4));
                end
            end
            for i = min(nLR+1, 8):8
                app.(sprintf('L_Ratio_%d', i)).Value = [];
            end
        end

    end

    % ==================== Auto-Run (Headless) ====================
    methods (Access = public)

        function autoRunInternal(app, day, recs_input, tower, np, grouped)
        % Run the full curation workflow with the GUI hidden.
        % Called by the static autoRun method.

            % Set up app state from cfg
            app.Monkey_dir = app.cfg.data_root;
            app.Monkey_DirEditField.Value = app.cfg.data_root;
            app.Day = day;
            app.DayEditField.Value = day;
            app.NP = num2str(np);
            app.NPDropDown.Value = num2str(np);
            app.Tower = tower;
            app.TowerDropDown.Value = tower;

            if grouped
                app.Group_Flag = 'Grouped';
                app.GroupDropDown.Value = 'Grouped';
                app.GroupedRecs = recs_input;
                app.GroupedrecsTextArea.Value = recs_input;
            else
                if ~iscell(recs_input), recs_input = {recs_input}; end
                app.Group_Flag = 'NotGrouped';
                app.GroupDropDown.Value = 'NotGrouped';
                app.GroupedRecs = {};
            end

            rec_list = recs_input;
            if ~iscell(rec_list), rec_list = {rec_list}; end

            for iR = 1:length(rec_list)
                app.rec = rec_list{iR};
                app.RecDropDown.Value = app.rec;

                fprintf('--- GUI Auto-Curation: rec %s ---\n', app.rec);

                % LoadSortButtonPushed equivalent
                app.LoadSortButtonPushed();

                % Set thresholds from cfg
                app.LRatioEditField.Value = app.cfg.curation.l_ratio_threshold;
                app.ISI_Violation_RateEditField.Value = app.cfg.curation.isi_violation_rate;
                app.Isolated_t_RatioEditField.Value = app.cfg.curation.isolated_t_ratio;

                % Check both Good and MUA
                app.GoodCheckBox.Value = 1;
                app.MUACheckBox.Value = 1;

                % Filter
                app.RelabelwithFilterCondition();

                % Save
                app.SaveAllButtonPushed();

                fprintf('--- GUI Auto-Curation complete for rec %s ---\n\n', app.rec);
            end
        end

    end

    methods (Static)

        function autoRun(cfg, day, rec, tower, np, grouped)
        % AUTORUN Run curation via the GUI engine with the window hidden.
        %
        %   Spike_sorting_GUI_KS4_V8.autoRun(cfg, day, rec, tower, np, grouped)
        %
        %   Creates the GUI with Visible='off', loads data, computes
        %   L-ratios, applies filter thresholds from cfg, saves results,
        %   then cleans up.

            app = Spike_sorting_GUI_KS4_V8();
            app.UIFigure.Visible = 'off';
            app.cfg = cfg;
            app.autoRunInternal(day, rec, tower, np, grouped);
            delete(app);
        end

    end

    % ==================== Callbacks ====================
    methods (Access = private)

        function startupFcn(app)
            % Add mind_snag to path (no lab-specific paths)
            pkg_root = fileparts(mfilename('fullpath'));
            if exist(fullfile(pkg_root, 'setup.m'), 'file')
                run(fullfile(pkg_root, 'setup.m'));
            end
        end

        function DayEditFieldValueChanged(app, ~)
            if isempty(app.Monkey_DirEditField.Value)
                uialert(app.UIFigure, 'Please input data directory path first!', 'Input Error');
            else
                app.Day = app.DayEditField.Value;
            end
        end

        function RecDropDownOpening(app, ~)
            if isempty(app.DayEditField.Value)
                uialert(app.UIFigure, 'Please input day information!', 'Input Error');
            else
                % Scan for recording directories under data_root/day/
                day_dir = fullfile(app.Monkey_dir, app.Day);
                recs = {};
                if exist(day_dir, 'dir')
                    entries = dir(day_dir);
                    for i = 1:length(entries)
                        if entries(i).isdir && ~startsWith(entries(i).name, '.') ...
                                && ~strcmp(entries(i).name, 'spikeglx_data')
                            % Check if it contains an experiment.mat or NPclu file
                            has_exp = ~isempty(dir(fullfile(day_dir, entries(i).name, 'rec*.experiment.mat')));
                            has_npclu = ~isempty(dir(fullfile(day_dir, entries(i).name, '*.NPclu.mat')));
                            if has_exp || has_npclu
                                recs{end+1} = entries(i).name;
                            end
                        end
                    end
                end
                app.RecDropDown.Items = [' ' recs];
                app.RecDropDown.Value = ' ';
            end
        end

        function GroupDropDownOpening(app, ~)
            app.GroupDropDown.Items = {' ', 'Grouped', 'NotGrouped'};
        end

        function RecDropDownValueChanged(app, ~)
            app.rec = app.RecDropDown.Value;
            % Try to load experiment.mat for Tower and NP info
            exp_files = dir(fullfile(app.Monkey_dir, app.Day, app.rec, 'rec*.experiment.mat'));
            if ~isempty(exp_files)
                exp_data = load(fullfile(exp_files(1).folder, exp_files(1).name));
                experiment = exp_data.experiment;
                if isfield(experiment.hardware, 'microdrive')
                    app.Towers = cell(1, length(experiment.hardware.microdrive));
                    for i = 1:length(app.Towers)
                        app.Towers{i} = experiment.hardware.microdrive(i).name;
                    end
                else
                    app.Towers = {''};
                end
                if isfield(experiment.hardware.microdrive(end), 'used_probes')
                    all_NP = experiment.hardware.microdrive(end).used_probes;
                    app.NPs = cell(1, length(all_NP));
                    for i = 1:length(all_NP)
                        app.NPs{i} = num2str(all_NP(i));
                    end
                else
                    app.NPs = {'1'};
                end
            else
                app.Towers = {''}; app.NPs = {'1'};
            end
        end

        function NPDropDownOpening(app, ~)
            if isempty(app.RecDropDown.Value) || app.RecDropDown.Value == " "
                uialert(app.UIFigure, 'Please enter rec number first!', 'Input Error');
            else
                app.NPDropDown.Items = [' ' app.NPs];
            end
        end

        function TowerDropDownOpening(app, ~)
            if isempty(app.RecDropDown.Value) || app.RecDropDown.Value == " "
                uialert(app.UIFigure, 'Please enter rec number first!', 'Input Error');
            else
                app.TowerDropDown.Items = [' ' app.Towers];
            end
        end

        function LoadSortButtonPushed(app, ~)
            if isfield(app, 'nOther') && ~isempty(app.nOther)
                app.clear_all();
            end
            fprintf('Loading data...\n');
            if app.Group_Flag == "Grouped" && isempty(app.GroupedRecs)
                uialert(app.UIFigure, 'Please enter Grouped recs before loading!', 'Input missing Error');
            else
                tStart = tic;
                if app.Group_Flag == "Grouped"
                    app.grouped_rec_name = strjoin(app.GroupedRecs, '_');
                else
                    app.grouped_rec_name = app.rec;
                end

                KS_label_folder = fullfile(app.Monkey_dir, app.Day, 'spikeglx_data', ...
                    ['grouped_recordings.' app.Tower '.' num2str(app.NP)], ...
                    ['group' app.grouped_rec_name '_KS4'], 'cluster_KSLabel.tsv');
                [app.cids, app.cgs] = readClusterGroupsCSV(KS_label_folder);

                Npfilepath = fullfile(app.Monkey_dir, app.Day, app.rec, ...
                    ['rec' app.rec '.' app.Tower '.' num2str(app.NP) '.' char(app.Group_Flag) '.NPclu.mat']);
                Npfile = load(Npfilepath);
                app.SubClus = Npfile.Clu_info(:,1);
                app.Channums = Npfile.Clu_info(:,2);
                app.TotalClustersEditField.Value = length(app.SubClus);
                app.SpikeTimes_Subrec = Npfile.NPclu;

                app.Goodclusters = app.cids(app.cgs == 2) + 1;
                app.MUAclusters = app.cids(app.cgs == 1) + 1;
                app.Goodclusters = app.Goodclusters(ismember(app.Goodclusters, app.SubClus));
                app.MUAclusters = app.MUAclusters(ismember(app.MUAclusters, app.SubClus));

                app.GoodLabelEditField.Value = length(app.Goodclusters);
                app.MUALabelEditField.Value = length(app.MUAclusters);
                app.GoodDropDown.Items = [' ' cellstr(string(app.Goodclusters))];
                app.MUADropDown.Items = [' ' cellstr(string(app.MUAclusters))];

                app.Plot_Progress_map();
                app.CheckedEditField.Value = app.Isolated_unit_count();
                fprintf('Loading elapsed: %.2f s\n', toc(tStart));

                app.Calculate_L_ratio();
                fprintf('L-ratios calculated\n');
            end
        end

        function NPDropDownValueChanged(app, ~)
            app.NP = app.NPDropDown.Value;
        end

        function TowerDropDownValueChanged(app, ~)
            app.Tower = app.TowerDropDown.Value;
        end

        function GroupDropDownValueChanged(app, ~)
            app.Group_Flag = app.GroupDropDown.Value;
        end

        function RefreshButtonPushed(app, ~)
            app.clear_all();
        end

        function UnitButtonValueChanged(app, ~)
            current_Framenum = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures();
            app.Display_TemporalChange(current_Framenum);
        end

        function PlayButtonPushed(app, ~)
            for i = 1:app.FrameLength
                app.display_StaticFeatures();
                app.Display_TemporalChange(i);
                app.populate_Lratio(i, app.clu);
            end
        end

        function GoodDropDownValueChanged(app, ~)
            app.FrameNumber = 1;
            app.singleClu_Check_and_Run();
        end

        function MUADropDownValueChanged(app, ~)
            app.FrameNumber = 1;
            app.singleClu_Check_and_Run();
        end

        function ClusterButton_1ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_2ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_3ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_4ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_5ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_6ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_7ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function ClusterButton_8ValueChanged(app, ~)
            app.DisplayAllButton.Value = 0;
            f = str2num(app.FrameEditField.Value);
            app.display_StaticFeatures(); app.Display_TemporalChange(f);
        end

        function FilterButtonPushed(app, ~)
            if ~isempty(app.LRatioEditField.Value) && (app.MUACheckBox.Value == 1 || app.GoodCheckBox.Value == 1)
                app.RelabelwithFilterCondition();
            else
                uialert(app.UIFigure, 'Please fill the L-ratio value and select a label filter.', 'Input not enough');
            end
        end

        function GoodCheckBoxValueChanged(~, ~), end
        function MUACheckBoxValueChanged(~, ~), end

        function IsolatedDropDownValueChanged(app, ~)
            app.FrameNumber = 1;
            app.singleClu_Check_and_Run();
        end

        function DisplayAllButtonValueChanged(app, ~)
            app.FrameNumber = 1;
            for iOther = 1:min(app.nOther, 8)
                btn = app.(sprintf('ClusterButton_%d', iOther));
                btn.Value = double(app.DisplayAllButton.Value);
            end
            app.display_StaticFeatures();
            app.Display_TemporalChange(app.FrameNumber);
        end

        function BackwardButtonPushed(app, ~)
            FrameNum = str2double(app.FrameEditField.Value);
            FrameNum = max(FrameNum - 1, 1);
            app.FrameEditField.Value = num2str(FrameNum);
            app.Display_TemporalChange(FrameNum);
            app.populate_Lratio(FrameNum, app.clu);
        end

        function ForwardButtonPushed(app, ~)
            FrameNum = str2double(app.FrameEditField.Value);
            FrameNum = min(FrameNum + 1, app.FrameLength);
            app.FrameEditField.Value = num2str(FrameNum);
            app.Display_TemporalChange(FrameNum);
            app.populate_Lratio(FrameNum, app.clu);
        end

        function SaveAllButtonPushed(app, ~)
            tStart = tic;
            for i = 2:length(app.IsolatedDropDown.Items)
                MyClus = app.IsolatedDropDown.Items{i};
                SortDataFile = app.buildSortDataPath(app.rec, MyClus);
                RasterDatafile = app.buildRasterDataPath(app.rec, MyClus);
                load(SortDataFile);
                load(RasterDatafile);

                [~, Sort_sp] = app.sortKSSpX(RasterData.RT, RasterData.SpikeClu);
                SpikeCell = Sort_sp;
                if isempty(SpikeCell) || all(cellfun(@isempty, SpikeCell)) || numel(SortData(1).CluWf) == 1
                    SortData(1).UnitIso = 0;
                else
                    if ismember(str2double(MyClus), app.SubClus)
                        SortData(1).UnitIso = 1;
                    else
                        SortData(1).UnitIso = 0;
                    end
                end
                save(SortDataFile, 'SortData', '-v7.3');
            end
            fprintf('All isolated units saved (%.2f s)\n', toc(tStart));
            app.Plot_Progress_map();
            app.CheckedEditField.Value = app.Isolated_unit_count();
        end

        function GroupedrecsTextAreaValueChanged(app, ~)
            app.GroupedRecs = app.GroupedrecsTextArea.Value;
        end

        function UnsaveAllButtonPushed(app, ~)
            for i = 2:length(app.IsolatedDropDown.Items)
                MyClus = app.IsolatedDropDown.Items{i};
                SortDataFile = app.buildSortDataPath(app.rec, MyClus);
                load(SortDataFile);
                if ismember(str2double(MyClus), app.SubClus)
                    SortData(1).UnitIso = 0;
                end
                save(SortDataFile, 'SortData', '-v7.3');
            end
            fprintf('All isolated units unsaved\n');
            app.Plot_Progress_map();
            app.CheckedEditField.Value = app.Isolated_unit_count();
        end

        function Non_IsolatedDropDownValueChanged(app, ~)
            app.FrameNumber = 1;
            app.singleClu_Check_and_Run();
        end

        function Monkey_DirEditFieldValueChanged(app, ~)
            % V8: plain directory path (no eval)
            app.Monkey_dir = app.Monkey_DirEditField.Value;
        end

    end

    % ==================== UI Layout ====================
    methods (Access = private)

        function createComponents(app)
            app.UIFigure = uifigure('Visible', 'off');
            app.UIFigure.Position = [100 100 1236 1023];
            app.UIFigure.Name = 'Spike Sorting GUI KS4 V8';

            app.GridLayout = uigridlayout(app.UIFigure);
            app.GridLayout.ColumnWidth = {'1x', '1x', '1x', '1x', '1x', '1x'};
            app.GridLayout.RowHeight = {'1x', '1x', '1x', '1x', '1x', '1x', '1x', 20, '1x', '1x', '1x', '1x', '1x', '1x'};
            app.GridLayout.ColumnSpacing = 6;
            app.GridLayout.RowSpacing = 6;

            % --- Input Panel ---
            app.InputPanel = uipanel(app.GridLayout);
            app.InputPanel.Title = 'Input Panel';
            app.InputPanel.Layout.Row = [1 4]; app.InputPanel.Layout.Column = [1 2];
            app.InputPanel.FontWeight = 'bold'; app.InputPanel.FontSize = 16;

            app.GridLayout6 = uigridlayout(app.InputPanel);
            app.GridLayout6.ColumnWidth = {'fit', 'fit', '1x', 'fit', '1x', '1x'};
            app.GridLayout6.RowHeight = {'1x', '1x', '1x', '1x', '1x'};

            app.Monkey_DirEditFieldLabel = uilabel(app.GridLayout6);
            app.Monkey_DirEditFieldLabel.HorizontalAlignment = 'right';
            app.Monkey_DirEditFieldLabel.FontSize = 18; app.Monkey_DirEditFieldLabel.FontWeight = 'bold';
            app.Monkey_DirEditFieldLabel.Layout.Row = 1; app.Monkey_DirEditFieldLabel.Layout.Column = 1;
            app.Monkey_DirEditFieldLabel.Text = 'Data Dir';

            app.Monkey_DirEditField = uieditfield(app.GridLayout6, 'text');
            app.Monkey_DirEditField.ValueChangedFcn = createCallbackFcn(app, @Monkey_DirEditFieldValueChanged, true);
            app.Monkey_DirEditField.FontSize = 14;
            app.Monkey_DirEditField.Layout.Row = 1; app.Monkey_DirEditField.Layout.Column = [2 3];

            app.DayEditFieldLabel = uilabel(app.GridLayout6);
            app.DayEditFieldLabel.HorizontalAlignment = 'right';
            app.DayEditFieldLabel.FontSize = 18; app.DayEditFieldLabel.FontWeight = 'bold';
            app.DayEditFieldLabel.Layout.Row = 1; app.DayEditFieldLabel.Layout.Column = 4;
            app.DayEditFieldLabel.Text = 'Day';

            app.DayEditField = uieditfield(app.GridLayout6, 'text');
            app.DayEditField.ValueChangedFcn = createCallbackFcn(app, @DayEditFieldValueChanged, true);
            app.DayEditField.FontSize = 14;
            app.DayEditField.Layout.Row = 1; app.DayEditField.Layout.Column = [5 6];

            app.RecDropDownLabel = uilabel(app.GridLayout6);
            app.RecDropDownLabel.HorizontalAlignment = 'right';
            app.RecDropDownLabel.FontSize = 18; app.RecDropDownLabel.FontWeight = 'bold';
            app.RecDropDownLabel.Layout.Row = 2; app.RecDropDownLabel.Layout.Column = 1;
            app.RecDropDownLabel.Text = 'Rec';

            app.RecDropDown = uidropdown(app.GridLayout6);
            app.RecDropDown.Items = {''};
            app.RecDropDown.DropDownOpeningFcn = createCallbackFcn(app, @RecDropDownOpening, true);
            app.RecDropDown.ValueChangedFcn = createCallbackFcn(app, @RecDropDownValueChanged, true);
            app.RecDropDown.FontSize = 14;
            app.RecDropDown.Layout.Row = 2; app.RecDropDown.Layout.Column = [2 3];

            app.NPDropDownLabel = uilabel(app.GridLayout6);
            app.NPDropDownLabel.HorizontalAlignment = 'right';
            app.NPDropDownLabel.FontSize = 18; app.NPDropDownLabel.FontWeight = 'bold';
            app.NPDropDownLabel.Layout.Row = 2; app.NPDropDownLabel.Layout.Column = 4;
            app.NPDropDownLabel.Text = 'NP';

            app.NPDropDown = uidropdown(app.GridLayout6);
            app.NPDropDown.Items = {''};
            app.NPDropDown.DropDownOpeningFcn = createCallbackFcn(app, @NPDropDownOpening, true);
            app.NPDropDown.ValueChangedFcn = createCallbackFcn(app, @NPDropDownValueChanged, true);
            app.NPDropDown.FontSize = 14;
            app.NPDropDown.Layout.Row = 2; app.NPDropDown.Layout.Column = [5 6];

            app.GroupDropDownLabel = uilabel(app.GridLayout6);
            app.GroupDropDownLabel.HorizontalAlignment = 'right';
            app.GroupDropDownLabel.FontSize = 18; app.GroupDropDownLabel.FontWeight = 'bold';
            app.GroupDropDownLabel.Layout.Row = 3; app.GroupDropDownLabel.Layout.Column = 1;
            app.GroupDropDownLabel.Text = 'Group';

            app.GroupDropDown = uidropdown(app.GridLayout6);
            app.GroupDropDown.Items = {''};
            app.GroupDropDown.DropDownOpeningFcn = createCallbackFcn(app, @GroupDropDownOpening, true);
            app.GroupDropDown.ValueChangedFcn = createCallbackFcn(app, @GroupDropDownValueChanged, true);
            app.GroupDropDown.FontSize = 14;
            app.GroupDropDown.Layout.Row = 3; app.GroupDropDown.Layout.Column = [2 3];

            app.TowerDropDownLabel = uilabel(app.GridLayout6);
            app.TowerDropDownLabel.HorizontalAlignment = 'right';
            app.TowerDropDownLabel.FontSize = 18; app.TowerDropDownLabel.FontWeight = 'bold';
            app.TowerDropDownLabel.Layout.Row = 3; app.TowerDropDownLabel.Layout.Column = 4;
            app.TowerDropDownLabel.Text = 'Tower';

            app.TowerDropDown = uidropdown(app.GridLayout6);
            app.TowerDropDown.Items = {''};
            app.TowerDropDown.DropDownOpeningFcn = createCallbackFcn(app, @TowerDropDownOpening, true);
            app.TowerDropDown.ValueChangedFcn = createCallbackFcn(app, @TowerDropDownValueChanged, true);
            app.TowerDropDown.FontSize = 14;
            app.TowerDropDown.Layout.Row = 3; app.TowerDropDown.Layout.Column = [5 6];

            app.GroupedrecsTextAreaLabel = uilabel(app.GridLayout6);
            app.GroupedrecsTextAreaLabel.HorizontalAlignment = 'right';
            app.GroupedrecsTextAreaLabel.FontSize = 18; app.GroupedrecsTextAreaLabel.FontWeight = 'bold';
            app.GroupedrecsTextAreaLabel.Layout.Row = 4; app.GroupedrecsTextAreaLabel.Layout.Column = [1 2];
            app.GroupedrecsTextAreaLabel.Text = 'Grouped recs';

            app.GroupedrecsTextArea = uitextarea(app.GridLayout6);
            app.GroupedrecsTextArea.ValueChangedFcn = createCallbackFcn(app, @GroupedrecsTextAreaValueChanged, true);
            app.GroupedrecsTextArea.Layout.Row = 4; app.GroupedrecsTextArea.Layout.Column = [3 4];

            app.LoadSortButton = uibutton(app.GridLayout6, 'push');
            app.LoadSortButton.ButtonPushedFcn = createCallbackFcn(app, @LoadSortButtonPushed, true);
            app.LoadSortButton.FontSize = 18; app.LoadSortButton.FontWeight = 'bold';
            app.LoadSortButton.Layout.Row = 4; app.LoadSortButton.Layout.Column = [5 6];
            app.LoadSortButton.Text = 'Load Sort';

            app.TotalClustersEditFieldLabel = uilabel(app.GridLayout6);
            app.TotalClustersEditFieldLabel.HorizontalAlignment = 'right';
            app.TotalClustersEditFieldLabel.FontSize = 18; app.TotalClustersEditFieldLabel.FontWeight = 'bold';
            app.TotalClustersEditFieldLabel.Layout.Row = 5; app.TotalClustersEditFieldLabel.Layout.Column = [1 2];
            app.TotalClustersEditFieldLabel.Text = 'Total Clusters';

            app.TotalClustersEditField = uieditfield(app.GridLayout6, 'numeric');
            app.TotalClustersEditField.AllowEmpty = 'on'; app.TotalClustersEditField.FontSize = 18;
            app.TotalClustersEditField.FontWeight = 'bold';
            app.TotalClustersEditField.Layout.Row = 5; app.TotalClustersEditField.Layout.Column = 3;
            app.TotalClustersEditField.Value = [];

            app.CheckedEditFieldLabel = uilabel(app.GridLayout6);
            app.CheckedEditFieldLabel.HorizontalAlignment = 'right';
            app.CheckedEditFieldLabel.FontSize = 18; app.CheckedEditFieldLabel.FontWeight = 'bold';
            app.CheckedEditFieldLabel.Layout.Row = 5; app.CheckedEditFieldLabel.Layout.Column = [4 5];
            app.CheckedEditFieldLabel.Text = 'Checked';

            app.CheckedEditField = uieditfield(app.GridLayout6, 'numeric');
            app.CheckedEditField.AllowEmpty = 'on'; app.CheckedEditField.FontSize = 18;
            app.CheckedEditField.FontWeight = 'bold';
            app.CheckedEditField.Layout.Row = 5; app.CheckedEditField.Layout.Column = 6;
            app.CheckedEditField.Value = [];

            % --- Label & Sorting Progress Panel ---
            app.LabelSortingProgressPanel = uipanel(app.GridLayout);
            app.LabelSortingProgressPanel.Title = 'Label & Sorting Progress Panel';
            app.LabelSortingProgressPanel.Layout.Row = [5 8]; app.LabelSortingProgressPanel.Layout.Column = [1 2];
            app.LabelSortingProgressPanel.FontWeight = 'bold'; app.LabelSortingProgressPanel.FontSize = 16;

            app.GridLayout5 = uigridlayout(app.LabelSortingProgressPanel);
            app.GridLayout5.RowHeight = {'1x', '1x', '1x'};

            app.UIAxes_Progress = uiaxes(app.GridLayout5);
            app.UIAxes_Progress.FontWeight = 'bold'; app.UIAxes_Progress.FontSize = 14;
            app.UIAxes_Progress.Layout.Row = [1 3]; app.UIAxes_Progress.Layout.Column = [1 2];
            app.UIAxes_Progress.Tag = 'figure';

            % --- Waveform & PSTH Panel ---
            app.WaveformPTSHPanel = uipanel(app.GridLayout);
            app.WaveformPTSHPanel.Title = 'Waveform & PSTH';
            app.WaveformPTSHPanel.Layout.Row = [1 8]; app.WaveformPTSHPanel.Layout.Column = [3 4];
            app.WaveformPTSHPanel.FontWeight = 'bold'; app.WaveformPTSHPanel.FontSize = 16;

            app.GridLayout9 = uigridlayout(app.WaveformPTSHPanel);
            app.GridLayout9.RowHeight = {'1x', '1x', '1x', '1x', '1x', '1x'};

            app.UIAxes_waveform = uiaxes(app.GridLayout9);
            title(app.UIAxes_waveform, 'Waveform');
            app.UIAxes_waveform.FontWeight = 'bold'; app.UIAxes_waveform.FontSize = 14;
            app.UIAxes_waveform.Layout.Row = [1 3]; app.UIAxes_waveform.Layout.Column = [1 2];
            app.UIAxes_waveform.Tag = 'figure';

            app.UIAxes_PSTH = uiaxes(app.GridLayout9);
            title(app.UIAxes_PSTH, 'PSTH');
            app.UIAxes_PSTH.FontWeight = 'bold'; app.UIAxes_PSTH.FontSize = 14;
            app.UIAxes_PSTH.Layout.Row = [4 6]; app.UIAxes_PSTH.Layout.Column = [1 2];
            app.UIAxes_PSTH.Tag = 'figure';

            % --- Visualization Control Panel ---
            app.VisualizationConrtolPanel = uipanel(app.GridLayout);
            app.VisualizationConrtolPanel.Title = 'Visualization Control Panel';
            app.VisualizationConrtolPanel.Layout.Row = [9 14]; app.VisualizationConrtolPanel.Layout.Column = [1 4];
            app.VisualizationConrtolPanel.FontWeight = 'bold'; app.VisualizationConrtolPanel.FontSize = 16;

            app.GridLayout14 = uigridlayout(app.VisualizationConrtolPanel);
            app.GridLayout14.ColumnWidth = {78, 88, 78, 82, '1x'};
            app.GridLayout14.RowHeight = {'100x','100x','100x','100x','100x','fit','100x','100x','100x'};

            % Cluster related Information Panel (right side)
            app.ClusterrelatedInformationPanel = uipanel(app.GridLayout14);
            app.ClusterrelatedInformationPanel.Title = 'Cluster related Information';
            app.ClusterrelatedInformationPanel.Layout.Row = [1 9]; app.ClusterrelatedInformationPanel.Layout.Column = 5;
            app.ClusterrelatedInformationPanel.FontWeight = 'bold'; app.ClusterrelatedInformationPanel.FontSize = 16;

            app.GridLayout12 = uigridlayout(app.ClusterrelatedInformationPanel);
            app.GridLayout12.ColumnWidth = {'fit', 'fit', '1x'};
            app.GridLayout12.RowHeight = repmat({'1x'}, 1, 12);
            app.GridLayout12.ColumnSpacing = 3; app.GridLayout12.RowSpacing = 3;

            app.UIAxes_Correlogram = uiaxes(app.GridLayout12);
            title(app.UIAxes_Correlogram, 'Correlogram');
            app.UIAxes_Correlogram.FontWeight = 'bold'; app.UIAxes_Correlogram.FontSize = 14;
            app.UIAxes_Correlogram.Layout.Row = [1 11]; app.UIAxes_Correlogram.Layout.Column = 3;
            app.UIAxes_Correlogram.Tag = 'figure';

            app.ChannelEditFieldLabel = uilabel(app.GridLayout12);
            app.ChannelEditFieldLabel.FontSize = 18; app.ChannelEditFieldLabel.FontWeight = 'bold';
            app.ChannelEditFieldLabel.Layout.Row = 1; app.ChannelEditFieldLabel.Layout.Column = 1;
            app.ChannelEditFieldLabel.Text = 'Channel:';

            app.Channel_num_EditField = uieditfield(app.GridLayout12, 'numeric');
            app.Channel_num_EditField.AllowEmpty = 'on';
            app.Channel_num_EditField.Layout.Row = 1; app.Channel_num_EditField.Layout.Column = 2;
            app.Channel_num_EditField.Value = [];

            app.NoiseButton = uibutton(app.GridLayout12, 'state');
            app.NoiseButton.Text = 'Noise'; app.NoiseButton.FontSize = 14; app.NoiseButton.FontWeight = 'bold';
            app.NoiseButton.Layout.Row = 2; app.NoiseButton.Layout.Column = 1;

            app.UnitButton = uibutton(app.GridLayout12, 'state');
            app.UnitButton.ValueChangedFcn = createCallbackFcn(app, @UnitButtonValueChanged, true);
            app.UnitButton.Text = 'Unit'; app.UnitButton.FontSize = 14; app.UnitButton.FontWeight = 'bold';
            app.UnitButton.FontColor = [0 0 1];
            app.UnitButton.Layout.Row = 3; app.UnitButton.Layout.Column = 1;

            clusterColors = {[0.1059 0.6196 0.1059],[0.9294 0.149 0.149],[0.0667 0.6784 0.6196],...
                [0.4235 0.0235 0.8196],[1 0.5765 0.0196],[0.9098 0.0471 0.7647],...
                [0.6706 0.5176 0.0118],[0.5294 0.3882 0.3882]};
            for k = 1:8
                bname = sprintf('ClusterButton_%d', k);
                app.(bname) = uibutton(app.GridLayout12, 'state');
                app.(bname).ValueChangedFcn = createCallbackFcn(app, str2func(['@(a,e)' bname 'ValueChanged(a,e)']), true);
                app.(bname).Text = 'Cluster'; app.(bname).FontSize = 14; app.(bname).FontWeight = 'bold';
                app.(bname).FontColor = clusterColors{k};
                app.(bname).Layout.Row = 3 + k; app.(bname).Layout.Column = 1;
            end

            app.L_Ratio_1 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_1.AllowEmpty='on'; app.L_Ratio_1.Layout.Row=2; app.L_Ratio_1.Layout.Column=2; app.L_Ratio_1.Value=[];
            app.EditField_7 = uieditfield(app.GridLayout12,'numeric'); app.EditField_7.AllowEmpty='on'; app.EditField_7.Layout.Row=3; app.EditField_7.Layout.Column=2; app.EditField_7.Value=[];
            app.L_Ratio_2 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_2.AllowEmpty='on'; app.L_Ratio_2.Layout.Row=4; app.L_Ratio_2.Layout.Column=2; app.L_Ratio_2.Value=[];
            app.L_Ratio_3 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_3.AllowEmpty='on'; app.L_Ratio_3.Layout.Row=5; app.L_Ratio_3.Layout.Column=2; app.L_Ratio_3.Value=[];
            app.L_Ratio_4 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_4.AllowEmpty='on'; app.L_Ratio_4.Layout.Row=6; app.L_Ratio_4.Layout.Column=2; app.L_Ratio_4.Value=[];
            app.L_Ratio_5 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_5.AllowEmpty='on'; app.L_Ratio_5.Layout.Row=7; app.L_Ratio_5.Layout.Column=2; app.L_Ratio_5.Value=[];
            app.L_Ratio_6 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_6.AllowEmpty='on'; app.L_Ratio_6.Layout.Row=8; app.L_Ratio_6.Layout.Column=2; app.L_Ratio_6.Value=[];
            app.L_Ratio_7 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_7.AllowEmpty='on'; app.L_Ratio_7.Layout.Row=9; app.L_Ratio_7.Layout.Column=2; app.L_Ratio_7.Value=[];
            app.L_Ratio_8 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_8.AllowEmpty='on'; app.L_Ratio_8.Layout.Row=10; app.L_Ratio_8.Layout.Column=2; app.L_Ratio_8.Value=[];
            app.L_Ratio_9 = uieditfield(app.GridLayout12,'numeric'); app.L_Ratio_9.AllowEmpty='on'; app.L_Ratio_9.Layout.Row=11; app.L_Ratio_9.Layout.Column=2; app.L_Ratio_9.Value=[];

            app.DisplayAllButton = uibutton(app.GridLayout12, 'state');
            app.DisplayAllButton.ValueChangedFcn = createCallbackFcn(app, @DisplayAllButtonValueChanged, true);
            app.DisplayAllButton.Text = 'Display all'; app.DisplayAllButton.FontSize = 18; app.DisplayAllButton.FontWeight = 'bold';
            app.DisplayAllButton.Layout.Row = 12; app.DisplayAllButton.Layout.Column = 1;

            app.ISI_VREditFieldLabel = uilabel(app.GridLayout12);
            app.ISI_VREditFieldLabel.HorizontalAlignment = 'right'; app.ISI_VREditFieldLabel.FontSize = 18;
            app.ISI_VREditFieldLabel.FontWeight = 'bold';
            app.ISI_VREditFieldLabel.Layout.Row = 12; app.ISI_VREditFieldLabel.Layout.Column = 2;
            app.ISI_VREditFieldLabel.Text = 'ISI_VR';

            app.ISI_VREditField = uieditfield(app.GridLayout12, 'numeric');
            app.ISI_VREditField.AllowEmpty = 'on';
            app.ISI_VREditField.Layout.Row = 12; app.ISI_VREditField.Layout.Column = 3;
            app.ISI_VREditField.Value = [];

            % --- Visualization Control Panel (left side) ---
            app.KilosortoutputListBoxLabel = uilabel(app.GridLayout14);
            app.KilosortoutputListBoxLabel.HorizontalAlignment = 'center';
            app.KilosortoutputListBoxLabel.FontSize = 18; app.KilosortoutputListBoxLabel.FontWeight = 'bold';
            app.KilosortoutputListBoxLabel.Layout.Row = 1; app.KilosortoutputListBoxLabel.Layout.Column = 1;
            app.KilosortoutputListBoxLabel.Text = 'Original';

            app.GoodDropDownLabel = uilabel(app.GridLayout14);
            app.GoodDropDownLabel.BackgroundColor = [1 1 0]; app.GoodDropDownLabel.HorizontalAlignment = 'right';
            app.GoodDropDownLabel.FontSize = 14; app.GoodDropDownLabel.FontWeight = 'bold';
            app.GoodDropDownLabel.Layout.Row = 1; app.GoodDropDownLabel.Layout.Column = 2;
            app.GoodDropDownLabel.Text = 'Good';

            app.GoodDropDown = uidropdown(app.GridLayout14);
            app.GoodDropDown.Items = {};
            app.GoodDropDown.ValueChangedFcn = createCallbackFcn(app, @GoodDropDownValueChanged, true);
            app.GoodDropDown.FontSize = 14; app.GoodDropDown.FontWeight = 'bold';
            app.GoodDropDown.Layout.Row = 1; app.GoodDropDown.Layout.Column = 3;

            app.GoodLabelEditField = uieditfield(app.GridLayout14, 'numeric');
            app.GoodLabelEditField.AllowEmpty = 'on'; app.GoodLabelEditField.FontSize = 14; app.GoodLabelEditField.FontWeight = 'bold';
            app.GoodLabelEditField.Layout.Row = 1; app.GoodLabelEditField.Layout.Column = 4; app.GoodLabelEditField.Value = [];

            app.MUADropDownLabel = uilabel(app.GridLayout14);
            app.MUADropDownLabel.BackgroundColor = [0 1 1]; app.MUADropDownLabel.HorizontalAlignment = 'right';
            app.MUADropDownLabel.FontSize = 14; app.MUADropDownLabel.FontWeight = 'bold';
            app.MUADropDownLabel.Layout.Row = 2; app.MUADropDownLabel.Layout.Column = 2;
            app.MUADropDownLabel.Text = 'MUA';

            app.MUADropDown = uidropdown(app.GridLayout14);
            app.MUADropDown.Items = {};
            app.MUADropDown.ValueChangedFcn = createCallbackFcn(app, @MUADropDownValueChanged, true);
            app.MUADropDown.FontSize = 14; app.MUADropDown.FontWeight = 'bold';
            app.MUADropDown.Layout.Row = 2; app.MUADropDown.Layout.Column = 3;

            app.MUALabelEditField = uieditfield(app.GridLayout14, 'numeric');
            app.MUALabelEditField.AllowEmpty = 'on'; app.MUALabelEditField.FontSize = 14; app.MUALabelEditField.FontWeight = 'bold';
            app.MUALabelEditField.Layout.Row = 2; app.MUALabelEditField.Layout.Column = 4; app.MUALabelEditField.Value = [];

            app.LRatioEditFieldLabel = uilabel(app.GridLayout14);
            app.LRatioEditFieldLabel.HorizontalAlignment = 'right'; app.LRatioEditFieldLabel.FontSize = 18;
            app.LRatioEditFieldLabel.FontWeight = 'bold';
            app.LRatioEditFieldLabel.Layout.Row = 3; app.LRatioEditFieldLabel.Layout.Column = [1 2];
            app.LRatioEditFieldLabel.Text = 'L-Ratio';

            app.LRatioEditField = uieditfield(app.GridLayout14, 'numeric');
            app.LRatioEditField.AllowEmpty = 'on'; app.LRatioEditField.FontSize = 18; app.LRatioEditField.FontWeight = 'bold';
            app.LRatioEditField.Layout.Row = 3; app.LRatioEditField.Layout.Column = 4; app.LRatioEditField.Value = [];

            app.ISI_Violation_RateEditFieldLabel = uilabel(app.GridLayout14);
            app.ISI_Violation_RateEditFieldLabel.HorizontalAlignment = 'right'; app.ISI_Violation_RateEditFieldLabel.FontSize = 18;
            app.ISI_Violation_RateEditFieldLabel.FontWeight = 'bold';
            app.ISI_Violation_RateEditFieldLabel.Layout.Row = 4; app.ISI_Violation_RateEditFieldLabel.Layout.Column = [1 2];
            app.ISI_Violation_RateEditFieldLabel.Text = 'ISI_Violation_Rate';

            app.ISI_Violation_RateEditField = uieditfield(app.GridLayout14, 'numeric');
            app.ISI_Violation_RateEditField.AllowEmpty = 'on'; app.ISI_Violation_RateEditField.FontSize = 18;
            app.ISI_Violation_RateEditField.FontWeight = 'bold';
            app.ISI_Violation_RateEditField.Layout.Row = 4; app.ISI_Violation_RateEditField.Layout.Column = 4; app.ISI_Violation_RateEditField.Value = [];

            app.Isolated_t_RatioEditFieldLabel = uilabel(app.GridLayout14);
            app.Isolated_t_RatioEditFieldLabel.HorizontalAlignment = 'right'; app.Isolated_t_RatioEditFieldLabel.FontSize = 18;
            app.Isolated_t_RatioEditFieldLabel.FontWeight = 'bold';
            app.Isolated_t_RatioEditFieldLabel.Layout.Row = 5; app.Isolated_t_RatioEditFieldLabel.Layout.Column = [1 2];
            app.Isolated_t_RatioEditFieldLabel.Text = 'Isolated_t_Ratio';

            app.Isolated_t_RatioEditField = uieditfield(app.GridLayout14, 'numeric');
            app.Isolated_t_RatioEditField.AllowEmpty = 'on'; app.Isolated_t_RatioEditField.FontSize = 18;
            app.Isolated_t_RatioEditField.FontWeight = 'bold';
            app.Isolated_t_RatioEditField.Layout.Row = 5; app.Isolated_t_RatioEditField.Layout.Column = 4; app.Isolated_t_RatioEditField.Value = [];

            app.GoodCheckBox = uicheckbox(app.GridLayout14);
            app.GoodCheckBox.ValueChangedFcn = createCallbackFcn(app, @GoodCheckBoxValueChanged, true);
            app.GoodCheckBox.Text = 'Good'; app.GoodCheckBox.FontSize = 18; app.GoodCheckBox.FontWeight = 'bold';
            app.GoodCheckBox.Layout.Row = 6; app.GoodCheckBox.Layout.Column = 1;

            app.MUACheckBox = uicheckbox(app.GridLayout14);
            app.MUACheckBox.ValueChangedFcn = createCallbackFcn(app, @MUACheckBoxValueChanged, true);
            app.MUACheckBox.Text = 'MUA'; app.MUACheckBox.FontSize = 18; app.MUACheckBox.FontWeight = 'bold';
            app.MUACheckBox.Layout.Row = 6; app.MUACheckBox.Layout.Column = 4;

            app.FilteredouputListBoxLabel = uilabel(app.GridLayout14);
            app.FilteredouputListBoxLabel.HorizontalAlignment = 'center'; app.FilteredouputListBoxLabel.FontSize = 18;
            app.FilteredouputListBoxLabel.FontWeight = 'bold';
            app.FilteredouputListBoxLabel.Layout.Row = 7; app.FilteredouputListBoxLabel.Layout.Column = 1;
            app.FilteredouputListBoxLabel.Text = 'Filtered';

            app.IsolatedDropDownLabel = uilabel(app.GridLayout14);
            app.IsolatedDropDownLabel.BackgroundColor = [0.3922 0.8314 0.0745];
            app.IsolatedDropDownLabel.HorizontalAlignment = 'right'; app.IsolatedDropDownLabel.FontSize = 14;
            app.IsolatedDropDownLabel.FontWeight = 'bold';
            app.IsolatedDropDownLabel.Layout.Row = 7; app.IsolatedDropDownLabel.Layout.Column = 2;
            app.IsolatedDropDownLabel.Text = 'Isolated';

            app.IsolatedDropDown = uidropdown(app.GridLayout14);
            app.IsolatedDropDown.Items = {};
            app.IsolatedDropDown.ValueChangedFcn = createCallbackFcn(app, @IsolatedDropDownValueChanged, true);
            app.IsolatedDropDown.FontSize = 14;
            app.IsolatedDropDown.Layout.Row = 7; app.IsolatedDropDown.Layout.Column = 3;

            app.IsolatedEditField = uieditfield(app.GridLayout14, 'numeric');
            app.IsolatedEditField.AllowEmpty = 'on'; app.IsolatedEditField.FontSize = 14; app.IsolatedEditField.FontWeight = 'bold';
            app.IsolatedEditField.Layout.Row = 7; app.IsolatedEditField.Layout.Column = 4; app.IsolatedEditField.Value = [];

            app.Non_IsolatedDropDownLabel = uilabel(app.GridLayout14);
            app.Non_IsolatedDropDownLabel.BackgroundColor = [1 0.5294 0.7176];
            app.Non_IsolatedDropDownLabel.HorizontalAlignment = 'right'; app.Non_IsolatedDropDownLabel.FontSize = 14;
            app.Non_IsolatedDropDownLabel.FontWeight = 'bold';
            app.Non_IsolatedDropDownLabel.Layout.Row = 8; app.Non_IsolatedDropDownLabel.Layout.Column = 2;
            app.Non_IsolatedDropDownLabel.Text = 'Non_Isolated';

            app.Non_IsolatedDropDown = uidropdown(app.GridLayout14);
            app.Non_IsolatedDropDown.Items = {};
            app.Non_IsolatedDropDown.ValueChangedFcn = createCallbackFcn(app, @Non_IsolatedDropDownValueChanged, true);
            app.Non_IsolatedDropDown.Layout.Row = 8; app.Non_IsolatedDropDown.Layout.Column = 3;

            app.Non_IsolatedEditField = uieditfield(app.GridLayout14, 'numeric');
            app.Non_IsolatedEditField.AllowEmpty = 'on'; app.Non_IsolatedEditField.FontSize = 14; app.Non_IsolatedEditField.FontWeight = 'bold';
            app.Non_IsolatedEditField.Layout.Row = 8; app.Non_IsolatedEditField.Layout.Column = 4; app.Non_IsolatedEditField.Value = [];

            app.RefreshButton = uibutton(app.GridLayout14, 'push');
            app.RefreshButton.ButtonPushedFcn = createCallbackFcn(app, @RefreshButtonPushed, true);
            app.RefreshButton.FontSize = 14; app.RefreshButton.FontWeight = 'bold';
            app.RefreshButton.Layout.Row = 9; app.RefreshButton.Layout.Column = 1;
            app.RefreshButton.Text = 'Refresh';

            app.FilterButton = uibutton(app.GridLayout14, 'push');
            app.FilterButton.ButtonPushedFcn = createCallbackFcn(app, @FilterButtonPushed, true);
            app.FilterButton.FontSize = 14; app.FilterButton.FontWeight = 'bold';
            app.FilterButton.Layout.Row = 9; app.FilterButton.Layout.Column = 2;
            app.FilterButton.Text = 'Filter';

            app.SaveAllButton = uibutton(app.GridLayout14, 'push');
            app.SaveAllButton.ButtonPushedFcn = createCallbackFcn(app, @SaveAllButtonPushed, true);
            app.SaveAllButton.FontSize = 14; app.SaveAllButton.FontWeight = 'bold';
            app.SaveAllButton.Layout.Row = 9; app.SaveAllButton.Layout.Column = 3;
            app.SaveAllButton.Text = 'Save All';

            app.UnsaveAllButton = uibutton(app.GridLayout14, 'push');
            app.UnsaveAllButton.ButtonPushedFcn = createCallbackFcn(app, @UnsaveAllButtonPushed, true);
            app.UnsaveAllButton.FontSize = 14; app.UnsaveAllButton.FontWeight = 'bold';
            app.UnsaveAllButton.Layout.Row = 9; app.UnsaveAllButton.Layout.Column = 4;
            app.UnsaveAllButton.Text = 'Unsave All';

            % --- PC Visualization Panel ---
            app.PCVirtualizationPanel = uipanel(app.GridLayout);
            app.PCVirtualizationPanel.Title = 'PC Visualization';
            app.PCVirtualizationPanel.Layout.Row = [1 12]; app.PCVirtualizationPanel.Layout.Column = [5 6];
            app.PCVirtualizationPanel.FontWeight = 'bold'; app.PCVirtualizationPanel.FontSize = 16;

            app.GridLayout8 = uigridlayout(app.PCVirtualizationPanel);
            app.GridLayout8.ColumnWidth = {25, '1x', '1x', '1x', 25};
            app.GridLayout8.RowHeight = {'1x','1x','1x','1x','1x','1x','1x','1x','1x', 30, 30};

            app.UIAxes_PC1 = uiaxes(app.GridLayout8);
            xlabel(app.UIAxes_PC1,'PC1'); ylabel(app.UIAxes_PC1,'PC2');
            app.UIAxes_PC1.FontWeight = 'bold'; app.UIAxes_PC1.FontSize = 14;
            app.UIAxes_PC1.Layout.Row = [1 3]; app.UIAxes_PC1.Layout.Column = [1 5];
            app.UIAxes_PC1.Tag = 'figure';

            app.UIAxes_PC2 = uiaxes(app.GridLayout8);
            xlabel(app.UIAxes_PC2,'PC1'); ylabel(app.UIAxes_PC2,'PC3');
            app.UIAxes_PC2.FontWeight = 'bold'; app.UIAxes_PC2.FontSize = 14;
            app.UIAxes_PC2.Layout.Row = [4 6]; app.UIAxes_PC2.Layout.Column = [1 5];
            app.UIAxes_PC2.Tag = 'figure';

            app.UIAxes_PC3 = uiaxes(app.GridLayout8);
            xlabel(app.UIAxes_PC3,'PC2'); ylabel(app.UIAxes_PC3,'PC3');
            app.UIAxes_PC3.FontWeight = 'bold'; app.UIAxes_PC3.FontSize = 14;
            app.UIAxes_PC3.Layout.Row = [7 9]; app.UIAxes_PC3.Layout.Column = [1 5];
            app.UIAxes_PC3.Tag = 'figure';

            app.FrameEditFieldLabel = uilabel(app.GridLayout8);
            app.FrameEditFieldLabel.HorizontalAlignment = 'right'; app.FrameEditFieldLabel.FontSize = 18;
            app.FrameEditFieldLabel.FontWeight = 'bold';
            app.FrameEditFieldLabel.Layout.Row = 10; app.FrameEditFieldLabel.Layout.Column = [1 2];
            app.FrameEditFieldLabel.Text = 'Frame #';

            app.FrameEditField = uieditfield(app.GridLayout8, 'text');
            app.FrameEditField.HorizontalAlignment = 'center'; app.FrameEditField.FontSize = 18;
            app.FrameEditField.Layout.Row = 10; app.FrameEditField.Layout.Column = [3 4];

            app.Lamp = uilamp(app.GridLayout8);
            app.Lamp.Layout.Row = 10; app.Lamp.Layout.Column = 5;
            app.Lamp.Color = [0.902 0.902 0.902];

            app.BackwardButton = uibutton(app.GridLayout8, 'push');
            app.BackwardButton.ButtonPushedFcn = createCallbackFcn(app, @BackwardButtonPushed, true);
            app.BackwardButton.FontSize = 18; app.BackwardButton.FontWeight = 'bold';
            app.BackwardButton.Layout.Row = 11; app.BackwardButton.Layout.Column = [1 2];
            app.BackwardButton.Text = 'Backward';

            app.PlayButton = uibutton(app.GridLayout8, 'push');
            app.PlayButton.ButtonPushedFcn = createCallbackFcn(app, @PlayButtonPushed, true);
            app.PlayButton.FontSize = 18; app.PlayButton.FontWeight = 'bold';
            app.PlayButton.Layout.Row = 11; app.PlayButton.Layout.Column = 3;
            app.PlayButton.Text = 'Play';

            app.ForwardButton = uibutton(app.GridLayout8, 'push');
            app.ForwardButton.ButtonPushedFcn = createCallbackFcn(app, @ForwardButtonPushed, true);
            app.ForwardButton.FontSize = 18; app.ForwardButton.FontWeight = 'bold';
            app.ForwardButton.Layout.Row = 11; app.ForwardButton.Layout.Column = [4 5];
            app.ForwardButton.Text = 'Forward';

            % Show figure
            app.UIFigure.Visible = 'on';
        end
    end

    % ==================== Constructor & Destructor ====================
    methods (Access = public)

        function app = Spike_sorting_GUI_KS4_V8
            createComponents(app);
            registerApp(app, app.UIFigure);
            runStartupFcn(app, @startupFcn);
            if nargout == 0
                clear app
            end
        end

        function delete(app)
            delete(app.UIFigure);
        end
    end
end
