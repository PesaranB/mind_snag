function auto_curate(cfg, day, rec, tower, np, grouped)
% AUTO_CURATE Automated cluster curation for Kilosort4 output (non-GUI)
%
%   auto_curate(cfg, day, rec, tower, np, grouped)
%
%   Classifies each cluster as isolated or non-isolated using three
%   criteria extracted from the Spike_sorting_GUI_KS4:
%     1. L-Ratio (Mahalanobis-based) vs noise and neighboring clusters
%     2. Temporal consistency: fraction of time frames where all L-Ratios
%        pass must exceed cfg.curation.isolated_t_ratio
%     3. ISI violation rate: refractory period violations relative to
%        expected must be below cfg.curation.isi_violation_rate
%
%   Additionally, clusters with no stimulus-aligned spikes or invalid
%   waveforms (single-element CluWf) are marked as non-isolated.
%
%   Results are saved by setting SortData(1).UnitIso = 1 (isolated) or
%   0 (non-isolated) in each cluster's SortData.mat file.
%
%   Parameters:
%     cfg     - Configuration struct from mind_snag_config
%     day     - Recording date (YYMMDD string)
%     rec     - Recording number(s), string or cell array
%     tower   - Recording setup name
%     np      - Neuropixel probe number (1 or 2)
%     grouped - 0 for individual, 1 for concatenated
%
%   See also: compute_isolation, extract_isolated_units, pipeline_KS4

data_root = cfg.data_root;
output_root = cfg.output_root;
assert(~isempty(data_root), 'mind_snag:config', 'cfg.data_root must be set.');

% Thresholds from config
l_ratio_thresh  = cfg.curation.l_ratio_threshold;
isi_viol_thresh = cfg.curation.isi_violation_rate;
iso_t_ratio     = cfg.curation.isolated_t_ratio;
REFRACTORY_PERIOD = 0.001; % 1 ms

% Path setup
if cfg.ks_version == 4
    KSsaveDir = 'KSsave_KS4';
    ks_suffix = '_KS4';
else
    KSsaveDir = '';
    ks_suffix = '';
end

if grouped
    rec_name   = strjoin(rec, '_');
    nR         = length(rec);
    GROUPEDFLAG = 'Grouped';
else
    if ~iscell(rec), rec = {rec}; end
    rec_name   = rec{1};
    nR         = 1;
    GROUPEDFLAG = 'NotGrouped';
end

% Load KS cluster labels
ks_dir = fullfile(data_root, day, 'spikeglx_data', ...
    ['grouped_recordings.' tower '.' num2str(np)], ...
    ['group' rec_name ks_suffix]);
ks_label_file = fullfile(ks_dir, 'cluster_KSLabel.tsv');
[cids, ~] = readClusterGroupsCSV(ks_label_file);
myClus = cids + 1; % 0-indexed -> 1-indexed

