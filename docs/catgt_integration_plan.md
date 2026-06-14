# CatGT-based mind_snag — implementation & validation plan

**Status:** plan only (no code changed, nothing run). Authored 2026-06-13.
**Goal:** insert CatGT as a pre-sort stage feeding mind_snag's KS4, closing the two gaps vs the
current pipeline — **inter-sample phase-shift (`-tshift`)** and **in-pipeline NIDQ sync-edge
extraction** — and making filter/CAR explicit/inspectable, without regressing unit yield or the
trial-aligned timebase.

---

## 1. Current state (what the code does today)

- `mind_snag_py/.../pipeline.py`: 7 stages — **KILOSORT → EXTRACT → ISOLATION → RASTERS → CURATION →
  ISO_UNITS → STITCHING** (+HEATMAP), `Stage` enum, selective execution.
- Stage 1 `sorting/run_kilosort4.py`: feeds the **raw** `.ap.bin` (`paths.raw_data` =
  `{day}/spikeglx_data/{rec}/{rec}_imec{np_num}`) to KS4 with `DEFAULT_SETTINGS` + `n_chan_bin=385` +
  `batch_size=60000`. ⇒ KS4 defaults apply: `do_CAR=True`, internal high-pass, drift (`nblocks`),
  whitening — **no `-tshift`**, no explicit pre-pass.
- Stage 2 `sorting/extract_spikes.py`: two-stage drift correction
  **AP → NIDQ → rec** via *precomputed* `nidq_drift_model_weights` (from `ap_meta`) and
  `rec_drift_model_weights` (from `rec{rec}.nidq_meta.mat`); applied as two linear maps
  `t_nidq = w_nidq[0] + w_nidq[1]·t_ap`, `t_rec = w_rec[0] + w_rec[1]·t_nidq`.

mind_snag has **no preprocessing module** — all signal conditioning is KS4-internal, and the
AP→NIDQ→rec weights are consumed, not computed here.

## 2. Provenance of the drift weights (traced) — decides the sync reconciliation

The two weight vectors come from **two different upstream MATLAB steps**, and only the first
overlaps CatGT:

| stage | weights | computed by | from what | overlaps CatGT? |
|---|---|---|---|---|
| **AP → NIDQ** | `nidq_drift_model_weights` (in `ap_meta`) | `analyze/matlab/proc/procSpikeglxMetadata.m` | up-crossings of the SpikeGLX **SY sync** channel (ch 384) + the NIDQ sync; linear fit, **NIDQ = master** | **YES — this is exactly CatGT `-SY` extraction + TPrime** |
| **NIDQ → rec** | `rec_drift_model_weights` (in `nidq_meta`) | `analyze/matlab/proc/procAlignSourcesToRos.m` | the shared **fiducial pulse** (`fiducial.mat` / `fiducial_pulse.mat`): NIDQ analog threshold-crossings (`nidq_data.fiducial_sig > 2.5`) vs the **ROS bag** event times; `t_rec = w(1)+w(2)·t_nidq` | **NO — rig-specific ROS-bag bridge** |

(`procAlignSourcesToRos.m` also writes `ros_meta.rec_drift_model_weights` and an Intan variant
`intan_meta.rec_drift_model_weights` for other acquisition systems — same fiducial-bridge idea.)

**Consequence — the reconciliation is decided: option (a), scoped.**
- **CatGT `-SY`/`-xd` extraction + TPrime SUPPLIES the AP→NIDQ map**, replacing
  `procSpikeglxMetadata.m`'s sync-edge fit. Same physics (shared square-wave sync edges), native to
  CatGT/TPrime.
- **The NIDQ→ROS fiducial bridge (`procAlignSourcesToRos.m`) STAYS untouched** — CatGT/TPrime have no
  notion of the ROS bag clock; the fiducial-to-rosbag fit is rig-specific and out of scope.
- `extract_spikes.py`'s two-stage interface (`w_nidq`, `w_rec`) is preserved — **only the source of
  `w_nidq` changes** (CatGT/TPrime instead of `procSpikeglxMetadata`); `w_rec` is unchanged.

## 3. Changes (when implemented — not now)

**3.1 New Stage 0 `CATGT`** — `Stage.CATGT` at the front of `ALL_STAGES`; new
`sorting/run_catgt.py` building + invoking the CatGT command (via `runit.sh`) and writing
`catgt_<run>/` (conditioned `.ap.bin` + `.meta` + sync-edge `.txt`).

**Binary (traced 2026-06-13):** no host-PATH CatGT; the only install is the SpikeGLX Linux build
*inside the geffenlab `as-nidq` Proceed Docker image*:
`…/geffenlab/docker-data/anjali/docker/overlay2/e91015b…/diff/opt/CatGT/CatGT-linux/` (ELF `CatGT` +
`libs/` + `runit.sh`). Wrapper to mirror: `…/diff/opt/code/catgt.py` (`run_catgt()` →
`subprocess.run([runit.sh, 'CatGT …'], cwd=out)`); `tprime.py` is the sibling. **Run options:** (i)
invoke the geffenlab container, or (ii) extract the self-contained `CatGT-linux/` dir to a stable
path and call its `runit.sh`. `run_catgt.py` shells out exactly as `catgt.py` does.

**Command (geffenlab production, from AD028 `catGTCmdline0`) + Troopa adaptations:**
```
runit.sh 'CatGT -dir=<raw>/ecephys -run=<RUN> -g=0 -t=0 -prb_fld -ob -ap -lf -obx=0 -prb=0
  -apfilter=butter,12,300,9000 -lffilter=butter,12,1,500 -gblcar -gfix=0.4,0.1,0.02
  -xd=1,0,13,6,500 -xa=1,0,0,0,0,0 -supercat_skip_ni_ob_bin -dest=<catgt_out> -out_prb_fld'
```
- **`tshift` is CatGT DEFAULT-ON** (flag is the negative `-no_tshift`). geffenlab's command has
  neither → it phase-corrects by default; running CatGT closes the gap KS4 lacks automatically. No
  flag to add — just don't pass `-no_tshift`.
