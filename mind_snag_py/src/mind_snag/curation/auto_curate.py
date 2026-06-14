"""Stage 5: automated cluster curation (non-GUI).

Ports auto_curate.m. Classifies each Kilosort cluster as isolated (UnitIso=1) or
not, using four criteria extracted from the Spike_sorting_GUI_KS4 workflow — this
is mind_snag's actual "good unit" verdict, downstream of and largely decoupled
from Kilosort's own ``cluster_KSLabel.tsv`` heuristic:

  1. L-Ratio (Mahalanobis) of the cluster's PC features vs (a) the noise channel
     and (b) EACH neighboring cluster on the same max-amplitude site.
  2. Temporal consistency: the recording is cut into ``isolation.window_sec``
     windows; ALL L-ratios must pass within a window, and the fraction of passing
     windows must exceed ``curation.isolated_t_ratio``.
  3. ISI violation rate: refractory (<1 ms) violations relative to the Poisson
     expectation must be below ``curation.isi_violation_rate``.
  4. Responsiveness + waveform validity: stimulus-aligned spikes must exist (from
     RasterData, when present) and the template waveform must be non-degenerate.

A unit is isolated only if it passes criteria 1+2 AND 3 AND 4. The decision is
written back to each cluster's SortData (frame ``unit_iso`` attribute), which
``extract_isolated_units`` then reads.

Faithful port of curation/auto_curate.m (same thresholds, same L-ratio math,
same ISI formula). Validated against the MATLAB original by identical-input
cross-check (see docs/catgt_integration_plan.md / tools/validate_auto_curate).
"""

from __future__ import annotations

import logging
from pathlib import Path

import h5py
import numpy as np

from mind_snag.config import MindSnagConfig
from mind_snag.io.cluster_groups import read_cluster_groups
from mind_snag.io.mat_reader import load_mat
from mind_snag.utils.channel_info import clus_channel_info
from mind_snag.utils.paths import (
    ks_output_dir, npclu_filename, rec_name_str, group_flag_str,
    sort_data_filename, raster_data_filename,
)

logger = logging.getLogger(__name__)

REFRACTORY_PERIOD = 0.001  # 1 ms


def auto_curate(
    cfg: MindSnagConfig,
    day: str,
    recs: list[str],
    tower: str,
    np_num: int,
    grouped: bool,
) -> dict[int, int]:
    """Classify clusters as isolated/non-isolated and write UnitIso back.

    Returns a dict {cluster_id (1-indexed): unit_iso (0/1)} for the last rec
    processed (mainly for logging/validation).
    """
    cfg.validate()
    data_root = cfg.data_root

    l_ratio_thresh = cfg.curation.l_ratio_threshold
    isi_viol_thresh = cfg.curation.isi_violation_rate
    iso_t_ratio = cfg.curation.isolated_t_ratio

    rec_str = rec_name_str(recs, grouped)
    gflag = group_flag_str(grouped)
    grouped_rec_name = rec_str if grouped else None

    ks_dir = ks_output_dir(data_root, day, tower, np_num, rec_str, cfg.ks_version,
                           path_cfg=cfg.paths)
    cids, _ = read_cluster_groups(ks_dir / "cluster_KSLabel.tsv")
    my_clus = (cids + 1).tolist()  # KS 0-indexed -> 1-indexed (matches MATLAB)

    # Same-channel neighbor sets come from the max-amplitude site per cluster.
    max_site, _ = clus_channel_info(cfg, day, recs, tower, np_num, grouped)

    n_r = len(recs) if grouped else 1
    last_result: dict[int, int] = {}

    for i_r in range(n_r):
        rec = recs[i_r]

        # ISI source: drift-corrected NPclu when available (h5 or mat), else fall
        # back to raw KS spike_times. auto_curate.m uses NPclu(:,1)/(:,2).
        spike_times_all, spike_temps_all, sub_clus = _load_isi_source(
            cfg, day, rec, tower, np_num, gflag, ks_dir,
        )

        result: dict[int, int] = {}
        n_isolated = 0
        n_processed = 0

        for clu in my_clus:
            if sub_clus is not None and clu not in sub_clus:
                continue

            sd_file = sort_data_filename(
                data_root, day, rec, tower, np_num, clu, gflag,
                grouped_rec_name=grouped_rec_name, ks_version=cfg.ks_version,
                ext=".h5", path_cfg=cfg.paths,
            )
            frames, clu_wf = _load_sortdata(sd_file)
            if frames is None:
                logger.warning("SortData not found: %s", sd_file)
                continue
            n_frames = len(frames)
            if n_frames == 0:
                continue

            # Neighbors: clusters sharing this cluster's max site (1-indexed).
            other_clus = _neighbor_clus(max_site, clu)
            other_frames = []
            for oc in other_clus:
                of_file = sort_data_filename(
                    data_root, day, rec, tower, np_num, oc, gflag,
                    grouped_rec_name=grouped_rec_name, ks_version=cfg.ks_version,
                    ext=".h5", path_cfg=cfg.paths,
                )
                of, _ = _load_sortdata(of_file)
                other_frames.append(of)

            # --- Criteria 1 & 2: per-frame L-ratio + temporal consistency ---
            frame_passes = np.ones(n_frames, dtype=bool)
            for i_f in range(n_frames):
                unit = frames[i_f].get("unit")
                # Need rows > features (3) for an invertible covariance.
                if unit is None or unit.ndim != 2 or unit.shape[0] <= unit.shape[1]:
                    frame_passes[i_f] = False
                    continue
                # vs noise
                lr = _compute_l_ratio(unit, frames[i_f].get("noise"))
                if not np.isnan(lr) and lr >= l_ratio_thresh:
                    frame_passes[i_f] = False
                    continue
                # vs each neighbor cluster
                for of in other_frames:
                    if of is None or i_f >= len(of):
                        continue
                    lr = _compute_l_ratio(unit, of[i_f].get("unit"))
                    if not np.isnan(lr) and lr >= l_ratio_thresh:
                        frame_passes[i_f] = False
                        break

            iso_frame_ratio = frame_passes.sum() / n_frames
            passes_lratio = iso_frame_ratio >= iso_t_ratio

            # --- Criterion 3: ISI violation rate ---
            passes_isi, viol_rate = _isi_pass(
                spike_times_all, spike_temps_all, clu, isi_viol_thresh,
            )

            # --- Criterion 4: responsiveness + waveform validity ---
            passes_responsive = _responsive(
                cfg, day, rec, tower, np_num, clu, gflag,
                grouped_rec_name, clu_wf,
            )

            is_isolated = bool(passes_lratio and passes_isi and passes_responsive)
            _write_unit_iso(sd_file, int(is_isolated))

            result[clu] = int(is_isolated)
            n_processed += 1
            n_isolated += int(is_isolated)
            logger.info(
                "  Clu %3d: Iso=%d  LR_pass=%.0f%%  ISI_VR=%.3f  Resp=%d",
                clu, is_isolated, iso_frame_ratio * 100,
                viol_rate if viol_rate is not None else float("nan"),
                int(passes_responsive),
            )

        logger.info("Rec %s: %d/%d clusters isolated", rec, n_isolated, n_processed)
        last_result = result

    return last_result


