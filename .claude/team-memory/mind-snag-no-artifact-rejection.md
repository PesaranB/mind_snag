---
name: mind-snag-no-artifact-rejection
description: "Bare mind_snag->KS4 does no waveform-level artifact/microphonic rejection; KS4 artifact_threshold is off (inf) by default; relies on downstream curation"
type: project
author: bijan
original_date: 2026-08-02
---

Project: mind_snag (Neuropixel spike sorting/curation, /cdz/pesaranlab/agents/bijan/mind_snag).

The bare mind_snag → Kilosort4 path does NO waveform-level artifact rejection for microphonics or large spurious transients:
- KS4 detection thresholds (Th_universal=9, Th_learned=8) set a FLOOR for what counts as a spike, not a CEILING to kill giant artifacts — a large microphonic transient sails past and gets templated as a noise unit.
- KS4 exposes an `artifact_threshold` param, but DEFAULT_SETTINGS = inf (disabled). run_kilosort4.py (_run_ks4_api) passes DEFAULT_SETTINGS verbatim, overriding only n_chan_bin, batch_size, nblocks, Th_universal, Th_learned — so artifact_threshold stays off.
- Only artifact defense on this path is CAR/whitening (KS4-internal or CatGT -gblcar), which suppresses only the COMMON-MODE component of microphonics/EMI shared across channels.
- Everything else relies on downstream curation (auto_curate, compute_isolation, SI quality metrics: L-ratio, ISI, SNR) to discard noise clusters post-sort — a safety net, not preprocessing; a bad transient can still distort templates/drift upstream.

Fix for genuine pre-sort transient rejection = a CatGT pre-stage (see [[catgt-gfix-artifact-rejection]]).
