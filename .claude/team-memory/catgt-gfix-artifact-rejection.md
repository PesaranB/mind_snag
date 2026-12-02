---
name: catgt-gfix-artifact-rejection
description: "CatGT -gfix is the real pre-sort transient-artifact rejecter; mind_snag branch default 0.4,0.1,0.02; too-low amp silently eats real spikes"
type: project
author: bijan
original_date: 2026-08-02
---

Project: mind_snag (catgt-integration branch).

CatGT's `-gfix=amp,slope,noise` is the actual PRE-SORT transient-artifact rejecter — catches microphonics, movement/cable/stim transients, and "excessively large unreasonable spikes" BEFORE Kilosort sees them. Detects large, steep, channel-synchronous excursions and zeroes/flattens those sample windows across the probe.
- amp = amplitude threshold (mV) the transient must exceed
- slope = min steepness (mV/sample) — fires on fast edges, not slow real signal
- noise = local noise floor bounding the detected span

On catgt-integration branch it's CatgtConfig.gfix (default "0.4,0.1,0.02", copied from the geffenlab recipe), wired in mind_snag_py/src/mind_snag/sorting/run_catgt.py:174 (emitted only if c.gfix set).

BINDING CAVEAT: -gfix is silent and symmetric — set amp too LOW and it eats REAL high-amplitude spikes along with artifacts. Verify on a sample window, don't trust blind. Open question: whether Troopa's noise floor makes the geffenlab-copied 0.4,0.1,0.02 appropriate.

Recommended architecture: CatGT pre-stage (-gblcar common-mode + -gfix transients) feeding mind_snag's KS4 — where artifact rejection SHOULD enter the pipeline, not KS4 (see [[mind-snag-no-artifact-rejection]]). CatGT also closes the -tshift phase-shift gap (default-ON) that bare KS4 lacks.
