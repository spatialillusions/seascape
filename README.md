# Bathymetry generation: portable Windows kit

**Combined world release completed, 26 November 2026:** [nautical-depth-world.mapbundle](../nautical-charts/output/nautical-depth-world.mapbundle) now includes the new nautical planet and this unchanged depth release. See the [combined release handover](../nautical-charts/WORLD-RELEASE.md) for validation, offline viewing and repeatable OSM refresh commands.


<!-- planet-completion -->
**Full planet completed, 25 November 2026.** The validated overlay is [world-depth.mapbundle](work/output/world-depth.mapbundle) (4.24 GiB). The standalone vector archive is [vector.pmtiles](work/state/store/bundle/vector.pmtiles). Both contain the agreed depth overlay through stored zoom 13; land remains transparent. See [release/validation summary](reports/world-release.json).

No further conversion on the other computer is needed for this build. Keep the disk folders together for future development. `Start-World.ps1` can verify the existing completed release; `Status.ps1` reports completion. The startup/recovery instructions below remain available for future builds. The background input-handle repair is installed and tested.
<!-- /planet-completion -->

Post-release cleanup removed 13.78 GB of the abandoned global GeoJSON spool and three obsolete assembly test runs. Source code, raw data, current outputs, production checkpoints and regression fixtures remain; see [cleanup record](reports/post-release-cleanup.json). The requested OSM refresh and combined MapBundle pipeline are described in the [nautical integration handoff](reports/nautical-integration-handoff.md).

**Background merge recovery, 25 November 2026:** all 4,465 preparation jobs and 341 overview archives completed. The first merge batches then failed because a Windows background process supplied an invalid standard-input handle; PMTiles' modernc dependency panicked with `no console`. The portable process adapter now supplies a valid `NUL` input by default, preserving explicit pipes/files, and the launcher does so for preflight/controller startup too. Eight actual failed batches were replayed in detached background mode; 12,360 compressed tile payloads matched their sources exactly. Background cluster/verify, validation and MapBundle packaging also passed. Geometry checkpoints and their recipe are unchanged. See [background recovery](reports/headless-recovery.json) and [tests](reports/headless-recovery-tests.json).

**Overview precision recovery:** preparation of Arctic cell `4-3-3` failed inside GEOS precision reduction (`TopologyException: side location conflict`). The overview exporter now retains the valid full-precision geometry if that size-reduction operation fails, rather than dropping a band or removing an island hole. Ordinary geometry follows the original path unchanged; soundings and completed z8–13 archives are unchanged. Successful preparation checkpoints are preserved. See [precision recovery](reports/precision-recovery.json) and [regression tests](reports/precision-recovery-tests.json). Resume with the same Start command below.

**Assembly update, 24 November 2026:** all **4,465 planet shards** have finished. The Windows controller now uses resumable parallel overview preparation and encoding, bounded direct PMTiles merges, parallel validation of unique payloads in every zoom context, and checkpointed packaging. It does not decode/re-encode the finished z8–13 tiles. The former global z0–7 GeoJSON job is bypassed. See [assembly upgrade](reports/assembly-upgrade.json) and [regional integration tests](reports/assembly-tests.json).

**Scheduling update, 19 November 2026:** the launcher now defaults to **8 parallel shards**. All **282 completed planet shards** were checksummed and preserved while migrating the scheduling-only fingerprint. Depth processing and tile generation are unchanged. See [scheduling update](reports/parallel-shards-update.json) and [eight-worker/resume test](reports/parallel-shards-tests.json).

**Recovery update, 18 November 2026:** Tippecanoe failed reading its temporary sort index (`pread(index): Permission denied`, exit 114) after shard 4-15-3 had finished depth processing. The Cygwin encoder now uses serialized, chunked synchronous index I/O with partial-transfer handling and bounded retries; CPU sorting and geometry algorithms are unchanged. The actual shard was re-encoded and all 214,042 tile payloads match a successful old-encoder replay byte-for-byte. All expected feature IDs and the depth profile passed; all 14,565 source soundings were re-audited with zero value error. The failed shard is recovered: **91 / 4,465 complete; 4,374 pending**. Original 90 outputs and raw data are preserved. See [encoder recovery](reports/encoder-recovery.json) and [tile equivalence](reports/encoder-tile-equivalence.json). The original error did not recur on this host; controlled I/O tests cover transient/permanent permission errors and 4/30-thread unlinked-index access. Resume normally on the build computer.

