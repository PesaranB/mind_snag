# Team Memory — mind_snag

Neuropixel spike sorting/curation pipeline (mind_snag -> Kilosort4/CatGT). Durable facts about sorting/artifact-rejection pipeline behavior.

Holds facts true for *anyone* working here — project state, data/pipeline discoveries, conventions not yet captured in `CLAUDE.md`, references. **User-specific** preferences and feedback stay in each person's private per-home memory (`$HOME/.claude/projects/<slug>/memory/`), not here.

**Conventions:** one file per fact; frontmatter carries `author:` + `original_date:`. Add a pointer line below when you create a fact file. Never rewrite another author's file in place — append a `Revised-by: <user> <date>` line and edit beneath it.

## Index

### Project

- [mind-snag-no-artifact-rejection](mind-snag-no-artifact-rejection.md) — Bare mind_snag->KS4 does no waveform-level artifact/microphonic rejection; KS4 artifact_threshold is off (inf) by default; relies on downstream curation · _bijan, 2026-08-02_
- [catgt-gfix-artifact-rejection](catgt-gfix-artifact-rejection.md) — CatGT -gfix is the real pre-sort transient-artifact rejecter; mind_snag branch default 0.4,0.1,0.02; too-low amp silently eats real spikes · _bijan, 2026-08-02_