- **RESET `-xd`/`-xa` for the rig** (`js: 0=NI,1=OB,2=AP`). geffenlab (OneBox): `-xd=1,0,13,6,500` /
  `-xa=1,0,0,0,0,0`. **Troopa (classic NIDQ, sync on ANALOG ch1 @1.1V):** imec SY `-xd=2,0,384,6,500`
  + NI analog sync `-xa=0,0,1,1.0,1.5,25`. This is the AP→NIDQ-feeding leg.

Add a paired **TPrime** call (`tprime.py` pattern) to fit AP→NIDQ from the extracted edges → write
`nidq_drift_model_weights` into `ap_meta` (the `procSpikeglxMetadata` replacement, §2 option a).

**3.2 Stage 1 `run_kilosort4.py`** — correctness-critical:
- Repoint KS4 `input_data` at `catgt_<run>/`'s `.ap.bin` (new `paths.catgt_output`).
- **do_CAR is version-dependent:** KS4 ≤4.0 → set `do_CAR=False` (CatGT already CAR'd). **KS4 4.1.x
  (verified 4.1.5) has NO do_CAR** — passing it raises "Unrecognized settings"; chain is CatGT gblcar
  → KS4 whitening. `run_kilosort4` applies do_CAR only if KS4 recognizes the key.
- Don't re-band-limit (CatGT did `-apfilter` + `-tshift`); keep KS4 whitening + drift (`nblocks`).
  KS4's internal high-pass is benign on already-filtered data — **confirm** in validation.
- Make these **config-driven** (new `kilosort:` block) so CatGT-vs-raw is a toggle, not a hardcode.

**3.3 Stage 2 `extract_spikes.py`** — **decided: option (a), CatGT+TPrime *supplies* the AP→NIDQ
leg.** Consume the CatGT/TPrime-supplied `nidq_drift_model_weights`; **leave the
`rec_drift_model_weights` (ROS fiducial bridge) path unchanged**. No interface change — only the
*source* of `w_nidq`. **Do NOT retire `procSpikeglxMetadata.m`'s AP→NIDQ fit yet** — keep it running
in parallel through validation so the two `w_nidq` maps can be compared directly (§4). Retire it only
after the comparison passes the gate.

**3.4 Config (`config.py` + `config/example_config.yaml`)** — add:
- `paths.catgt_output` template.
- `catgt:` block — enable flag, `apfilter`, `gblcar`/`loccar`, `gfix`, sync `-SY`/`-xd` word+bit,
  `tshift`, `catgt_binary` / `runit` path, `tprime_binary` path.
- `kilosort:` block — `do_CAR` (False when catgt enabled), `nblocks`, `batch_size`, `n_chan_bin`.

**Files touched when implemented:** `pipeline.py` (+Stage.CATGT) · new `sorting/run_catgt.py` ·
`sorting/run_kilosort4.py` · `sorting/extract_spikes.py` (w_nidq source only) · `config.py` +
`config/example_config.yaml` · tests. (MATLAB `pipeline_KS4.m` mirror if the MATLAB path is kept in
parity.)

## 4. Validation recording + comparison

**Recording:** Troopa, **days 251030 + 251031, 2025**, sequence task, SpikeGLX Neuropixels
(modular probe; the proc-kilosort/proc-spikeinterface example data, e.g. `--day 251030 --rec 009
--system M1_modularV1.1`). ROS-bag rig → the §2 fiducial/ROS bridge applies.
*Projectdir path to confirm at run time* — candidates under `/cdz/pesaranlab/`:
`Troopa_DBC_Hippocampus`, `TroopaHCDBCprobe`, `Troopa_Hippocampus_Ephys_Behave1`.

**Comparison (later — this is the "run it" step):**
1. Run **A** = current (raw→KS4) and **B** = CatGT→KS4 (KS4 4.1.x, no do_CAR; CatGT gblcar) on the same rec(s).
2. Quality: unit yield (good/mua), isolation distance / L-ratio / ISI-violation distributions,
   waveform SNR. The **`-tshift` payoff** = reduced near-channel template splitting / drift
   misregistration. Confirm **no double-CAR** (noise-floor / amplitude check).
3. **Timebase check (the primary (a) validation):** because both produce the *same* linear AP→NIDQ
   map, compare the two `w_nidq` directly — CatGT+TPrime vs `procSpikeglxMetadata` — on intercept,
   slope, and per-edge residuals, against the existing `timestamp_alignment_distance < 1e-3` gate.
   The NIDQ→ROS fiducial bridge is unchanged, so **only the AP→NIDQ leg is under test**; if the two
   maps agree within gate, trial-aligned rasters are unchanged in time and the substitution is safe.
4. **Gate:** adopt CatGT-based as default only if quality ≥ current **and** timebase matches; keep
   raw→KS4 as a config-toggle fallback.

## 5. Risks / open items
- ~~Exact CatGT + TPrime CLI syntax and binary availability~~ **RESOLVED (traced 2026-06-13):**
  CatGT/TPrime are SpikeGLX Linux builds inside the geffenlab `as-nidq` Docker image
  (`…/docker-data/anjali/…/opt/CatGT/CatGT-linux/` + `/opt/code/{catgt,tprime}.py`); exact production
  command captured (§3.1). Run via the container or by extracting `CatGT-linux/`. Remaining: confirm
  the bundled `libs/` resolve when run outside the container.
- KS4 internal high-pass not fully disable-able → confirm double-filter is benign on CatGT output.
- Execution: CatGT streams the `.ap.bin` (I/O-bound) → **NVMe-stage** the input for the run
  (server-side `job-analysis` lever; the kilosort/CatGT disk-bound case).
- Keep the MATLAB (`pipeline_KS4.m`) and Python paths in parity if both are maintained.

## 6. References
- `catgt` skill (analyze `.claude/skills/catgt/SKILL.md`) — CatGT levers + job-call generation +
  recommended-path section.
- `analyze/matlab/proc/procSpikeglxMetadata.m` — AP→NIDQ sync fit (the CatGT/TPrime-replaceable leg).
- `analyze/matlab/proc/procAlignSourcesToRos.m` — NIDQ→ROS fiducial bridge (retained).
- `mind_snag .../sorting/extract_spikes.py` / `extract_spikes.m` — the two-stage drift consumer.

---

## 7. Validation results — first run (2026-06-13, Troopa 251031 rec005, single-rec)

Ran on cortex: CatGT (overlay binary, runs on host) → KS4 4.1.5 (gemini_analyze env,
probe from tcat meta via SpikeInterface, settings n_chan_bin=385/nblocks=1/Th 9/8).

**CatGT stage (works):** conditioned 6.7 GB `tcat.imec0.ap.bin` in ~2.5 min; `gfix`
0.003 edits/s (clean); extracted imec SY (`ap.xd_384`, 290 edges) + NIDQ analog sync
(`nidq.xa_1_500`, 290 edges). **AP→NIDQ fit (option a):** slope 0.99999343 (−6.6 ppm),
intercept −21 µs, max residual **0.029 ms** — well under the 1 ms gate.

**A (raw → KS4 4.1.5): FAILED** — 0 spikes detected (TruncatedSVD on empty in
`extract_wPCA_wTEMP`), after preprocessing+drift. KS4 4.1.5 has no built-in CAR, so
raw NP (multiplex-uncorrected, no CAR) was unsortable.

**B (CatGT → KS4 4.1.5): SUCCEEDED** — 76 clusters (6 good, 70 mua), 8231 spikes over
~290 s. Good units: ContamPct median 0.00 % (clean), amplitude median 8.5, FR median
0.81 Hz. (Low yield — rec005 is a quiet recording; absolute counts aren't the point.)

**Finding:** with identical probe+settings, CatGT's `-tshift` + `-gblcar` were
*necessary* for KS4 4.1.5 to sort this rec; raw failed. This ties to the do_CAR
discovery — KS4 4.1.x dropped built-in CAR, so external conditioning (CatGT, or an SI
CMR pre-step) matters more than on KS4 ≤4.0.

**Caveats / next:** (1) one quiet rec — repeat on a higher-yield rec (e.g. rec003) to
confirm the pattern isn't marginal-SNR-specific; (2) reconcile with Betty's working
raw→KS4 — likely an older KS4 (≤4.0, do_CAR on); on KS4 4.1.5 the raw path needs CAR;
(3) no quality delta yet on a rec where BOTH succeed (A failed) — needs an older-KS4 raw
arm or a richer rec for an isolation/yield comparison. Artifacts:
`/vol/cortex/nvme-scratch/pesaranlab/bijan_troopa/catgt_test/251031/{catgt_rec005_g0,ks4_rec005_catgt,ks4_rec005_raw}`.

### 7a. CORRECTION (2026-06-13) — §7 sorting comparison was INVALID

Checked what mind_snag actually does on this data *without* CatGT: Betty's existing
`group005_KS4` (= rec005) — **KS4 4.0.22, do_CAR=True, 383 ch, NP1 geometry y∈[20,3840] µm
→ 50 good + 130 mua, 1.45M spikes.** mind_snag sorts this rec **well** without CatGT.

The §7 A/B run was therefore compromised and its conclusion is **retracted**:
- Both my arms used a **wrong probe geometry** (SpikeInterface-derived: 384 ch, y∈[3840,7660] —
  mislocated vs the correct y∈[20,3840]). That alone breaks KS4 detection.
- And KS4 **4.1.5** (no do_CAR) vs Betty's **4.0.22** (do_CAR=True).
- So "raw fails / CatGT necessary" was a probe+version artifact, NOT a data property. Even my
  CatGT arm (8231 spikes / 6 good) was badly degraded vs Betty's 1.45M / 50 good.

**Still valid:** the CatGT conditioning ran and the AP→NIDQ sync fit (0.029 ms residual) — those
don't depend on the sort probe.

**A valid comparison must:** match Betty's setup — KS4 **4.0.22**, do_CAR handling, and the **correct
probe** (KS4's built-in / the meta-derived geometry mind_snag actually uses, NOT my SI probe) — for
BOTH arms, with CatGT as the only difference. Until then, no claim about CatGT helping or hurting the
sort is supported.

### 7b. VALID comparison (2026-06-13) — Betty's probe, KS4 4.1.5, identical settings both arms

Fixed both prior defects (correct probe geometry; version+settings held constant; CatGT
the only difference). rec005_g0, Betty's probe (383 ch, y 20–3840), nblocks=5, Th 10/5.

| arm | good | mua | clusters | spikes | good Contam%med |
|---|---|---|---|---|---|
| A raw → KS4 4.1.5 | 3 | 56 | 59 | 63,678 | 0.00 |
| B CatGT → KS4 4.1.5 | 1 | 60 | 61 | 262,137 | 0.00 |
| Betty raw KS4 **4.0.22**+do_CAR | 50 | 130 | 180 | 1,452,147 | 0.25 |

**(1) CatGT did NOT improve the sort:** B detected 4× more spikes (gblcar/filter → cleaner
detection) but they classified as mua; good units fell (1 vs 3). No isolation gain.
**(2) KS4 version dominates:** both 4.1.5 arms are 15–50× below Betty's 4.0.22+do_CAR
(1–3 good vs 50; 64k–262k vs 1.45M spikes). My 4.1.5 setup doesn't reproduce a healthy
sort — that confound dwarfs CatGT.

**Conclusion:** on this data CatGT-conditioning is not the lever; the KS4 version is.
A meaningful CatGT test must run on **KS4 4.0.22** (the version that sorts this data well).
Next: install KS4 4.0.22, rerun A (raw, do_CAR=True) vs B (CatGT, do_CAR=False) with
Betty's probe/settings — only then is the CatGT effect isolatable on a healthy baseline.
Artifacts: ks4_rec005_{raw_v2,catgt_v2}.

### 7c. DEFINITIVE comparison (2026-06-13) — KS4 4.0.22, healthy baseline, two threshold regimes

Installed KS4 **4.0.22** (Betty's version) in `ks4022_venv` and ran on **rec003_g4** —
Betty's actual 50-good production rec (rec005 was a quiet rec; the §7/§7b baseline
mismatch). Two independent comparisons, each holding KS4 version + probe + settings
constant and varying **only** CatGT (raw→do_CAR=True vs tcat→do_CAR=False, so each arm
is CAR'd exactly once):

**(i) Hand-rolled, Betty's strict settings** (probe 383 ch y[20,3840], Th 10/5,
whitening_range=32, dminx=32, Th_single_ch=6):

| arm | good | mua | spikes |
|---|---|---|---|
| A raw → KS4 4.0.22 do_CAR=True | **50** | 130 | 1.40M |
| B CatGT → KS4 4.0.22 do_CAR=False | 47 | — | 2.10M |

> ⚠ **RETRACTED (see §7d):** arm B here was **double-CAR'd**. `run_ks4_cmp22.py`
> set `do_CAR` *inside the settings dict*, but `do_CAR` is a `run_kilosort()`
> *kwarg* in KS4 4.0.x — so it was a silent no-op and KS4 CAR'd on top of CatGT
> gblcar (its log shows `do_CAR: True`). The "50 vs 47 ≈ neutral" claim is invalid.
> This is the SAME bug fixed in the mind_snag pipeline (`67930c6`). The valid
> single-CAR CatGT comparison is the mind_snag pair in §7d.

Arm A reproduces Betty's production (50 good) → baseline validated. CatGT ≈ **neutral**
on curated good units (47 vs 50); the extra ~0.7M spikes classify mostly as mua.

**(ii) mind_snag pipeline, default settings** (probeinterface probe 384 ch y[0,3820],
KS4 default Th 9/8, nblocks=5):

| arm | good | mua | spikes |
|---|---|---|---|
| A no-CatGT raw → KS4 do_CAR=True | 104 | 49 | 542k |
| B +CatGT tcat → KS4 do_CAR=False | **128** | 66 | 669k |

Under permissive Th 9/8, CatGT **helps**: +23 % good units (128 vs 104) and +23 % spikes.
The `-tshift` multiplex phase-correction (which KS4 has no equivalent for) + cleaner
`-apfilter`/`-gblcar` recover marginal units that strict thresholds (regime i) would
reject anyway.

**Conclusion (settled):** CatGT is **not harmful and modestly helpful**, with the size of
the benefit set by the isolation thresholds — neutral on strict-threshold curated good
units, +~20 % yield under permissive defaults. It is **not** the dramatic "raw fails
without CatGT" effect §7 reported (that was a KS4-4.1.5 + wrong-probe artifact, retracted
in §7a/§7b). The real value of this exercise was driving mind_snag end-to-end for the
first time, which surfaced + fixed three genuine pipeline bugs (below).

**Bugs found & fixed by running mind_snag for real** (branch `catgt-integration`):
1. `run_kilosort4` passed **no probe** to KS4 → "no probe_name/probe_path" error; the
   Python port only ever worked via the KS4 GUI. Added `_probe_from_meta`
   (probeinterface.read_spikeglx from the `.ap.meta`). (`f968b14`)
2. `do_CAR` override was a **silent no-op** — it's a `run_kilosort()` *kwarg* (default
   True) in KS4 4.0.x, not a settings-dict key, so `settings['do_CAR']=False` never took
   and the tcat got **double-CAR'd**. Now passed as a version-gated kwarg (KS4 4.1.x
   removed it). (`67930c6`, superseding the wrong `key in settings` guard `f7ed81e`)