% Process each recording
for iR = 1:nR
    rec_this = rec{iR};

    % Load NPclu
    npclu_file = fullfile(output_root, day, rec_this, ...
        ['rec' rec_this '.' tower '.' num2str(np) '.' GROUPEDFLAG '.NPclu.mat']);
    fprintf('Loading NPclu: %s\n', npclu_file);
    NPclu_data         = load(npclu_file);
    SubClus            = NPclu_data.Clu_info(:,1);
    spiketimes_all     = NPclu_data.NPclu(:,1);
    spikeTemplates_all = NPclu_data.NPclu(:,2);

    % SortData / RasterData base directory
    if grouped
        sort_base = fullfile(output_root, day, rec_this, rec_name, KSsaveDir);
    else
        sort_base = fullfile(output_root, day, rec_this, KSsaveDir);
    end

    n_isolated  = 0;
    n_processed = 0;

    for iUnit = 1:length(myClus)
        myClu = myClus(iUnit);

        % Skip clusters not present in this sub-recording
        if ~ismember(myClu, SubClus)
            continue;
        end

        % Load SortData for this cluster
        sort_file = fullfile(sort_base, ...
            ['rec' rec_this '.' tower '.' num2str(np) '.' ...
             num2str(myClu) '.' GROUPEDFLAG '.SortData.mat']);
        if ~exist(sort_file, 'file')
            warning('mind_snag:io', 'SortData not found: %s', sort_file);
            continue;
        end
        SD = load(sort_file);
        SortData = SD.SortData;
        nFrames  = length(SortData);

        % Pre-load neighboring clusters' SortData (cached per unit)
        OtherIds = SortData(1).OtherClu;
        nOther   = length(OtherIds);
        OtherSD  = cell(1, nOther);
        for iO = 1:nOther
            other_file = fullfile(sort_base, ...
                ['rec' rec_this '.' tower '.' num2str(np) '.' ...
                 num2str(OtherIds(iO)) '.' GROUPEDFLAG '.SortData.mat']);
            if exist(other_file, 'file')
                tmp = load(other_file);
                OtherSD{iO} = tmp.SortData;
            end
        end

        %% Criterion 1 & 2: L-Ratio + temporal consistency
        %  For each time frame, ALL L-Ratios (noise + other clusters)
        %  must be below threshold. Then count passing frames.
        frame_passes = true(1, nFrames);
        for iFrame = 1:nFrames
            pcFeat_unit = SortData(iFrame).Unit;

            % Need enough spikes (rows > features) for Mahalanobis
            if isempty(pcFeat_unit) || size(pcFeat_unit, 1) <= size(pcFeat_unit, 2)
                frame_passes(iFrame) = false;
                continue;
            end

            % L-ratio: unit vs noise
            lr = compute_l_ratio_local(pcFeat_unit, SortData(iFrame).Noise);
            if ~isnan(lr) && lr >= l_ratio_thresh
                frame_passes(iFrame) = false;
                continue;
            end

            % L-ratio: unit vs each neighboring cluster
            for iO = 1:nOther
                if isempty(OtherSD{iO}), continue; end
                osd = OtherSD{iO};
                if length(osd) == 1 && isempty(osd(1).Unit), continue; end
                if iFrame > length(osd), continue; end

                lr = compute_l_ratio_local(pcFeat_unit, osd(iFrame).Unit);
                if ~isnan(lr) && lr >= l_ratio_thresh
                    frame_passes(iFrame) = false;
                    break;
                end
            end
        end

        iso_frame_ratio = sum(frame_passes) / nFrames;
        passes_lratio   = (iso_frame_ratio >= iso_t_ratio);

        %% Criterion 3: ISI violation rate
        passes_isi = true;
        viol_rate  = NaN;
        myspikes   = find(spikeTemplates_all == myClu);
        if ~isempty(myspikes)
            st  = sort(spiketimes_all(myspikes));
            isis = diff(st);
            N   = length(st);
            T   = max(st) - min(st);
            if T > 0 && N > 1
                lambda        = N / T;
                numViol       = sum(isis < REFRACTORY_PERIOD);
                expected_viol = 2 * REFRACTORY_PERIOD * lambda * N;
                viol_rate     = numViol / expected_viol;
                passes_isi    = (viol_rate < isi_viol_thresh);
            end
        end

        %% Criterion 4: Responsiveness + waveform validity
        passes_responsive = true;
        raster_file = fullfile(sort_base, ...
            ['rec' rec_this '.' tower '.' num2str(np) '.' ...
             num2str(myClu) '.' GROUPEDFLAG '.RasterData.mat']);
        if exist(raster_file, 'file')
            RD = load(raster_file);
            [~, Sort_sp] = sortKSSpX_local(RD.RasterData.RT, RD.RasterData.SpikeClu);
            if isempty(Sort_sp) || all(cellfun(@isempty, Sort_sp))
                passes_responsive = false;
            end
        end
        if numel(SortData(1).CluWf) == 1
            passes_responsive = false;
        end

        %% Final decision
        is_isolated = passes_lratio && passes_isi && passes_responsive;
        SortData(1).UnitIso = double(is_isolated);
        save(sort_file, 'SortData', '-v7.3');

        n_processed = n_processed + 1;
        n_isolated  = n_isolated + is_isolated;

        fprintf('  Clu %3d: Iso=%d  LR_pass=%.0f%%  ISI_VR=%.3f  Resp=%d\n', ...
            myClu, is_isolated, iso_frame_ratio * 100, viol_rate, passes_responsive);
    end

    fprintf('Rec %s: %d/%d clusters isolated\n\n', rec_this, n_isolated, n_processed);
end

end


%% ========== Local helper functions ==========

function lr = compute_l_ratio_local(pcFeat_unit, pcFeat_other)
% Mahalanobis-based L-Ratio between unit and other (noise/cluster) spikes.
% Matches the algorithm in Spike_sorting_GUI_KS4 Calculate_L_ratio.
    if isempty(pcFeat_other) || isempty(pcFeat_unit) || ...
            size(pcFeat_unit, 1) <= size(pcFeat_unit, 2)
        lr = NaN;
        return;
    end
    all_spikes      = [pcFeat_unit; pcFeat_other];
    D2              = mahal(all_spikes, pcFeat_unit);
    other_distances = D2(size(pcFeat_unit, 1)+1:end);
    p               = size(pcFeat_unit, 2);
    L_sum           = sum(1 - chi2cdf(other_distances, p)) + eps;
    lr              = L_sum / size(pcFeat_unit, 1);
end


function [sortedRT, sortedSpx] = sortKSSpX_local(RT, spX)
% Sort spike cell arrays by reaction time (ascending).
    if ~isempty(RT)
        [sortedRT, sortRTind] = sort(RT, 'ascend');
        sortedSpx = cell(length(sortRTind), 1);
        for i = 1:length(sortRTind)
            sortedSpx{i} = spX{sortRTind(i)};
        end
    else
        sortedRT  = [];
        sortedSpx = spX;
    end
end