def _compute_l_ratio(unit_feat: np.ndarray | None, other_feat: np.ndarray | None) -> float:
    """Mahalanobis-based L-Ratio of `other` spikes against the `unit` distribution.

    Matches Calculate_L_ratio / compute_l_ratio_local: D2 = mahal(other; unit dist),
    L = sum(1 - chi2cdf(D2, p)) / n_unit, with p = n features. Returns NaN when the
    unit has too few spikes (rows <= features) for an invertible covariance.
    """
    from scipy.stats import chi2

    if (other_feat is None or unit_feat is None
            or unit_feat.ndim != 2 or other_feat.ndim != 2
            or unit_feat.shape[0] <= unit_feat.shape[1]
            or other_feat.shape[0] == 0):
        return float("nan")

    p = unit_feat.shape[1]
    mu = unit_feat.mean(axis=0)
    cov = np.cov(unit_feat, rowvar=False)  # ddof=1, matches MATLAB mahal/cov
    try:
        inv = np.linalg.inv(cov)
    except np.linalg.LinAlgError:
        return float("nan")
    d = other_feat - mu
    d2 = np.einsum("ij,jk,ik->i", d, inv, d)
    l_sum = np.sum(1.0 - chi2.cdf(d2, p)) + np.finfo(float).eps
    return float(l_sum / unit_feat.shape[0])


def _isi_pass(
    spike_times_all: np.ndarray, spike_temps_all: np.ndarray,
    clu: int, thresh: float,
) -> tuple[bool, float | None]:
    """ISI refractory-violation test (port of auto_curate criterion 3)."""
    my = np.where(spike_temps_all == clu)[0]
    if my.size == 0:
        return True, None
    st = np.sort(spike_times_all[my])
    n = st.size
    if n <= 1:
        return True, None
    t = st[-1] - st[0]
    if t <= 0:
        return True, None
    lam = n / t
    n_viol = int(np.sum(np.diff(st) < REFRACTORY_PERIOD))
    expected = 2.0 * REFRACTORY_PERIOD * lam * n
    if expected <= 0:
        return True, None
    viol_rate = n_viol / expected
    return (viol_rate < thresh), viol_rate