3. `supply_ap_nidq_weights` had a `NameError` (`ap_edges`/`ni_edges` undefined) in the
   sidecar write. (`29bcf13`)

Also confirmed the **Troopa NIDQ analog sync** is a 1 Hz square wave (~500 ms high phase):
`-xa` min-width must be ~500 ms; the initial 25 ms matched 0 edges. AP SY (`xd_384_6_500`,
452 edges) ↔ NIDQ (`xa_1_500`, 452 edges) align within ~10–40 µs → clean linear AP→NIDQ
fit. Artifacts: `ms_run/251031/{catgt,spikeglx_data/.../group003_KS4{,_nocatgt}}`,
`catgt_test/run_ks4_cmp22.py`.

### 7d. Curated-layer comparison (auto_curate UnitIso) + threshold isolation (2026-06-14)

§7c counted Kilosort's `cluster_KSLabel.tsv` ("good"), which is a contamination
heuristic that moves directly with the detection thresholds — the wrong layer for
"how many units did we get." mind_snag's actual verdict is `SortData.UnitIso` from
`auto_curate` (L-ratio vs noise + same-channel neighbors, temporal-consistency over
100 s windows, ISI rate, responsiveness). That stage was a **stub in the Python
port**, so it had never run in Python. It is now ported and **validated bit-for-bit
against MATLAB** (Troopa 251031 rec003, 153 clusters: 0/153 Iso-decision mismatches,
0 LR_pass% mismatches >1e-6, ISI_VR identical; both isolate 84/153). See commit
`5c4b11c` and `mind_snag_py/tools/validate_auto_curate_*`.

