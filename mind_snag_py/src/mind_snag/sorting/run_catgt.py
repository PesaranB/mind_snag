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

import logging
import subprocess
from pathlib import Path

from mind_snag.config import MindSnagConfig

logger = logging.getLogger(__name__)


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
    """Construct the CatGT invocation: [runit_path, '<CatGT flag string>'].

    Flag set mirrors the traced geffenlab recipe; toggled/parameterised by CatgtConfig.
    """
    c = cfg.catgt
    flags = [
        "CatGT",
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
    if c.tshift:
        flags.append("-tshift")          # ADDED vs geffenlab — phase-shift correction
    if c.gblcar:
        flags.append("-gblcar")
    if c.gfix:
        flags.append(f"-gfix={c.gfix}")
    if c.xd:
        flags.append(f"-xd={c.xd}")       # rig-specific; empty ⇒ no sync extracted
    if c.xa:
        flags.append(f"-xa={c.xa}")
    if c.extra_flags:
        flags.extend(c.extra_flags.split())
    flags.append(f"-dest={dest}")
    flags.append("-out_prb_fld")
    return [c.runit_path, " ".join(flags)]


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

    runit = Path(cfg.catgt.runit_path)
    if not runit.exists():
        raise FileNotFoundError(
            f"CatGT runit.sh not found at {runit}. Point cfg.catgt.runit_path at the "
            "SpikeGLX CatGT-linux launcher (geffenlab as-nidq image or an extracted copy)."
        )

    raw_dir = cfg.data_root / day / "spikeglx_data"
    dest = cfg.data_root / day / cfg.catgt.dest_subdir
    dest.mkdir(parents=True, exist_ok=True)

    outputs: list[Path] = []
    prb = np_num - 1
    for rec in recs:
        run, gate = _resolve_run_gate(raw_dir, rec)
        cmd = build_catgt_command(cfg, raw_dir, run, gate, 0, prb, dest)
        logger.info("Running CatGT for rec %s: %s", rec, " ".join(cmd))
        result = subprocess.run(cmd, check=False, cwd=str(dest))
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