**Recovery update, 13 November 2026:** 78 of 4,465 planet shards are complete and preserved; 4,387 remain. A Windows read-lock on status.json could abort the controller. Status publication now uses unique temporary files and bounded sharing-lock retries; a locked progress report no longer aborts depth processing. Status.ps1 reads with delete sharing. Completion receipts remain strict. The deep shortcut's coverage test now handles micrometre-scale Mercator rounding and checks actual land geometry rather than continental bounding boxes. A land-only shortcut now runs before mosaic construction, respecting selected surveyed lakes. Both shortcuts and real Windows locks were tested, together with a normal two-shard stop/resume/package run. See [recovery](reports/status-skip-recovery.json), [lock/coverage tests](reports/status-and-skip-tests.json) and [worker shortcut tests](reports/skip-worker-tests.json). The planet has not been restarted on this computer; resume on the larger machine.

**Recovery update, 12 November 2026:** the planet run completed source preparation and one of 4,465 shards, then three workers failed because Windows `\\?\` scratch-path prefixes were not translated for Bash/GDAL. The adapter is fixed and tested against the actual prepared GEBCO input and a two-shard run with extended paths forced. All 6,612 prepared files needed by pending shards were found; the completed shard was checksummed and preserved. Resume with the ordinary Start-World command on the build computer. See [recovery report](reports/namespace-recovery.json), [real-source regression](reports/windows-namespace-regression.json) and [extended-path integration](reports/namespace-integration.json). Original metadata/code is backed up under `validation\windows-namespace\before`. The planet was not restarted on the preparation computer.

This kit builds smoothed depth contours, depth-area polygons and source-valued soundings as vector PMTiles and MapBundle. It runs on Windows 11 x64 with portable tools; no WSL, Docker, installation, administrator account or network connection is required.

The full-planet depth conversion has **not** been completed or benchmarked. The previous Baltic run remains stopped. Native regional/cartographic tests and bounded shard tests are preserved; the planet's duration, peak working set and final size remain unmeasured.

## Disk layout and drive letters

Keep these folders beside one another on the attached disk:

```text
<drive>:\seascape-world\    code, portable runtime, support data, build work
<drive>:\seascape-data\     immutable raw bathymetry and manifest.sqlite
```

The operational scripts discover their root from their own location. **The disk does not need to be D:**. The commands below use **J:** as an example; use the drive assigned on your computer. Keep the folder names and use paths without spaces. Historical D:/E: paths in provenance and archived development scripts are records, not active build locations.

`preflight.json` is a generated report, **not configuration**. Do not edit its paths. Each new check records the actual kit root, Python, raw archive and runtime locations. The archive resolver maps old recorded raw paths to the current sibling `seascape-data` folder. Output manifests use relative paths.

## Start on the offline computer

Open ordinary Windows PowerShell and run:

```powershell
Set-Location J:\seascape-world
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -DiagnoseOnly
```

This saves diagnostics and checks the private runtime, GDAL formats, canonical coastline checksum, four datum surfaces, bundled resources and every archived file's presence/size. It does **not** start conversion. Successful status is `diagnostics_passed`. Preflight prints a heartbeat while it runs; details are saved under `work\logs` from startup onward.

Then start conversion:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1
```

The launcher confirms that the controller has actually reached its startup checkpoint. A PID alone is no longer treated as proof of startup. Early child failures produce a nonzero exit, a readable Windows exit code and saved errors. Keep the machine awake and the drive connected.