def _responsive(
    cfg, day, rec, tower, np_num, clu, gflag, grouped_rec_name, clu_wf,
) -> bool:
    """Responsiveness + waveform validity (port of auto_curate criterion 4)."""
    # Degenerate waveform (single element) => not responsive.
    if clu_wf is not None and np.asarray(clu_wf).size == 1:
        return False
    rd_file = raster_data_filename(
        cfg.data_root, day, rec, tower, np_num, clu, gflag,
        grouped_rec_name=grouped_rec_name, ks_version=cfg.ks_version,
        ext=".h5", path_cfg=cfg.paths,
    )
    if not rd_file.exists():
        # Mirrors MATLAB: no raster file => responsiveness check is skipped (pass).
        return True
    try:
        with h5py.File(rd_file, "r") as f:
            if "spike_clu" not in f:
                return True
            any_spikes = any(f["spike_clu"][k].size > 0 for k in f["spike_clu"])
            return bool(any_spikes)
    except Exception:
        return True


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def _neighbor_clus(max_site: np.ndarray, clu: int) -> list[int]:
    """1-indexed clusters sharing clu's max site (matches compute_isolation)."""
    if clu - 1 >= len(max_site):
        return []
    site = max_site[clu - 1]
    idx = np.where(max_site == site)[0]
    return [int(i + 1) for i in idx if i != (clu - 1)]


def _load_sortdata(path: Path) -> tuple[list[dict] | None, np.ndarray | None]:
    """Load SortData frames (Unit/Noise per window) + the cluster waveform.

    Reads the Python .h5 schema (frame_XXXX groups). Returns (frames, clu_wf) or
    (None, None) if the file is missing.
    """
    if not path.exists():
        return None, None
    frames: list[dict] = []
    clu_wf = None
    with h5py.File(path, "r") as f:
        n = int(f.attrs.get("n_frames", 0))
        for i in range(n):
            grp = f.get(f"frame_{i:04d}")
            if grp is None:
                frames.append({})
                continue
            fr: dict = {}
            if "unit" in grp:
                fr["unit"] = np.asarray(grp["unit"][()], dtype=float)
            if "noise" in grp:
                fr["noise"] = np.asarray(grp["noise"][()], dtype=float)
            if clu_wf is None and "clu_wf" in grp:
                clu_wf = np.asarray(grp["clu_wf"][()])
            frames.append(fr)
    return frames, clu_wf


def _load_isi_source(
    cfg, day, rec, tower, np_num, gflag, ks_dir,
) -> tuple[np.ndarray, np.ndarray, set[int] | None]:
    """Spike times (s) + 1-indexed cluster IDs for the ISI test.

    Prefers NPclu (drift-corrected; h5 then mat) as auto_curate.m does; falls back
    to raw KS spike_times.npy / spike_clusters.npy (clu+1) when NPclu is absent.
    Returns (times_s, clu_1indexed, sub_clus or None).
    """
    npclu_h5 = npclu_filename(cfg.data_root, day, rec, tower, np_num, gflag,
                              ext=".h5", path_cfg=cfg.paths)
    npclu_mat = npclu_filename(cfg.data_root, day, rec, tower, np_num, gflag,
                               ext=".mat", path_cfg=cfg.paths)
    if npclu_h5.exists():
        with h5py.File(npclu_h5, "r") as f:
            st = np.asarray(f["spike_times"][()], dtype=float)
            clu = np.asarray(f["cluster_ids"][()]).astype(int)  # already 1-indexed
        return st, clu, None
    if npclu_mat.exists():
        d = load_mat(npclu_mat)
        npclu = np.atleast_2d(d.get("NPclu"))
        st = npclu[:, 0].astype(float)
        clu = npclu[:, 1].astype(int)  # 1-indexed
        ci = d.get("Clu_info")
        sub = set(np.atleast_2d(ci)[:, 0].astype(int).tolist()) if ci is not None else None
        return st, clu, sub
    # Fallback: raw KS output.
    st_samp = np.load(ks_dir / "spike_times.npy").astype(float).ravel()
    clu0 = np.load(ks_dir / "spike_clusters.npy").astype(int).ravel()
    fs = _ks_fs(ks_dir)
    return st_samp / fs, clu0 + 1, None


def _ks_fs(ks_dir: Path) -> float:
    """Sampling rate from params.py (default 30 kHz)."""
    pp = ks_dir / "params.py"
    if pp.exists():
        for line in pp.read_text().splitlines():
            if line.strip().startswith("sample_rate"):
                try:
                    return float(line.split("=")[1])
                except (IndexError, ValueError):
                    pass
    return 30000.0


def _write_unit_iso(path: Path, unit_iso: int) -> None:
    """Write the isolation verdict back onto every SortData frame's attrs."""
    with h5py.File(path, "a") as f:
        n = int(f.attrs.get("n_frames", 0))
        for i in range(n):
            grp = f.get(f"frame_{i:04d}")
            if grp is not None:
                grp.attrs["unit_iso"] = unit_iso