All arms below: KS4 4.0.22, rec003, **single CAR each** (raw→do_CAR=True via kwarg,
or CatGT gblcar→do_CAR=False — the §7c/`67930c6` bug fixed), curated with the
validated port (thresholds 0.2 / 0.2 / 0.6, window 100 s).

| arm | probe | Th | CatGT | KS clusters | KSLabel good | **curated UnitIso** |
|---|---|---|---|---|---|---|
| no-CatGT      | 384 | 9/8  | no  | 153 | 104 | **84** |
| +CatGT        | 384 | 9/8  | yes | 194 | 128 | **104** |
| strict-Th raw | 384 | 10/5 | no  | 161 |  53 | **37** |
| Betty strict  | 383 | 10/5 | no  | 152 |  50 | **35** |

**Finding 1 — CatGT helps at the curated layer too** (default Th, single CAR, only
CatGT differs): **84 → 104 curated (+24%)**, mirroring KSLabel (104 → 128, +23%). So
the extra units CatGT's `-tshift`/`-gblcar` surface are not all junk — a real fraction
pass the L-ratio + temporal-consistency + ISI gate. (auto_curate's same-channel
neighbor L-ratio would *reject* mutual split-duplicates, so these are distinct.)

**Finding 2 — curation does NOT collapse the threshold dependence.** Holding probe
(384) + CAR + data constant and varying ONLY Th: Th 10/5 yields **~half** the curated
units of Th 9/8 (37 vs 84), exactly as KSLabel does (53 vs 104). The earlier guess
that curation would reconcile the 104-vs-50 KSLabel gap was **wrong** — it gives
84-vs-37, an even starker ratio. The 384-probe strict run (37) ≈ Betty's 383-probe
strict run (35), so the probe was never the driver; **it was the threshold all along.**
Betty's production Th 10/5 is genuinely more conservative (~35–37 isolated units for
this rec), not just labelling fewer as "good."