The default is **8 parallel shards**. Set `-ParallelShards 12` to request twelve, or `-ParallelShards 0` to restore conservative automatic sizing (approximately one shard per four cores and 24 GiB). The automatic mode uses `-Cores` (default 24, clamped to available cores) and `-MemoryGB` (default 112, clamped to 85% of physical RAM). An explicit positive shard count overrides that sizing heuristic; these options are not Windows hard resource limits. Per-tool thread limits remain unchanged. Start or resume with eight:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -ParallelShards 8
```

The controller still checks live available RAM (more than 8 GiB before admitting another shard), estimated active scratch space and the 64 GiB disk reserve. Those checks can keep the active count below the requested limit. `work/status.json` records `parallel_shards`; `work/logs/controller.log` records `SHARD_SCHEDULER` with the selected limit. Stop and restart with a different `-ParallelShards` value to change concurrency; this argument alone does not change the frozen code fingerprint or discard progress. Never launch a second controller for the same work folder.

### Resume the completed planet shards through assembly

After reconnecting the disk to the build computer, open PowerShell in its `seascape-world` folder and run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -ParallelShards 8
```

In a second window, from the same folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Status.ps1 -Watch
```

No configuration or drive-letter edits are needed. The controller first checks the saved shard files; the monitor reports `saved shards checked`. It then resumes assembly checkpoints. Preparation and encoding use up to eight independent worker processes. Merges and payload-validation batches also run in parallel. Deduplicating and writing the final archive/mapbundle remain largely constrained by sequential disk I/O; low CPU usage during those stages is expected.

The assembly monitor reports the current step, completed/total jobs, active job names and free disk. Packaging additionally reports bytes copied, CRC-checked and checksummed. Logs are `work/logs/assembly-<job>.log`; the controller log records top-level failures. A stage's percentage measures that stage's jobs, not remaining elapsed time; jobs differ in cost.

Assembly has six stages:

1. Prepare generalized low-zoom geometry independently for each saved source shard, using the approved coastline and selected-lake mask. Cached FlatGeobuf files have spatial indexes. Empty land shards need no shoreline work. A common projected precision grid and removal of collinear vertices reduce coordinate volume without independent movement of shared boundaries. Source-valued sounding coordinates/values are retained before normal tile encoding.
2. Encode **341 disjoint overview jobs**: 85 individual z0–3 tiles and 256 z4-owned subtrees through z7. Each reads intersecting cached inputs and retains only its owned output addresses, including proper render buffers. Overview tiles have an explicit 8 MiB encoding ceiling to give complex world/archipelago tiles headroom; the pipeline still refuses any as-needed dropping, band coalescing or detail reduction. The existing z8–13 archives and their encoding settings remain immutable.
3. Merge encoded tiles with a maximum fan-in of 32, in parallel batches and multiple levels. This stays below Windows command-line limits, rejects duplicate tile addresses and checks addressed-tile counts. There is no MBTiles intermediary or geometry re-encoding.
4. Deduplicate identical tile payloads globally, including anonymous white-water tiles, and verify the PMTiles archive.
5. Traverse PMTiles directory runs without expanding all logical tiles; validate each unique payload once against every zoom where it is used. Independent batches run in parallel and preserve the agreed depth, contour-level and anonymous-white-water checks.
6. Create and CRC-check the overlay-only MapBundle, then checksum it and publish `work/output/manifest.json`.

Checkpoints are under `work/assembly/done`; prepared inputs, overview archives, merge batches and validation results are under `work/assembly`. Paths in requests/checkpoints are relative to `work`, so they survive moving the disk. Outputs are checksummed before reuse. Interrupted/unpublished jobs repeat; completed jobs and all finished source shards are reused. Do not manually delete `work/assembly` to restart. Use `Stop.ps1`, wait for owned build processes to exit, then run the same Start command. The old partial global GeoJSON scratch is retained for later cleanup, but is no longer an input.

`-Foreground` keeps the launcher attached and waits for the controller; detailed controller output still goes to `work\logs\controller.log`. This is useful for the next diagnostic attempt. The execution-policy override applies only to the launched PowerShell process.

## Progress, stop and resume

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Status.ps1 -Watch
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Stop.ps1
```

Status shows **5 / 128 shards completed**, percentage, active/pending cells and free GiB. The total is calculated from the real covering, not fixed at 128. Earlier phases show preflight, source preparation and planning; later phases show assembly. Shards differ in cost, so shard percentage is not an elapsed-time estimate. `Ctrl+C` closes only the progress view; a background conversion continues.

