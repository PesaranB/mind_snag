"""Stage 0: SpikeGLX CatGT pre-sort conditioning (opt-in).

Runs CatGT on raw SpikeGLX data BEFORE Kilosort to filter, phase-shift-correct
(`-tshift`), global-demux/CAR (`-gblcar`), optionally artifact-fix (`-gfix`), and
extract sync-edge times (`-xd`/`-xa`). Output is a conditioned `*_tcat.imec*.ap.bin`
that Kilosort then sorts with `do_CAR=False` (see KilosortConfig).

Disabled by default (`cfg.catgt.enabled is False`) — when off, this is a no-op and
the pipeline behaves exactly as before.

CatGT is the SpikeGLX C++ tool (Karsh/Janelia). It has no host-PATH install in the
lab; the only build is inside the geffenlab `as-nidq` Docker image at
`/opt/CatGT/CatGT-linux/` (launched via `runit.sh`, which sets LD_LIBRARY_PATH).
Point `cfg.catgt.runit_path` at that launcher (in-container) or at an extracted
copy. This module shells out exactly as geffenlab's `/opt/code/catgt.py` does.

The command levers mirror the geffenlab production recipe (traced from an AD028
`tcat.imec0.ap.meta` `catGTCmdline0`), with two deliberate differences for general
rigs: `-tshift` is ADDED (geffenlab omits it; it closes the multiplex phase-shift
gap KS4 lacks), and `-xd`/`-xa` MUST be set per rig (the AD-mouse NIDQ map is wrong
for e.g. Troopa).

STATUS: wired but UNTESTED end-to-end (no CatGT run executed yet). The CatGT flag
construction follows the traced command; the raw-run/gate path resolution below
encodes mind_snag's SpikeGLX layout assumption and should be validated on the first
real run (see catgt_integration_plan.md §4).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
from pathlib import Path

import numpy as np

from mind_snag.config import MindSnagConfig

logger = logging.getLogger(__name__)


def nidq_weights_sidecar(
    cfg: MindSnagConfig, day: str, run: str, gate: int, np_num: int,
) -> Path:
    """Path to the CatGT/TPrime-supplied AP->NIDQ linear weights (option a).

    Written next to the CatGT output; read by extract_spikes when catgt.enabled,
    replacing the procSpikeglxMetadata-sourced ``ap_meta.nidq_drift_model_weights``.
    The NIDQ->rec (ROS fiducial) leg is unchanged.
    """
    out_bin = catgt_output_bin(cfg, day, run, gate, np_num)
    return out_bin.parent / "nidq_drift_model_weights.json"


def supply_ap_nidq_weights(
    cfg: MindSnagConfig, day: str, run: str, gate: int, np_num: int,
) -> np.ndarray | None:
    """Fit AP->NIDQ linear weights [intercept, slope] from CatGT sync edges (option a).

    Reproduces procSpikeglxMetadata.m: match the imec-AP SY-sync up-crossings against
    the NIDQ/OneBox sync up-crossings (both extracted by CatGT to .xd_*.txt, one edge
    time in seconds per line) and least-squares fit. NIDQ is the master timebase, so
    the convention matches extract_spikes: ``t_nidq = w[0] + w[1] * t_ap``.

    For purely-linear AP<->NIDQ (constant clock ratio) this equals what TPrime would
    produce; TPrime (cfg.catgt.tprime_path) is the more-general fallback for piecewise
    drift / multi-segment offsets (see _ct_offsets.txt) — not needed for a single
    linear leg. Returns the weights, or None if the edge files can't be matched.

    NOTE (validate on first run): assumes CatGT .xd_*.txt = one rising-edge time in
    seconds per line, and the imec SY file matches ``*.ap.xd_*.txt`` while the NIDQ/
    OneBox sync matches ``*.obx.xd_*.txt`` / ``*.nidq.xd_*.txt``.
    """
    out_bin = catgt_output_bin(cfg, day, run, gate, np_num)
    cg_dir = out_bin.parent
    # imec SY edges (digital, ch384). NIDQ/OneBox sync may be digital (xd) OR analog
    # (xa) depending on the rig — Troopa's is analog (NIDQ analog ch1), geffenlab's
    # is digital (OneBox). Glob both.
    ap_files = sorted(cg_dir.glob("*.ap.xd_*.txt"))
    ni_files = []
    for pat in ("*.nidq.xa_*.txt", "*.nidq.xd_*.txt", "*.obx.xa_*.txt", "*.obx.xd_*.txt"):
        ni_files = sorted(cg_dir.parent.rglob(pat))
        if ni_files:
            break
    if not ap_files or not ni_files:
        logger.warning(
            "CatGT sync-edge files not found (ap=%s, nidq=%s); cannot supply "
            "AP->NIDQ weights. extract_spikes will fall back to ap_meta.",
            bool(ap_files), bool(ni_files),
        )
        return None

    # CatGT may emit several xa/xd files (e.g. an empty strict-duration one plus the
    # auto sync). Pick the file with the MOST edges on each side; return its name too
    # so the sidecar records the actual file used.
    def _most_edges(files):
        best, best_f, best_n = np.array([]), None, -1
        for f in files:
            try:
                a = np.loadtxt(f).ravel()
            except Exception:
                a = np.array([])
            if a.size > best_n:
                best, best_f, best_n = a, f, a.size
        return best, best_f

    t_ap, ap_file = _most_edges(ap_files)
    t_ni, ni_file = _most_edges(ni_files)
    n = min(t_ap.size, t_ni.size)
    if n < 2:
        logger.warning("Too few matched sync edges (%d) to fit AP->NIDQ weights.", n)
        return None
    slope, intercept = np.polyfit(t_ap[:n], t_ni[:n], 1)
    w_nidq = np.array([intercept, slope])  # extract_spikes: t_nidq = w[0] + w[1]*t_ap

    sidecar = nidq_weights_sidecar(cfg, day, run, gate, np_num)
    sidecar.write_text(json.dumps({
        "nidq_drift_model_weights": w_nidq.tolist(),
        "n_sync_edges": int(n),
        "source": "catgt_sync_edges_linear_fit",
        "ap_edge_file": ap_file.name if ap_file else None,
        "nidq_edge_file": ni_file.name if ni_file else None,
    }, indent=2))
    logger.info("Supplied AP->NIDQ weights %s from %d sync edges -> %s",
                w_nidq.tolist(), n, sidecar)
    return w_nidq


def catgt_output_bin(
    cfg: MindSnagConfig, day: str, run: str, gate: int, np_num: int,
) -> Path:
    """Path to the CatGT-conditioned AP binary for a run.

    CatGT writes `<dest>/catgt_<run>_g<gate>/<run>_g<gate>_imec<P>/<run>_g<gate>_tcat.imec<P>.ap.bin`.
    Shared by run_catgt (writer) and run_kilosort4 (reader) so the two agree.
    """
    dest = cfg.data_root / day / cfg.catgt.dest_subdir
    p = np_num - 1
    rg = f"{run}_g{gate}"
    return dest / f"catgt_{rg}" / f"{rg}_imec{p}" / f"{rg}_tcat.imec{p}.ap.bin"


def build_catgt_command(
    cfg: MindSnagConfig, raw_dir: Path, run: str, gate: int, trigger: int,
    prb: int, dest: Path,
) -> list[str]:
    """Construct the CatGT flag list (without the binary/`CatGT` token).

    Flag set mirrors the traced geffenlab recipe; toggled/parameterised by CatgtConfig.
    Returned as args to be appended to the CatGT binary (run_catgt invokes the binary
    directly with LD_LIBRARY_PATH rather than via runit.sh, which is brittle off-host).
    """
    c = cfg.catgt
    flags = [
        f"-dir={raw_dir}",
        f"-run={run}",
        f"-g={gate}",
        f"-t={trigger}",
        "-prb_fld",
        "-ap",
        f"-prb={prb}",
    ]
    if c.apfilter:
        flags.append(f"-apfilter={c.apfilter}")
    if not c.tshift:
        # tshift (multiplex phase-shift correction) is CatGT DEFAULT-ON; the flag is
        # the negative. Only emit it to DISABLE. Running CatGT thus closes the
        # phase-shift gap automatically (KS4 alone has no equivalent).
        flags.append("-no_tshift")
    if c.gblcar:
        flags.append("-gblcar")
    if c.gfix:
        flags.append(f"-gfix={c.gfix}")
    # Extracting from a stream requires that stream's process flag (-ap already set;
    # NIDQ needs -ni, OneBox needs -ob). Infer from the js field of xd/xa (0=NI,1=OB,2=AP).
    js_used = {s.split(",", 1)[0] for s in (c.xd, c.xa) if s}
    if "0" in js_used and "-ni" not in flags:
        flags.append("-ni")
    if "1" in js_used and "-ob" not in flags:
        flags.append("-ob")
    if c.xd:
        flags.append(f"-xd={c.xd}")       # rig-specific; empty ⇒ no sync extracted
    if c.xa:
        flags.append(f"-xa={c.xa}")
    if c.extra_flags:
        flags.extend(c.extra_flags.split())
    flags.append(f"-dest={dest}")
    flags.append("-out_prb_fld")
    return flags


def run_catgt(
    cfg: MindSnagConfig,
    day: str,
    recs: list[str],
    tower: str,
    np_num: int,
    grouped: bool,
) -> list[Path]:
    """Run CatGT on each recording's raw SpikeGLX data. No-op if not enabled.

    Returns the list of conditioned `*_tcat.*.ap.bin` paths (empty if disabled).
    """
    if not cfg.catgt.enabled:
        logger.info("CatGT stage disabled (cfg.catgt.enabled=False); skipping.")
        return []

    if not cfg.catgt.xd and not cfg.catgt.xa:
        logger.warning(
            "CatGT enabled but no -xd/-xa sync extraction configured. The "
            "AP->NIDQ alignment leg will NOT be supplied by CatGT/TPrime; set "
            "cfg.catgt.xd for this rig's sync/SY wiring (see catgt_integration_plan.md)."
        )

    # cfg.catgt.runit_path points at .../CatGT-linux/runit.sh; we invoke the CatGT
    # binary in that same dir DIRECTLY with LD_LIBRARY_PATH (runit.sh is brittle
    # off-host — its loader/cwd assumptions give exit 127).
    cgdir = Path(cfg.catgt.runit_path).parent
    binary = cgdir / "CatGT"
    if not binary.exists():
        raise FileNotFoundError(
            f"CatGT binary not found at {binary}. Point cfg.catgt.runit_path at the "
            "SpikeGLX CatGT-linux launcher (its dir must contain the CatGT binary + links/)."
        )
    env = {**os.environ, "LD_LIBRARY_PATH": f"{cgdir}/links:{cgdir}/libs:"
           + os.environ.get("LD_LIBRARY_PATH", "")}

    raw_dir = cfg.data_root / day / "spikeglx_data"
    dest = cfg.data_root / day / cfg.catgt.dest_subdir
    dest.mkdir(parents=True, exist_ok=True)

    outputs: list[Path] = []
    prb = np_num - 1
    for rec in recs:
        run, gate = _resolve_run_gate(raw_dir, rec)
        flags = build_catgt_command(cfg, raw_dir, run, gate, 0, prb, dest)
        cmd = [str(binary), *flags]
        logger.info("Running CatGT for rec %s: %s", rec, " ".join(cmd))
        result = subprocess.run(cmd, check=False, cwd=str(dest), env=env)
        if result.returncode != 0:
            raise RuntimeError(
                f"CatGT exited with code {result.returncode} for rec {rec}. "
                f"See {dest}/CatGT.log."
            )
        out_bin = catgt_output_bin(cfg, day, run, gate, np_num)
        if not out_bin.exists():
            raise FileNotFoundError(f"Expected CatGT output not found: {out_bin}")
        outputs.append(out_bin)
        logger.info("CatGT output: %s", out_bin)

        # Option (a): supply the AP->NIDQ weights from the CatGT sync edges, so
        # extract_spikes uses them instead of the procSpikeglxMetadata ap_meta field.
        # (The NIDQ->rec ROS-fiducial leg, rec_drift_model_weights, is untouched.)
        if cfg.catgt.xd:
            supply_ap_nidq_weights(cfg, day, run, gate, np_num)
    return outputs


def _resolve_run_gate(raw_dir: Path, rec: str) -> tuple[str, int]:
    """Resolve a SpikeGLX (run, gate) for a mind_snag rec id from the layout.

    mind_snag SpikeGLX dirs look like `rec003_g0/rec003_g0_imec0/...`. We treat
    `rec<rec>` as the run and read the gate from the `_g<N>` suffix of the matching
    folder (default gate 0). NOTE: validate against the real layout on first run —
    multi-gate runs (e.g. Troopa rec003_g0..g10) may need explicit gate selection.
    """
    run = f"rec{rec}"
    gate = 0
    matches = sorted(raw_dir.glob(f"{run}_g*"))
    if matches:
        suffix = matches[0].name.split("_g")[-1]
        try:
            gate = int(suffix)
        except ValueError:
            gate = 0
    return run, gate