**Interpretation for the CatGT question:** at a fixed operating point CatGT is net
positive (+~24% curated). The dominant lever on absolute unit count, though, is the
KS detection threshold, which `KilosortConfig` does not yet expose (only nblocks/
batch_size/n_chan_bin/do_CAR) — so the mind_snag pipeline currently always sorts at
KS default Th 9/8. Exposing Th_universal/Th_learned is the natural follow-up to make
the pipeline reproduce Betty's strict operating point.

Artifacts: `ac_val/` (no-CatGT, validation), `ac_val_catgt/`, `ac_val_strictTh_sameprobe/`,
`ac_val_strict_{raw,catgt}/`; `tools/validate_auto_curate_*`.

### 7e. Over-split assessment — are the extra default-Th units split fragments? (2026-06-14)

Hypothesis (raised in review): the +CatGT default-Th sort's 104 curated units (and
no-CatGT's 84) might be over-split fragments of fewer real neurons that Betty's strict
Th 10/5 (37) avoids. NB: auto_curate canNOT rule this out by itself — its L-ratio is a
feature-space separation test and over-split fragments are usually feature-separable
(that's why KS split them); auto_curate has no CCG/merge step. So tested directly.

**Test 1 — within-sort cross-correlogram refractory dip** (the over-split signature:
two fragments of one neuron share a refractory hole at 0-lag). Candidate same-neuron
pairs = template similarity + peak-channel proximity; flag a pair if its cross-CCG
refractory region (±1.5 ms) is a deep dip vs the 6–25 ms shoulder.

| sort | isolated | candidate pairs (sim>0.5,<60µm) | median CCG contam | CCG-dip pairs (loosest sweep) | drift-suspects |
|---|---|---|---|---|---|
| +CatGT Th9/8 | 104 | 25 | **0.92** | 1 (≤5 at sim>0.2/150µm) | 0 |
| no-CatGT Th9/8 | 84 | 21 | **0.90** | 0 (≤5 loosest) | 0 |
| strict Th10/5 | 37 | 7 | **0.93** | 0 | 0 |

Median contamination ≈ 0.9 means the typical high-similarity, nearby pair has a **flat**
cross-CCG — independent neurons with a normal refractory relationship, NOT splits (which
pile at contam≈0). At most ~5 genuine over-split pairs in the 104 → ~99 progenitors;
nowhere near 37. drift-suspects (high-sim pairs with low temporal overlap) = 0 — and
auto_curate's temporal-consistency gate (≥60 % of 100 s windows) already filters
drift-fragments upstream. Figure: `/cdz/pesaranlab/agents/tmp/plots/oversplit_catgt_ccg.png`.

**Test 2 — cross-sort spike-train matching** (default-Th 84 vs strict-Th 37, SAME raw
rec003, identical clock). Over-split predicts each strict "progenitor" maps to ≥2
default units (containment: most of a default unit's spikes fall inside one strict unit).

- strict units containing ≥2 default units (= default over-split): **0** (at containment 0.5 AND 0.7).
- default units that are a subset of some strict ISOLATED unit: 26/82.
- default units with NO strict isolated counterpart: 56/82.
- BUT all 82 default units' spikes are present *somewhere* in the strict sort (median
  100 % detected) — so strict **detected the same spikes**, it just clustered/classified
  ~56 of those neurons as MUA (failed strict's own auto_curate), rather than merging them.

**Verdict.** The over-split hypothesis is **not supported**. By the refractory-CCG
criterion the default units are distinct neurons (≤~5% show any split signature), and no
strict progenitor is fragmented into multiple default units. The 37 → 84/104 gap is a
**detection/classification (recall) difference**, not split-vs-merged: strict Th 10/5
detects the same spikes but its clustering yields poorer-isolated clusters for ~56
neurons, which then fail curation. Betty's strict settings buy **precision** (fewer,
higher-confidence units), not over-split avoidance — for this rec there is little
over-splitting to avoid. (Caveats: refractory+containment are the standard over-split
tests but not infallible; a dedicated bombcell/UnitMatch duplicate pass or KS4 auto-merge
with Betty's params would be the lab-standard confirmation. Tools:
`mind_snag_py/tools/assess_oversplit_{ccg,crosssort}.py`.)

I also retract my earlier claim that "auto_curate's neighbor L-ratio rejects split
duplicates" — it does not; the empirical CCG/cross-sort tests above are what establish
the absence of over-splitting, not the L-ratio gate.

### 7f. Mechanism: why "isolated under default Th, not under strict Th" — and the Th knob (2026-06-14)

Follow-up to §7e (review question: how can spikes that fail curation under strict Th
9/8... no, 10/5 ... pass under default 9/8?). Key facts, same raw rec003 / same 384-ch
probe / do_CAR=True both / only Th differs:

- **Total spikes: strict Th[10,5] = 1,467,365  vs  default Th[9,8] = 542,362 (2.7× MORE).**
  "Strict" is a misnomer: Th = [Th_universal, Th_learned] are matched-filter DETECTION
  thresholds (lower ⇒ more spikes). Betty's [10,5] raises the first-pass bar (10>9) but
  drops the learned-template bar to 5 (≪ default 8) — net far more permissive ⇒ 2.7× spikes.

- **auto_curate scores CLUSTERS, not spikes.** "Isolated" is a property of how KS grouped
  the spikes + the (Th-dependent) PC-feature space, so the same neuron's spikes can pass
  under one clustering and fail under another — no contradiction.

- **Mapping default-isolated (84) → best strict cluster (chance-controlled containment):**
  79/82 map to a coherent strict cluster; of those, 26 are also isolated in strict, **53
  FAIL strict curation**. Of the 53: **40 have a strict cluster >1.5× larger** than the
  default unit (permissive Th_learned absorbed extra/noise spikes), **40 fail ISI ≥0.2**
  (contamination → refractory violations), **39 fail L-ratio**. 2 strict clusters outright
  merge ≥2 default-isolated units. Example: default D22 (9,294 sp, passes) ↔ strictClu21
  (24,052 sp, ISI_VR 0.223, fails) — the same core neuron plus ~15k contaminating spikes.

**So the effect is the OPPOSITE of over-splitting.** Betty's [10,5] (low Th_learned)
over-detects and contaminates clusters; the contamination drives ISI/L-ratio failures, so
only 37 survive curation. Default [9,8] detects fewer, cleaner spikes ⇒ cleaner clusters ⇒
84 survive. The 37→84 gap is strict UNDER-splitting/contaminating real neurons, not default
over-splitting fake ones (§7e CCG/cross-sort already showed default isn't over-split).

**Th discussion / recommendation.** Th is a precision/recall knob, and it is *coupled* with
the curation thresholds (L-ratio 0.2 / ISI 0.2 / t-ratio 0.6) — they form one system. There
is no universally-correct value; it is data/probe/region-dependent and should be **swept and
validated against a contamination/duplicate metric** (bombcell/UnitMatch), not set by name.
For THIS rec, [10,5] is a poor operating point for well-isolated single units (loses ~47
real units to contamination). Caveat: one recording; do not generalize a lab default from it.
Actionable: expose `Th_universal`/`Th_learned` in `KilosortConfig` (currently hardcoded to KS
defaults) so Th becomes a validated, swept choice. Tool: `tools/assess_clustering_mechanism.py`.

### 7g. Is the high Th_universal justified by "mouse universal templates unsuitable for NHP"? (2026-06-14)

Hypothesis (review): Th_universal=10 is high because KS4's shipped universal templates
are mouse-designed and unsuitable for NHP. Tested on rec003 before any Th sweep.

- **The pipeline does not use mouse templates.** `templates_from_data=True` in Betty's
  PRODUCTION sort (group005_KS4) AND both our sorts. KS4 then REBUILDS the universal
  templates from *this* recording (`extract_wPCA_wTEMP`: a Th_single_ch=6 snippet detector
  → SVD→wPCA, KMeans→wTEMP). The log line "Re-computing universal templates from data:
  1149" is this step. So the detection basis is NHP-data-derived, not mouse.

- **KS4's shipped (mouse) template path is non-functional here anyway:** `get_waves` →
  `template_path()` downloads `wTEMP.npz` from kilosort.org/downloads → **HTTP 404** (both
  4.0.22 and the 4.1.5 env). `templates_from_data=False` would crash; data-derived is the
  only working route.

- **The data-derived basis represents NHP good-unit waveforms well.** Learned good-unit
  peak-channel waveforms vs the universal basis: max correlation to a single universal
  template median **0.96** (10th pct 0.87–0.91); trough→peak widths learned 0.13–1.20 ms
  vs universal bank 0.17–0.93 ms (bank slightly narrower at the wide tail). (wPCA
  reconstruction R²≈1.0 is partly tautological — KS4 parameterizes templates in wPCA — so
  the max-corr/width comparisons are the informative ones.) Fig:
  `/cdz/pesaranlab/agents/tmp/plots/universal_template_adequacy.png`.

**Conclusion.** No evidence for the mouse-template concern on this recording: the universal
templates are NHP-data-derived (by setting and by necessity) and fit the NHP waveforms well.
So Th_universal=10 is **not** justified as compensation for mouse-template mismatch — if the
concern were real, `templates_from_data=True` (already on) is the fix, not a higher
threshold. Combined with §7f, the [10,5] setting's actual effect here was contamination/
under-split, not template-mismatch protection. Tool: `tools/assess_universal_templates.py`.
Caveat: shipped-vs-data-derived shapes could not be directly compared (file 404); the
conclusion rests on (a) data-derived is what's used, (b) it fits NHP waveforms well.

### 7h. Intent-driven Th operating-point search on rec003 (2026-06-14)

Per the §7g finding (universal-template concern unfounded ⇒ Th should be chosen by what
makes good units on THIS recording), ran an intent-driven Th search: 27 operating points
(KS4 4.0.22, raw rec003, 384-probe, do_CAR=True, Th_universal×Th_learned grid) → isolation
→ auto_curate → per-unit purity p=(1−isi_vr/0.2)·(lr_pass/100). Broad grid (15 pts, 23 min)
+ fine search around candidates (12 pts, 18 min), 3 GPUs. Tools: `tools/th_search/`.

Three intents, three objectives, three **distinct Pareto-optimal** operating points:

| intent | objective | **best Th** | N isolated | mean purity | pristine |
|---|---|---|---|---|---|
| **A population / decoding** | max N isolated | **[7.5, 8.5]** | **101** | 0.878 | 70 |
| **C general-purpose** | max N s.t. purity ≥ 0.91 | **[8, 9]** | 95 | 0.915 | 70 |
| **B single-unit biophysics** | max mean purity | **[10, 10]** | 81 | **0.935** | 66 |

Pareto frontier (non-dominated): [7.5,8.5] → [8,9] → [9,10] → [10,10]. The search optimizes
effectively to each intent and the three winners are genuinely separated along the
yield↔purity tradeoff. Figure: `/cdz/pesaranlab/agents/tmp/plots/th_search_pareto.png`.

**Both the lab's production setting and KS defaults are DOMINATED (off the frontier):**
- Betty production **[10,5]: N=37, purity 0.746** — far inside; worst region (low Th_learned
  contaminates, §7f). Strictly beaten on both axes by every frontier point.
- KS default **[9,8]: N=84, purity 0.848** — also dominated (e.g. [8,9] gives 95 units AND
  higher purity 0.915).

**Takeaways.** (1) On this recording, no single Th is "correct" — but a *defensible* point
exists for each analysis intent, and the search finds it. (2) [10,5] is a poor operating
point for all three intents; the contamination knob is Th_learned (raising it 5→8–10 is the
main lever). (3) The mapping intent→Th is now explicit and reproducible. Next: expose
Th_universal/Th_learned in `KilosortConfig` so a chosen operating point is a config value,
and (optional) confirm the winners with a bombcell contamination metric. Caveat: one
recording; the *idealized cross-recording* universal setting is a separate, later search.

**Refinement (40 pts, +Stage-3 half-steps).** Pareto frontier converged to
[7.5,8.5](101,0.878) → [8,9](95,0.915) → [10,9.5](86,0.933) → [10,10](81,0.935). Final
intent points: A population **[7.5,8.5]** (101 units); B biophysics **[10,10]** (purity
0.935); C general (max N | purity≥0.92) **[10,9.5]** (86 units @ 0.933 — best practical
high-purity point, +5 units over [10,10]). Yield peaks at Th_universal≈7.5 (lower didn't
help). Betty [10,5] and KS default [9,8] still dominated. ~62 min total compute.

### 7i. Independent bombcell 0.84 cross-check of the operating points (2026-06-14)

Ran the lab's bombcell (Python 0.84, env recipe at `brainsadmin/calibration/bombcell`) on
5 operating points (NP1.0 gain_to_uV=2.34375). bombcell adds dimensions auto_curate lacks:
**somatic-waveform** classification (GOOD vs NON-SOMA = axonal/dendritic shape) and
**noise-waveform** rejection (NOISE), plus its own RPV/%-missing/SNR/presence metrics.

bombcell whole-sort verdict (GOOD / MUA / NON-SOMA / NOISE) and the cross-tab onto OUR
auto_curate-isolated units:

| op point | ours iso | bc GOOD(total) | among OUR iso: GOOD / NON-SOMA / MUA / NOISE | bcGOOD∩ours | med RPV | med SNR |
|---|---|---|---|---|---|---|
| A pop [7.5,8.5] | 101 | 33 | 28 / 45 / 11 / 17 | 28/33 | 0.000 | 85 |
| C gen [10,9.5]  | 86  | 29 | 25 / 43 / 6 / 12  | 25/29 | 0.000 | 94 |
| B bio [10,10]   | 81  | 27 | 25 / 36 / 6 / 14  | 25/27 | 0.000 | 94 |
| default [9,8]   | 84  | 31 | 25 / 43 / 8 / 8   | 25/31 | 0.004 | 81 |
| **Betty [10,5]**| 37  | **17** | 12 / 15 / 7 / 3 | 12/17 | 0.006 | 86 |

**Findings.**
1. **bombcell corroborates that Betty's [10,5] is the worst** operating point: fewest somatic
   GOOD (17 vs ~27–33) and most MUA — independent confirmation of §7f/§7h.
2. **The strict somatic-single-unit count is ~25–30 and Th-insensitive** among the good points
   (A/C/B/default), and bombcell-GOOD is ⊂ our isolated (auto_curate captures 85–93% of it,
   missing only 2–6). So auto_curate is a *superset* gate.
3. **The Th-driven yield swing (84↔101) is mostly NON-SOMA + NOISE, not somatic GOOD.** ~half of
   our isolated units are bombcell NON-SOMA; the yield-max point A also admits the most NOISE
   (17) — a precision cost of the population intent.
4. **Independent-metric corroboration of purity ranking:** median bombcell RPV among our isolated
   is ~0 for A/C/B (cleaner than default/Betty) and SNR is highest at C/B (94) — consistent with
   the auto_curate purity ordering.

**Reframing for intent.** If the intent is *pristine somatic single units* (bombcell GOOD), Th
barely matters beyond avoiding [10,5] → you get ~25–30. If it's *all well-isolated units incl.
non-somatic* (our UnitIso), Th matters (84↔101). **Caveat:** the large NON-SOMA fraction may be
partly bombcell's mouse-tuned somatic criteria on NHP thalamic waveforms (cf. §7g NHP-tuning
theme) rather than true axonal units — would need waveform inspection / NHP-tuned bombcell
params to disentangle. Figure: `/cdz/pesaranlab/agents/tmp/plots/bombcell_crosstab.png`.
Tool: `tools/th_search/bombcell_run.py`.

### 7j. Cross-recording generalization (251031 distinct runs, 2026-06-14)

Ran the same broad-grid Th protocol (14 pts each, KS4 4.0.22 do_CAR=True 384-probe →
isolation → auto_curate) on the 4 other distinct runs on 251031 (cortex, M1), to test
whether the rec003 operating points generalize. Durations: rec001 301s, rec002 402s,
rec003 452s, rec004 312s, rec005 290s. 56 sorts, ~53 min on 3 GPUs.

| rec | [7,8] | [8,8] | [9,8] default | [9,9] | [10,5] Betty | [10,9] | max yield |
|---|---|---|---|---|---|---|---|
| 001 | 9 | 2 | 0 | 0 | 0 | 1 | 9 @[7,8] |
| 002 | 10 | 7 | 5 | 4 | 1 | 4 | 10 @[7,8] |
| 003 | 94 | 99 | 84 | 85 | 37 | 83 | 101 @[7.5,8.5] |
| 004 | 82 | 98 | 92 | 94 | 30 | 79 | 98 @[8,8] |
| 005 | — DEAD: KS4 found ~0 spikes at all Th (n_samples<n_clusters) — no sortable units — |

**What generalizes (relative structure):**
- **Yield optimum is the low-Th_universal / Th_learned≈8 corner (~[7–8, 8]) in EVERY recording
  with units** (001/002 [7,8]; 003 [7.5,8.5]; 004 [8,8]). [8,8] wins on the rich recs (003:99,
  004:98); [7,8] edges it on the near-empty ones (where yield is moot).
- **Betty's [10,5] is dominated / worst in EVERY recording** (001:0, 002:1, 003:37, 004:30) —
  the most robust cross-recording finding. **default [9,8] is also dominated everywhere.**

**What does NOT generalize (absolute yield):** the recordings are wildly heterogeneous —
rec003/004 rich (98–101 units), rec001/002 near-empty (≤10), rec005 dead (0). A single Th
gives 0–100 units depending on recording; only the *best Th* is consistent.

**Idealized universal setting for this day** (anchored by the two rich recs, which agree):
**~[8, 8]** for a yield-oriented universal default — it's the yield optimum on rec003 (99) and
rec004 (98), and clearly beats both the production [10,5] and KS default [9,8]. Purity-oriented
work wants higher Th_learned (~9–10); the exact purity corner is mildly recording-dependent.
Caveat: one day, n=2 rich recordings; rec005 should be flagged dead/excluded. Tools:
`tools/th_search/{worker_multi,driver_multi}.py`. Figure:
`/cdz/pesaranlab/agents/tmp/plots/th_search_multirec.png`.

### 7k. Reconciliation with Betty's canonical mind_snag (2026-06-14)

Betty pointed to the canonical mind_snag:
`/bdz/pesaranlab/Troopa_Behavior_Ephys_Hexa/matlab/mfiles/betty/Kilosort4_Test_Gemini/mind_snag`
(its own .git, updated today; has both matlab/ and python/, **incl. an existing
`python/src/mind_snag/curation/auto_curate.py`**). This repo (`/cdz/.../mind_snag`,
GitHub PesaranB/mind_snag, branch catgt-integration) is a separate clone; the
`auto_curate.m`/`compute_isolation.m` I validated against here were **untracked working-tree
variants**, not Betty's canonical.

**Differences found (all harness/signature, not science):**
- Signatures: canonical `compute_isolation(ks_dir,output_dir,cfg)` / `auto_curate(output_dir,cfg)`
  vs this clone's `(cfg,day,rec,tower,np,grouped)` refactor. Path-construction only.
- `compute_isolation` **isolation math is identical** (loadKSdir → max_site/min_site → Unit/Noise
  PC features → SortData; the 415-line diff is all signature/path).
- `auto_curate`: canonical is **2-criteria** (L-ratio+temporal-consistency, ISI). This clone added
  a **3rd criterion (responsiveness + CluWf validity)**. That criterion was **inert** in every run
  here (no behavioral rasters loaded → `Resp=1` for all 153 clusters, confirmed in logs).
- Curation thresholds identical (0.2/0.2/0.6, window 100 s); same Mahalanobis L-ratio + same
  neighbor set (clusters sharing peak channel). Betty's canonical Python `auto_curate` has NO
  raster/responsive/CluWf reference — confirming 2-criteria.

**Consequence: all results in §7d–§7j are unaffected.** Because the only delta (responsiveness)
never fired and the isolation math + L-ratio/ISI criteria + thresholds are identical, my curated
counts (84/153 on rec003, the Th Pareto, "[10,5] dominated everywhere") equal what Betty's
canonical 2-criteria curation produces. My exact MATLAB validation (0/153) was against the
3-criteria clone, which equals canonical here precisely because responsiveness was inert.

**Action items (for the user/Betty to direct):** (1) the canonical source-of-truth is Betty's
repo — my Th-config exposure (`Th_universal`/`Th_learned`), the CatGT stage, and the
`tools/th_search/` harness should be contributed there (or her repo reconciled with GitHub
PesaranB/mind_snag) rather than living only on this unpushed branch; (2) align the `auto_curate`
variant — either keep canonical 2-criteria or make the responsiveness criterion an explicit opt-in
(it changes nothing without rasters but would diverge once rasters are present). Optional
belt-and-suspenders: run Betty's canonical python pipeline end-to-end on rec003 to re-confirm 84
(equivalence already established by code, so this only adds a redundant empirical check).