Run Start-World again to resume. Completed shards are checksummed and reused; the interrupted shard restarts. During source preparation, the interrupted source is prepared again. Do not change code/configuration during a planned build: frozen fingerprints prevent mixing results. If an update causes a fingerprint error, preserve the work folder and collect diagnostics rather than deleting receipts or raw data.

All operator scripts accept `-WorkDir` for a separate working directory without spaces. They must all use the same directory. `Check-Environment.ps1` is an alternative to `Start-World.ps1 -DiagnoseOnly`.

## If startup fails or nothing appears to run

Run this from the kit folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Collect-Diagnostics.ps1
```

Bring back the resulting `work\diagnostics\seascape-diagnostics-<timestamp>.zip`. It contains status/configuration reports, bounded log tails and available Windows application-error events. It contains no raw bathymetry, intermediate rasters or tile archives. The collector itself needs no Python runtime, so it can still run if Python fails to start.

| File under `work` | Purpose |
|---|---|
| `logs\startup-powershell.log` | Most recently completed PowerShell launch transcript, including failures before Python. |
| `logs\startup-powershell-<PID>.log` | Separate transcript per PowerShell process, safe for duplicate-start checks. |
| `logs\launcher.log` | Bootstrap, resolved paths, preflight heartbeat, controller command, confirmation and exit codes. |
| `logs\preflight.log` | Preflight stage markers, scientific imports, native GDAL and full check results. |
| `logs\controller.log` | Actual controller output and Python/native crash traces. Older kits used `work\controller.log`. |
| `logs\resolved-paths.json` | Actual root, work, Python, archive and private execution environment. |
| `logs\startup-error.json` / `logs\controller-error.json` | Timestamped startup failure or controller traceback, when applicable. |
| `logs\launcher-native-crash.log` | Native faults inside the launcher, when Python can capture them. |
| `logs\prepare-<source>.log` / `logs\shard-<cell>.log` | Preparation and shard detail. |
| `logs\assemble.log` | Join, deduplication, validation and packaging. |
| `status.json` | Current phase, counters and errors. |

Preflight reports are outputs. Editing them cannot fix a runtime path problem. Historical errors remain in append-only logs; check their timestamps against the latest attempt. A successful diagnostic check does not mean conversion has started. Completion requires phase `complete`, passed output validation and a final manifest.

## Verified depth-work shortcuts

- **Wholly deeper than 500 m:** after building the final priority-resolved mosaic, exact native-block maxima prove complete deep coverage over the core and all smoothing halos. Blur, contour generation and sounding selection are skipped. The result is anonymous **white ocean polygons**, whose identical tile payloads can be deduplicated. Source reads/mosaic construction are still necessary for that proof.
- **Land-only:** if the exact effective-water clip is empty, the worker skips mosaic construction as well as blur, contours and soundings. It publishes empty geometry and no stored tile payload, so land remains **transparent**. A selected surveyed lake prevents this classification.
- Exactly 500 m, unknown pixels, real coverage gaps, mapped islands or any shallower overlapping source take the normal path. Micrometre coordinate snapping resolves numerical tile seams only; native pixel validity and maxima remain exact.

Status shows `Depth work skipped: N deep-ocean stems; M land-only stems`. These counters describe actual shortcut use in this run, not a retroactive classification of earlier completed shards. Receipts store each proof and shard logs record `FAST_PATH` events. The first 78 shards recorded zero deep shortcuts; the old proof was too conservative because of numerical coverage seams and continent bounding boxes.

## Final outputs and storage

```text
work\output\world-depth.mapbundle
work\output\manifest.json
work\state\store\bundle\vector.pmtiles
work\state\chart-validation.json
work\source-sounding-audit.json
```

The pipeline normalizes one raw asset before extracting the next, freezes a global plan, builds independent halo-aware shards, retains the low-zoom overview geometry, joins disjoint archives, deduplicates identical payloads and packages a validated MapBundle. Derived source caches retire after their last planned consumer. Raw originals remain unchanged.

A strict proof skips blur/contours/soundings only where the final merged mosaic and all required halos are wholly known and deeper than 500 m. Exactly 500 m, nodata, incomplete coverage, islands or a shallow overlapping survey take the ordinary path. Ocean white geometry remains and identical payloads can be reused in PMTiles.

The scheduler reserves 64 GiB before starting a shard and monitors a 40 GiB emergency floor. It stops with resumable state if space is insufficient. Initially normalized source caches coexist until planning; final assembly needs additional joined/clustered/packaged copies. Current free space is **not a guarantee** that the planet will fit. The disk is exFAT; writable staging does not depend on hardlinks.

## Product contract

| Setting | Behavior |
|---|---|
| Maximum stored zoom | 13; closer display overzooms vectors. |
| Contours through z10 | 5, 30, 50, 100, 200, 300, 400, 500 m. |
| Contours from z11 | 2, 5, 10, 20, 30, 50, 100, 200, 300, 400, 500 m. |
| Cutoff | No contours/soundings deeper than 500 m; exactly 500 m remains. |
| Soundings | Unblurred, normalized source-mosaic values. |
| Fill | 0–5 m `#BDE1F6`; 5–30 m `#DDF0FB`; deeper known water white. |
| Contour colour | `#42ACCA`. These colours match the requested S-4 illustration; they are not normative IHO RGB values. |
| Transparency | Land and unknown depths; no whole-map background layer. |
| Water domain | Seas/oceans and large lakes with real depth coverage, including Caspian, Vänern and Vättern. Default lake area floor 100 km². |

