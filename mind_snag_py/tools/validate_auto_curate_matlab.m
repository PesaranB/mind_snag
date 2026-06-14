root = '/cdz/pesaranlab/agents/bijan/mind_snag';
addpath(genpath(root));
VAL = '/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/ac_val';
cfg = mind_snag_config('data_root', VAL, 'output_root', VAL);
cfg.ks_version = 4;
fprintf('CFG thr: LR=%.2f ISI=%.2f tRatio=%.2f win=%d\n', ...
  cfg.curation.l_ratio_threshold, cfg.curation.isi_violation_rate, ...
  cfg.curation.isolated_t_ratio, cfg.isolation.window_sec);
fprintf('=== compute_isolation ===\n');
compute_isolation(cfg, '251031', '003', 'M1_modularV1.1', 1, 0);
fprintf('=== auto_curate ===\n');
auto_curate(cfg, '251031', '003', 'M1_modularV1.1', 1, 0);
fprintf('=== DONE ===\n');
