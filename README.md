# World depth build

Portable Windows pipeline for global bathymetry: source-valued soundings,
smoothed contours and depth-area polygons, exported as vector PMTiles and an
offline MapBundle. Run from ordinary PowerShell; no WSL or Docker is required.

The current release completed on **25 November 2026**. The MapBundle is
`work/output/world-depth.mapbundle` (4,553,419,308 bytes); standalone tiles are
`work/state/store/bundle/vector.pmtiles`. Checksums and validation counts are in
[reports/world-release.json](reports/world-release.json). The combined nautical
product belongs to the sibling `nautical-charts` project.

## Run, monitor and stop

Keep `seascape-world` beside the immutable `seascape-data` archive. Drive letters
can change; keep paths free of spaces. From this folder:

```powershell
# Diagnose runtime, support data and every raw asset without starting a build.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Check-Environment.ps1

# Build or resume. A completed release is checked and reused.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -ParallelShards 8

# In another window:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Status.ps1 -Watch
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Stop.ps1

# Collect bounded logs/reports if startup or processing fails.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Collect-Diagnostics.ps1
```

All operator scripts accept `-WorkDir` for an isolated build directory. Use the
same directory for starting, monitoring and stopping. `Start-World.ps1` also
accepts `-Foreground`, `-Cores`, `-MemoryGB`, and `-DiagnoseOnly`.
`-ParallelShards 0` selects conservative automatic sizing; eight is the default.
Live RAM and disk admission checks can reduce active concurrency.

Never run two controllers against one work directory. Resume with the same
command after interruption. Do not delete checkpoints or change recipes to
work around a fingerprint error; use a fresh `-WorkDir` for changed builds.
Logs are under `work/logs`; `work/status.json` records the current phase.

## Layout

| Location | Purpose |
|---|---|
| `tools/` | Portable adapters, preflight, preparation, controller, assembly, validation and packaging. |
| `repo/pipelines/` | Shared bathymetry algorithms and source processing. Raster helpers remain where vector modules import them. |
| `repo/sources/` | Source recipes, datum references and source research catalog. |
| `repo/style/chart-overlay.json` | Offline portrayal used by packaging. |
| `validation/` | Reusable regression tests; generated runs are ignored by Git. |
| `source-archive/baltic-tools/assets/` | Required font glyphs and license, retained at the release packaging path. |
| `source-archive/native-runtime-build/tippecanoe/` | Patched encoder source, licenses and Windows index-I/O regression source. |
| `reports/` | Runtime pins, water-domain policy, release evidence and historical recovery provenance. |
| `runtime/` | Private Python, GDAL, Cygwin encoder and PMTiles tools; kept locally, ignored by Git. |
| `support/` | Pinned coastline, water masks and four datum surfaces; large data is ignored by Git, small provenance metadata is tracked. |
| `work/` | Production plan, 4,465 shard receipts, assembly checkpoints, output and logs; kept locally, ignored by Git. |
| `../seascape-data/` | Immutable raw inputs and `manifest.sqlite`; never modified by cleanup or processing. |

A Git checkout supplies source, tests and small metadata. Offline builds also
need the existing `runtime`, `support` data and sibling raw archive. Preserve
`work` to reuse the current build. `tools/prepare_support.py` and
`tools/prepare_datums.py` are explicit online provisioning helpers, never called
by the offline launcher. Coastline conversion requires the approved sibling
nautical coastline contract.

## Depth contract

- Stored zooms end at 13; viewers may overzoom.
- Contours through z10: 5, 30, 50, 100, 200, 300, 400, 500 m. From z11 add 2, 10 and 20 m.
- Soundings retain unblurred source-mosaic values. No contours or soundings deeper than 500 m; exactly 500 m remains.
- Fills: 0–5 m `#BDE1F6`, 5–30 m `#DDF0FB`, deeper known water white; contours `#42ACCA`.
- Land and unknown depths are transparent. Include seas and source-supported large lakes; default lake area floor is 100 km².
- Smoothing uses shallow/deep Gaussian sigma 1.5/4, mask sigma 1, two shared-boundary Chaikin passes and topology/shoal guards. Pond filling is disabled.

Preparation freezes the source plan. Independent halo-aware shards publish
owned z8–13 tiles and coarse geometry. Assembly creates disjoint z0–7 overviews,
merges with bounded fan-in, deduplicates payloads, validates all zoom contexts,
then CRC-checks and checksums the MapBundle. Saved high-zoom tiles are not
decoded and re-encoded during assembly.

## Development checks

```powershell
.\runtime\python\python.exe .\validation\run_checks.py
# Optional real-source and two-shard integration checks:
.\runtime\python\python.exe .\validation\run_checks.py sources integration
```

See [validation/README.md](validation/README.md) for individual checks.
Fingerprints include production code, recipes, portrayal, policies, datum
metadata and the raw archive index. Text line endings are normalized for Git
checkouts. An exact compatibility record permits the completed release to
retain its original plan and receipts after cleanup; later code/input changes
still require a fresh work directory.

Git lives at the kit root and retains the upstream history. Our maintained
Windows kit is published from `local/chart-overlay` in our own fork;
see [FORK-WORKFLOW.md](FORK-WORKFLOW.md) for Desktop fork behavior, remote
protection and verification. The root [LICENSE](LICENSE) preserves the upstream
BSD terms; separately licensed encoder/source components retain their notices.

Commit `45307f6`
preserves the portable tree before cleanup. The original index, staged/unstaged
patches and an upstream bundle are also in `work/git-history`. Removed legacy
source remains available in that baseline commit.

The 27 November cleanup moved retired files to the sibling recovery directory
`../seascape-world-retired-20261127` after automatic approval review rejected
bulk permanent deletion. This removed them from the active kit without
reclaiming disk space. Historical reports describe paths present when written;
[reports/repository-cleanup.json](reports/repository-cleanup.json) records the
retirement list and verification. No production work or raw inputs were retired.