Smoothing uses depth-dependent Gaussian blur (shallow sigma 1.5, deep 4, mask 1), two shared-boundary Chaikin passes, shoal/channel and topology guards; pond filling is disabled. Rasters are processing intermediates, not a raster PMTiles product. Caspian uses the documented historical -28 m reference, not a contemporary lake-level estimate.

`support\coastline\land.fgb` is the indexed, unsimplified marine master derivative, EPSG:3857, 833,651 polygons. Every feature WKB and duplicate count matches the shared nautical master. FGB SHA256: `d3f4a5a3b34b36f97663163900b779f24362b65f179ef3904d753d1d7f00f104`. See [conversion](support/coastline/conversion.json) and [source contract](support/coastline/source-contract.json). The old `support\masks\land.fgb` is not the approved master.

## Tests and development

- [World integration](reports/world-integration.json): two shards, PowerShell, duplicate-start rejection, stop/resume, source-cache retirement, overview/join, all-feature validation and MapBundle.
- [Relocated startup](reports/relocated-startup-tests.json): a separate-volume fixture, private runtime paths, early-failure logging and diagnostic collection. This is not a full raw-data or planet run.
- [Real source recipes](validation/real-sources/report.json) and [additional recipes](validation/extra-sources/report.json): twelve representative sources; tested raw checksums unchanged, not every file of all 34 sources.
- [Deep-water proof](reports/deep-fast-tests.json), [spatial index](reports/covering-index-tests.json), [seam coverage](reports/shard-seam-tests.json), [lake/datum](reports/lake-datum-tests.json), [MapBundle reader](reports/mapbundle-reader-tests.json).

The raw archive inventory is 11,785 assets / 34 sources / 498,324,458,412 bytes. Preflight verifies presence/size, not a new checksum sweep of all 498 GB. Runtime/source hashes are in [release inventory](reports/release-file-inventory.json).

Keep `repo`, `tools`, `runtime`, `support`, `source-archive`, reports and the raw archive together when moving development. `repo` contains upstream Git history and intentionally uncommitted native adaptations; do not reset it. Application code is in `repo` and `tools`. Reference code, modified Tippecanoe build sources and original development scripts are in `source-archive`. Installed Python module code is included; not every upstream binary library's original C/C++ source is vendored.

Read [HANDOVER.md](HANDOVER.md) for technical details and the accepted Stockholm coast review, including remaining numerical outlier/source-gap classification. Optional Stockholm comparison/master regeneration uses the archived nautical reference; the world launcher does not depend on the nautical project. Historical online-preparation/archive scripts can retain original-machine paths; they are not called by the offline launcher.

Keep source/data attribution, OSM ODbL provenance and font/runtime licences. Cleanup of obsolete prototypes/results is authorized only **after** the finished planet product has been validated.
