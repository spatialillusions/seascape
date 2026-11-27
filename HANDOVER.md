# Bathymetry generation: development handover

**Combined world release completed, 26 November 2026:** [nautical-depth-world.mapbundle](../nautical-charts/output/nautical-depth-world.mapbundle) now includes the new nautical planet and this unchanged depth release. See the [combined release handover](../nautical-charts/WORLD-RELEASE.md) for validation, offline viewing and repeatable OSM refresh commands.


**Updated: 25 November 2026. Scope: bathymetry generation only.**

<!-- planet-completion -->
## Full planet release, 25 November 2026

The actual planet assembly completed on the repair host after fixing background stdin handles. All 4,465 source shards and 341 overviews were reused. Final MapBundle: `work/output/world-depth.mapbundle` (4.24 GiB); standalone MVT archive: `work/state/store/bundle/vector.pmtiles`. All 5,258,019 unique payloads were validated in every addressed zoom context across 53,353,498 logical tile addresses. Stored max zoom is 13. The embedded PMTiles SHA256 matches the validated standalone archive, and the package passed CRC checks. See `reports/world-release.json`, `work/state/chart-validation.json`, `work/source-sounding-audit.json` and `work/output/manifest.json`.

No offline-machine conversion remains for this release. Preserve final outputs, immutable raw archives, current source/runtime/support data, completion receipts and regression fixtures. Earlier sections describe the recovery history at their respective dates; their statements that the planet was not yet restarted/completed are historical. The final current state is complete.
<!-- /planet-completion -->

Post-release cleanup: `reports/post-release-cleanup.json` records removal of the abandoned global GeoJSON spool and three obsolete assembly test runs (13,783,261,695 bytes). Current source/runtime/support/raw data, final products, production inputs/checkpoints and the golden/regression fixtures are preserved. The new OSM input and portable combined-package requirements are in `reports/nautical-integration-handoff.md`; this is a separate next workflow, not an unfinished depth conversion.


## Background process input handles, 25 November

All 4,465 preparations and 341 overview encodes completed on the offline machine. Merge batches 0–7 failed before merging, in `pmtiles edit` invoked through Bash by `_union_layers_lead`. The Go dependency `modernc.org/libc@v1.70.0` calls Windows GetStdHandle for stdin during initialization and panics at libc_windows.go:362 when that handle is invalid. A visible console is not required; a valid noninteractive input handle is sufficient.

`sitecustomize.PortablePopen` now substitutes `subprocess.DEVNULL` when no explicit stdin is supplied, including the positional-argument form. Explicit pipes/file handles remain intact. `launch_world.py` also explicitly supplies DEVNULL to preflight and the background controller, before/independently of adapter activation. This addresses the complete controller → worker → Bash → PMTiles chain and direct PMTiles cluster/verify calls. There are no new binaries, runtime installations or geometry changes. The geometry recipe and all completed preparation/overview checkpoint signatures are unchanged; only the broad frozen application fingerprint is migrated.

Regression coverage includes the original native panic with fd0 deliberately closed, a detached CREATE_NO_WINDOW process with an invalid inherited Windows input handle, successful explicit stdin pipes, and replay of the eight actual failed merge requests. All 12,360 addressed compressed tile payloads from those batches match their sources byte-for-byte. Subsequent cluster/verify, full payload validation and CRC-checked MapBundle packaging pass in the same detached context. The earlier foreground tests did not cover this missing-handle condition; the new regression does. Helpers: `validation/probe_background_stdin.py`, `validation/test_headless_merge.py`. Recovery snapshot: `validation/headless-recovery-before`. Reports: `reports/headless-recovery.json`, `reports/headless-recovery-tests.json`.

## Overview precision recovery

`prepare-4-3-3` (coarse Arctic cell, tier 6 depth areas) failed in `shapely.set_precision(..., mode='valid_output')` with a GEOS side-location conflict. 176 earlier preparation jobs had valid completion receipts. The failure is unrelated to source-shard generation, drive letters, PMTiles merging or status-file sharing.

Only `world_assembly.quantize` changes: its original fast path remains byte-identical for successful inputs. If GEOS precision reduction/zero-tolerance cleanup fails, it keeps the already-validated full-precision input and logs `OVERVIEW_PRECISION_FALLBACK`. It does not lower the precision further, use buffer(0), discard a feature or erase a hole. Mixed-dimensional repaired inputs retain the relevant polygon/line components. Sounding points are returned unchanged. The MVT encoder still applies normal tile quantization. Retaining a rare more-detailed feature is preferable to fabricating a shallow/deep boundary or aborting the world build.

Recovery snapshot: `validation/precision-recovery-before`. All high-zoom archive bytes are rechecked against their existing receipts; successful prepared outputs are checksummed. Because the changed branch can only run on previously failing operations, the 176 successful preparation outputs are retained and their request/completion signatures migrated. The actual failed preparation is replayed, its output validity checked and its regional overview encoded/validated before publication of the recovery report. Original source-shard file lists, hashes and sounding audits remain unchanged; only frozen fingerprint metadata changes. Reports: `reports/precision-recovery.json` and `reports/precision-recovery-tests.json`. Source inspection helper: `validation/isolate_precision_failure.py`; the full source FGB provides the regression even where reducing it to a small geometry is expensive. The full planet is not restarted locally.

The actual valid polygon is also retained independently as `validation/precision-failure/arctic-precision-regression.wkb` (about 5 MB). The unmodified GEOS operation reproduces the exact original side-location conflict; the repaired exporter preserves that input byte-for-byte. See `reports/precision-fixture-test.json`. Keep this fixture and its test when cleaning obsolete prototypes. After source/work caches are retired, the fast regression still runs from the kit folder with `runtime\python\python.exe tools\native_test.py validation\save_precision_fixture.py`; it loads the saved WKB without rebuilding the Arctic cell. The broader `test_precision_recovery.py` requires retained coarse source tiers and replays the full failed job.

## Parallel resumable assembly, 24 November

All 4,465 production shard receipts exist. The old assembly stalled creating global coarse-geometry sequences (13.46 GB so far), before Tippecanoe. Its inputs were retained FlatGeobuf tiers, not decoded high-zoom tiles. The native coordinator now calls `tools/world_assembly.py` directly. The old global `bundle-shallow`/`bundle-join` entry points remain in the upstream-derived pipeline for historical/reference workflows; the Windows planet controller does not invoke them.

`world_assembly.py` runs preparation, overview encoding and bounded merge jobs in independent Python processes, limited by the selected `-ParallelShards` count and live RAM/disk checks. Preparation clips against the frozen shared marine coastline and selected lake mask, restricts returned continental polygons to the stem before expensive union/difference, then uses a shared EPSG:3857 precision grid appropriate to each retained tier. A zero-tolerance simplification removes collinear coordinates only. This is overview generalization below z8, not a new depth calculation or a change to the reviewed high-zoom coastline. Point coordinates and source depth values are preserved. Overview IDs occupy blocks below 2**40, separate from stored high-zoom IDs; ocean features remain anonymous.

Overview jobs own output addresses: 85 individual tiles at z0–3, plus 256 z4 subtrees producing z4–7. Spatially indexed prepared inputs and buffered spatial queries avoid a single planet GeoJSON file. The output filter removes fringe addresses before publication. `_tippecanoe_run` has one optional `maximum_tile_bytes` argument, used only by the new overview encoder with an 8 MiB ceiling; omitted arguments retain previous behavior. Complex overview tiles can exceed the old 500 KB ceiling without dropping/coalescing bands; the existing strategy guard still refuses those changes. All high-zoom MVT payloads are copied from existing archives. Merge batches have at most 32 inputs, a checked Windows command-line bound, unioned layer metadata, strict duplicate-address refusal and addressed-count checks. Each batch is resumable. Global payload deduplication operates on a derived copy, preserving completed inputs.

`tools/world_validate.py` traverses directory entries/runs and groups each unique payload by offset, length and every addressed zoom context. It parses MVT protobuf layer/feature attributes directly, decompressing each unique payload once. Parallel batches enforce contour levels, <=500 m soundings, shallow fills and anonymous white polygons; no global GeoJSON is produced. The regional test compares feature-instance counts and contour levels with the original independent Tippecanoe decoder. Packaging copies ZIP STORE data in blocks with byte progress, CRC checks and a final SHA256.

Each job has a deterministic signature covering its recipe and relative input manifests, checksummed outputs and an atomic completion receipt. Receipts live in `work/assembly/done`; requests contain no absolute drive paths. The controller validates saved source shard files before resume, then reuses valid assembly checkpoints. A STOP request interrupts owned processes; unpublished work repeats. `Status.ps1` displays per-stage counts, active jobs, free space and packaging byte progress. Logs are `work/logs/assembly-<key>.log`. There is no promise of a global ETA or full CPU utilization during sequential file copies/deduplication.

Migration backup: `validation/assembly-before`. The old fingerprint and every completed receipt are backed up. The upgrade verifies every retained shard output before changing fingerprint metadata; it does not alter completed archive payloads, geometry inputs or raw bathymetry. Reports: `reports/assembly-upgrade.json` and `reports/assembly-tests.json`. The integration test uses the actual Stockholm and Fjällbacka source cells, checks high-zoom payload identity through merge/deduplication, output ownership, checkpoint reuse, damaged-output retry, STOP, duplicate-address rejection, bounded fan-in, validation against the reference decoder and the resulting MapBundle. A complete planet assembly has not been benchmarked or started on this computer.

Resume on the build computer from its kit folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -ParallelShards 8
```

Monitor from a second window with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Status.ps1 -Watch`. The drive can have any assigned letter; do not change generated `preflight.json`. The 13.46 GB partial global sequence scratch and historical prototypes remain until final planet validation and the requested cleanup.

## Encoder index I/O recovery, 18 November

The run reached 90 completed shards, then Tippecanoe exited 114 while reordering geometry in 4-15-3: pread(index): Permission denied. The depth bands, contour geometry and soundings had already completed and were retained. This failure is distinct from status-file sharing. The precise remote trigger was not reproduced here: the old encoder also completed the replay on this host, so do not claim the original error was deterministically reproduced or attribute it to a specific scanner/policy.

The patched Cygwin-only sort-index path uses the existing synchronous descriptor, with a mutex around seek/read or seek/write, one-MiB chunks, partial-transfer handling, EINTR handling and up to 30 seconds of consecutive transient permission/busy retries. Qsort, feature handling, clipping and tile generation are unchanged; sorts still run in parallel on private chunks. Non-Cygwin builds retain upstream pread/pwrite. Persistent I/O failure remains fatal with fd/offset/request/completed/errno diagnostics; no data are silently skipped.

The authoritative patched build tree is source-archive/native-runtime-build/tippecanoe. main.cpp includes portable/index_io.hpp on Cygwin. Native stress tests in portable/index_io_test.cpp exercise the unlinked, two-handle index lifecycle with 4 and 30 threads; portable/index_io_fault_test.cpp substitutes syscalls at compile time to test partial I/O, EACCES, EINTR and the 30-second bound. The pinned raw-source sibling tree is a reference. Do not overwrite this patched tree by blindly rerunning the historical snapshot_development_sources.py against the original C: build directory.

The binary was rebuilt with the existing Cygwin compiler and original object files/flags (-D_GNU_SOURCE -std=c++17 -O3). Cygwin runtime DLL hashes matched; no new target-machine installation or runtime DLL was required. Runtime binary SHA256: cf93f9d34536dc87f284e612e522a9665a1cf0a75b1ca64efe3c67466a920550. reports/tippecanoe-build.json records the source/header hashes and build patch.

The actual failed shard's four GeoJSON sequences and expected ID maps are retained under validation/encoder-replay. Both old and new replays passed final checks. Their 214,042 owned tile addresses and compressed MVT payloads are identical. All 18 expected contour IDs, 11,180 encoded sounding IDs and 548 depth-area IDs survived. The complete depth-profile validator passed. All 14,565 selected source soundings were independently checked against the unblurred normalized mosaic with zero error. Early replay logs retain a test-harness string/int ID-key assertion, corrected in final new-result.json/old-result.json and the validation logs; that assertion was not an encoder failure.

Original binary, build report, plan and all 90 validated receipts are backed up under validation/encoder-recovery-before. Only the encoder binary/build manifest changes its compatibility fingerprint. All other application/source files were checked against the previous release inventory. Original output bytes were preserved, and the verified new archive, original coarse FGBs, overview soundings and source audit were published for 4-15-3. It now has a completion receipt. The current count is 91 complete / 4,465 total / 4,374 pending. All 6,612 required prepared files remain present; raw data and geometry/depth algorithms are unchanged. The planet has not been restarted on this preparation computer.

Current records: reports/encoder-recovery.json, reports/encoder-tile-equivalence.json, validation/encoder-replay/new-result.json and the retained I/O stress/fault logs. Failed-state scratch is retained as recovery evidence, pending post-planet cleanup. Ordinary Start-World resumes on the larger machine and skips the recovered cell.

## Status locking and shortcut verification, 13 November

The resumed planet run reached 78 completed shards before status.json replacement raised WinError 5. No depth-processing exception caused that failure. A real CreateFileW read handle without FILE_SHARE_DELETE reproduced it. Shared atomic_files.atomic_json now gives every writer a unique same-folder temporary file and retries Windows access/share/lock errors. Progress writes are best effort after a bounded retry; durable completion/plan metadata remains strict. Status.ps1 now opens a FileStream with ReadWrite|Delete sharing. Tests cover transient/permanent locks, recovery, strict receipts and concurrent writers.

The prior 78 receipts contained no deep-fast proof. A uniform -800 m global Mercator fixture reproduced a false rejection at microscopic floating-point gaps between raster bounds. Coverage coordinates now snap at one micrometre; native pixel masks/maxima still reject all unknown pixels and any maximum >= -500 m. Real 10-micrometre coverage gaps remain rejected in the regression. In addition, a continental feature's bounding box no longer counts as actual intersecting land: every bbox candidate is checked geometrically, preserving small islands while allowing distant open sea.

A new land_proof uses the exact marine land/selected-lake water domain over the owned core. If that water clip is empty, emit_empty publishes zero-byte geometry markers and the existing empty-cell encoder stores no tile payload. No source mosaic or depth processing is called. A surveyed lake or any sea in the core prevents the shortcut. The deep shortcut still requires the final merged mosaic, but skips smoothing/contour/sounding work and emits only anonymous white ocean. Worker tests replace forbidden normal stages with assertions and decode the resulting deep PMTiles: land has no payload; deep has only attribute-free ocean features.

The extended-path normal integration also exposed Linux /proc metrics probing on Windows, which could raise EINVAL and leave an encoder running during error cleanup. Native Windows metrics now use psutil and do not probe /proc. This changes monitoring only.

Original code, plan, preparation marker and all 78 validated receipts are backed up in validation/status-recovery-before. The migration checks all other executable/source files against the previous release inventory, verifies current regression fingerprint, rechecks all completed output hashes and all 6,612 required prepared files, then updates compatibility metadata. Output bytes, source values, raw files and render settings are unchanged. reports/status-skip-recovery.json is the current progress record: 78 complete / 4,465 total / 4,387 pending. The planet is not restarted on this preparation computer. Ordinary Start-World on the build computer resumes it.

Evidence: reports/status-and-skip-tests.json, reports/skip-worker-tests.json, reports/deep-fast-tests.json and reports/namespace-integration.json. The added atomic_files.py is part of the portable application, and must move with the kit.

## Recovery of the first planet run, 12 November

Actual run state: source preparation completed; the frozen plan contains 4,465 shards, one completed, 4,464 pending. Failures in 4-0-1, 4-0-10 and 4-0-11 all came from gdalbuildvrt receiving //?/J: scratch paths mixed with backslashes. The Win32 device namespace crossed the Bash/GDAL boundary and the input list could not be read. This was a path-transport failure before those shards' mosaics, not evidence of corrupt bathymetry.

Only tools/sitecustomize.py changed in the executable code for this repair. It strips local-drive/UNC namespace prefixes at native/shell boundaries, normalizes scratch/temp results and child path environment entries, and preserves bytes paths. The actual failing GEBCO input now builds a VRT and reads source pixels. A two-shard conversion with an explicitly extended Win32 WorkDir passed stop/resume, assembly, all-feature validation and MapBundle packaging; see reports/windows-namespace-regression.json and reports/namespace-integration.json.

The original fingerprint was checked before editing. Original adapter, plan, preparation marker and completed receipt are preserved in validation/windows-namespace/before. The one-time migration validated that other executable/source files matched the prior release inventory, checked the completed shard's full receipt hashes, and found all 6,612 prepared files needed by pending shards. It then updated only fingerprint metadata for the path-only fix. Reports/namespace-recovery.json records old/new fingerprints and adapter hashes. Bathymetry settings, normalized rasters, raw originals and completed tile bytes were unchanged. This is a specific audited recovery, not permission to bypass general fingerprint checks after arbitrary edits.

The run remains ready to resume on the larger computer. Failed shard scratch is regenerated by the existing coordinator; do not delete source caches or completed outputs. Run Start-World normally after moving the disk. Historical statements below describe the earlier kit/test state; the recovery report is the current planet progress record.

Read [README.md](README.md) first for the offline start/status/stop commands. The native launcher and bounded conversion are implemented and tested. A completed full-planet run, timing and storage measurement are still outstanding.

## Startup diagnostics and relocation update, 11 November 2026

The parameter defaults now resolve inside script bodies, using the executing script path. The original integration always supplied WorkDir explicitly and missed the no-argument PowerShell default. The default path is now exercised in Windows PowerShell 5.1.

The old launcher printed preflight only to the console, wrote controller output outside the logs directory, and reported a successful Popen as startup without child confirmation. Early exceptions could precede the controller's handler. These were observability gaps, not a confirmed diagnosis of the offline machine's failure.

Start-World now records a PowerShell transcript before Python, logs bootstrap/resolved environment, saves preflight stdout/stderr and stage markers, enables native-fault traces, and waits for a token/PID-matched controller startup checkpoint. Immediate child exit is surfaced with decimal/hex Windows exit code. Main controller errors before normal scheduling also get saved traceback/status files. Status warns when the last controller PID is gone. Collect-Diagnostics is pure PowerShell and packages bounded logs/status plus available recent application-error events without raw data.

Run Start-World -DiagnoseOnly on the target first. The next diagnostic attempt can use -Foreground; it waits for the controller and saves detailed output to work/logs/controller.log. Bring back Collect-Diagnostics output if it fails. preflight.json is generated output, not configuration; never edit it to relocate execution.

Operational Python paths and the embedded Python ._pth entries are relative to the kit. The source_fetch archive fallback no longer assumes the original E: root. Current raw paths derive from the sibling archive; final output manifests are relative and completed-output lookup rebases to the current WorkDir. Inherited external PROJ/GDAL configuration is cleared; private GDAL CLI projection data is supplied per child while Python wheels use their own data. Historical source contracts/datum records retain original provenance paths without using them for execution.

The relocation test copies the actual portable runtime and canonical marine FGB to a separate volume. Its raw archive and inland mask are controlled test fixtures, not a copy/audit of the planet archive. It deliberately tests missing Python, preflight failure and an immediate controller exit, then the real two-shard stop/resume/package path. See reports/relocated-startup-tests.json. Original-machine historical paths below are references; use the current kit root for operator commands in README.

## Current state

- Raw bathymetry is on `D:\seascape-data`; 11,785 complete files / 34 sources / 498.3 GB decimal passed presence and size checks.
- A private native Windows runtime exists under `runtime`. It does not use WSL or Docker for the tested operations.
- Native smoothing, chart-profile encoding, PMTiles validation, a small Snakemake workflow and a selected-lake-domain fixture have passed.
- A four-cell Stockholm depth pilot has been built natively and packaged for local MapLibre/MapBundle review. The user said the combined rendering looks good.
- Four datum surfaces are present: NAVD88, French IGN69/chart, German low-water and historical Caspian. An older preparation log contains a failed French download; it is not the final readiness report.
- The new shared coastline master is frozen and independently checked. The bathymetry FGB conversion is lossless.
- The previous large Baltic build is **stopped by explicit user request**. Do not resume it automatically.
- No full-world depth build has started. Two adjacent synthetic ocean shards have passed the real coordinator, stop/resume, source-cache retirement, overview, join, global deduplication, all-feature validation and MapBundle packaging.
- `Start-World.ps1`, `Check-Environment.ps1`, `Status.ps1` and `Stop.ps1` are the offline operator interface. The kit and raw archive are on D:; runtime execution has no C:/E:/nautical-project dependency.

## User decisions to preserve

1. Generate a vector depth overlay, not raster PMTiles. Rasters are intermediate inputs to contour generation.
2. Store through z13. Do not invent horizontal bathymetric detail just because a vector tile is stored at a higher zoom.
3. Use the exact contour sets in the README. Intermediate 2/10/20 m contours are absent through z10 and added from z11.
4. Keep the 500 m contour; discard deeper contours and deeper soundings. White depth-area fill still covers deeper known water.
5. Soundings come from unblurred normalized source values. Never label blurred/interpolated surface values as source soundings.
6. Smooth contours and shared depth-area boundaries, while preserving shoals and narrow channels.
7. Use the requested S-4 appearance: two blues, blue contours, explicit white deeper-water polygons, transparent land and unknown depths.
8. Include large lakes with genuine bathymetry, including Caspian, Vänern and Vättern. Do not enable arbitrary modeled/default-depth inland water.
9. Use the same frozen coastline geometry as the nautical reference. No independent simplification of the outer coast that creates visible misalignment.
10. Prepare for Windows 11 x64 / 30 cores / 128 GB RAM, offline, using only portable tools. The attached archive disk is the only build drive; its letter can change.
11. Only clean old prototype/test outputs **after** the finished world product is validated. Preserve source, dependencies, provenance, evidence and resume/reproduction state.

## Authoritative source and runtime

### Working code

`repo` is the native working tree. `tools` is part of the implementation and must travel with it. The copied Git history in `repo\.git` has the original public upstream remote. Local modifications are not committed; do not reset/clean them away.

Upstream base: `9a69a433c4730a0a8c87242e0bd57a276db95482`.

Important modules:

| File | Responsibility |
|---|---|
| `tools\portable_env.py` | Construct the private native/offline environment. |
| `tools\sitecustomize.py` | Windows path/shell adaptation, GDAL plugin isolation, immutable-archive guards and Python network guard. |
| `tools\offline_archive.py` | Resolve URL identities into the frozen raw archive on D:, despite old E: paths stored in the manifest. |
| `repo\pipelines\source_prep.py` | Stage, normalize and register processed raster sources. |
| `repo\pipelines\config.py` | Source properties, catalogs, file resolution, contour tiers and limits. |
| `repo\pipelines\mosaic.py` | Persist unblurred normalized merged mosaics and read buffered windows. |
| `repo\pipelines\smooth.py` | Shared depth-dependent smoothing and derived surface preparation. |
| `repo\pipelines\chart_smooth.py` | Shared-boundary geometric smoothing and local topology guards. |
| `repo\pipelines\depare_run.py` | Depth-area partitions per display tier. |
| `repo\pipelines\contour_run.py` | Contours from shared depth-area edges, vector encoding, subtree ownership and assembly. |
| `repo\pipelines\soundings_run.py` | Sounding selection; chart mode reads `source-window`, not the blurred surface. |
| `repo\pipelines\chart_ocean.py` | Exact vector water clipping and explicit white deep bands. Optional `CHART_LAKEMASK` adds selected lakes. |
| `repo\pipelines\deep_fast.py` | Tested conservative all-deep proof and fast emission. |
| `tools\world_build.py` | Native global preparation / independent shard / overview / join coordinator. |
| `repo\pipelines\chart_validate.py` | Stream all encoded features and enforce product-profile limits. |
| `repo\pipelines\chart_cluster.py` | Deduplicate identical vector payloads after assembly. |

### Reference/recovery code

`source-archive\seascape-linux-snapshot` preserves the Linux-side source. `source-archive\baltic-tools` contains the original build/revision/packaging tools and font assets. These scripts can contain E:/C: paths; they are archival references, not portable launchers.

`source-archive\native-runtime-build` preserves the bootstrap/build scripts and Tippecanoe source trees. `source-archive\mapbundle-protocol` preserves the protocol source used by the review client. `source-archive\development-scripts` preserves earlier diagnostics from the original workspace.

See `reports\development-source-snapshot.json` for source hashes and the upstream commit. Update this inventory after meaningful handoff changes; it is not a build-completion marker.

### Private runtime

- Python 3.13.17 embeddable x64: `runtime\python\python.exe`.
- Python wheels include NumPy, SciPy, Rasterio, GeoPandas, Pyogrio, Shapely, PyProj, PMTiles and Snakemake.
- Standalone GDAL with HDF5/NetCDF plugins: `runtime\gdal\Library\bin`.
- Go PMTiles CLI: `runtime\pmtiles.exe`.
- Private Cygwin Bash and Tippecanoe: `runtime\cygwin\bin`.

Cygwin is the bundled compatibility DLL used for Bash/Tippecanoe, **not WSL**. No Linux kernel or distro is needed for the tested native build.

Tippecanoe source pin: `0badb242bea6f77c8e388898868801f3f3a9088b`. The orphan-hole handling patch matches the Linux toolchain. Build flags and binary hashes are in `reports\tippecanoe-build.json`.

Python wheels and standalone GDAL carry different GDAL versions. `sitecustomize.py` removes standalone `GDAL_DRIVER_PATH` before Python wheel imports, then sets the CLI plugin path for subprocesses. Mixing these libraries in one process can fail with Windows error 127. In `convert_shared_coast.py`, standalone GDAL must load before Python's SQLite module to avoid a conflicting `sqlite3.dll`.

SciPy can request byte-string temporary paths. The native path wrappers now preserve the input path type; replacing bytes using string arguments previously broke sounding triangulation.

## Frozen coastline contract

Original master:

```text
D:\nautical-charts\coastline\source\planet-261026-plus-osm-correction.gpkg
SHA256 85afd02031935979210a058ae32424fffd4f842f42cfb871418190f8513d5f91
Layer land_polygons; EPSG:3857; 833,651 polygons
```

Native bathymetry derivative:

```text
D:\seascape-world\support\coastline\land.fgb
SHA256 d3f4a5a3b34b36f97663163900b779f24362b65f179ef3904d753d1d7f00f104
```

The source graph initially contained a 512.776 m gap near Panama. With automatic gap closing disabled, the assembler reported no errors but omitted the whole Americas outer ring. All resulting polygons were individually valid. Continental coverage tests caught the omission; validity/error-count checks alone were insufficient.

The repair is **upstream OSM way 1571863572, version 1**, timestamp `2026-10-26T03:06:00Z`, connecting existing nodes 7441011408 and 14319888594. It has two nodes and is itself a straight source segment. It is not locally invented, finely surveyed or a detailed digitization. The original planet remains unchanged. Declare the coastline source as the planet snapshot **plus that pinned correction**, not a pure unmodified snapshot.

The rejected diagnostic master hash is `3014ca9c19baa09abe433bd2af7c610b06b2aed80becac96579202841d78b3a1`. Never adopt it.

The corrected master passed all-geometry validity, graph closure, continental and ocean controls. Independent bathymetry checks read actual WKB without spatial indexes or header-envelope assumptions. The FGB conversion compared SHA256 of every feature WKB as a multiset, preserving duplicate counts.

The master includes OSM's explicit Caspian coastline. The user now explicitly wants Caspian depth data; its water classification is not a geometry failure. Inland lakes require separate selected lake geometry and valid depth coverage.

**Projection trap:** a non-GDAL consumer interpreted the legacy Mercator WKT as ellipsoidal Mercator despite the EPSG:3857 identifier. That caused missing selected features and displaced nautical coordinates. Decode explicitly by **EPSG:3857**; do not reproject the already-projected coordinates using an inferred ellipsoidal CRS.

Standard Antarctic/Mercator domain closure edges are not real shorelines and must not be drawn. If a derived spatial split mask is introduced for performance, derive nautical shore from the unsplit master, not artificial split edges.

## Stockholm test and evidence

Bounds: `[18.82, 59.18, 19.12, 59.40]` (EPSG:4326).

The native test uses four z10 source work cells and stores vector tiles through z13. Bathymetric values are from the existing normalized Baltic mosaic; storing vectors at z13 does not imply new measured raster detail.

Exact reference-mask SHA256: `0028164d46a10c741222c10dc758c1352a7af9a836d64b9cf80799792e238dd7`.

External nautical reference input:

```text
D:\nautical-charts\output\stockholm-canonical-reference.mapbundle
SHA256 7d91a2a88bc5e2859ecc576593e187e03f0885fa945881d76ffe0314bd9888c2
```

A copy is in `stockholm-depth-test\review\stockholm-nautical-reference.mapbundle`. The encoded nautical PMTiles hash is `955957174308d32c78357b8161ed76f16f0c444ac12adf69fa793a90b5ec8249`. These are comparison inputs only; this handover does not describe how to build nautical charts.

Evidence:

| File | Result / meaning |
|---|---|
| `stockholm-depth-test\chart-validation.json` | All encoded features pass zoom, contour-level, sounding cutoff, depth-band and anonymous-white-fill checks. |
| `stockholm-depth-test\encoded-alignment.json` | Numerical comparison currently says `needs_attention`; do not relabel as a complete pass. |
| `stockholm-depth-test\gap-diagnosis.json` | Largest raw unfilled coastal patches sample exactly 0 in the cached source mosaic and contain no depth-area row. |
| `reports\selected-lake-domain-check.json` | Synthetic selected-lake inclusion passes; marine geometry unchanged. This is not global lake-source integration. |
| `reports\lake-source-audit.json` | Frozen GLDB archive hash and actual Vänern/Vättern inventory rows. |
| `logs\native-smoothing-test.log` | Smoothing, topology and shoreline plateau fixtures passed. |
| `logs\native-chart-profile-test.log` | Native GDAL/FGB -> Tippecanoe -> PMTiles -> validation fixture passed. |
| `logs\native-workflow-smoke.log` | Native Snakemake + private Bash smoke passed. |

Current z13 numerical findings: 169,976 shoreline samples; p95 distance to depth-fill boundary 1.308 projected metres; 121 exceed the combined 3.418 m quantization tolerance; maximum 48.819 m. Of these, 112 are also outside tolerance before encoding, and 9 appear only after encoding. No contour extends onto land beyond tolerance. All **1,486 sounding values match the unblurred source exactly**, with zero numerical difference.

The user accepted the rendered appearance. That does not automatically close the numerical findings. Separate genuine unknown-depth coastal gaps from encoding defects. Preserve small islands; do not discard samples merely to pass a test, and do not paint unknown data white or fabricate measured depths.

Tippecanoe rejects `--simplification 0`; the code now translates that setting to `--no-line-simplification`. Both products use extent 4096 and native maximum z13 in the reference test.

## Lake coverage

The expanded policy is in `reports\water-domain-policy.json`. `CHART_LAKEMASK` is an optional EPSG:3857 mask for explicitly selected lakes. It augments the marine domain without changing the master land geometries. Do not simply enable the entire old inland-water mask and call it surveyed coverage.

The real GLDB archive includes Vänern and Vättern at **30 arcseconds**, referenced to local lake surface. Its importer rejects modeled means/default plates and keeps selected variable-depth lake components. Detailed polygon shorelines do not turn that coarse bathymetry into fine measurements.

Caspian normalization is implemented in `repo\pipelines\datum_caspian.py`, with the prepared surface under `support\datum`. It subtracts a -28 m reference only inside the canonical Caspian component. The tested example changes -38 m MSL elevation to -10 m below that historical lake surface and leaves outside values unchanged. This follows the [GEBCO historical grid documentation](https://www.gebco.net/data_and_products/gridded_bathymetry_data/documents/gebco_08.pdf); it is not an estimate of the current lake level. Preparation bakes the correction once and the catalog records that fact.

`tools\prepare_selected_lakes.py` intersects actual valid normalized lake-source footprints with the pinned inland-water polygons. The default minimum lake area is 100 km² geodesic area. GLDB, Great Lakes, African Great Lakes, Bodensee, Lac Léman and Tahoe are the dedicated candidate sources. A real subset produced 1,746 lake pieces; explicit Vänern/Vättern inclusion checks passed. Unknown lake coverage stays transparent. The water-boundary snapshot is separately pinned; it is not asserted to share the marine master's OSM date.

## World architecture

`tools\world_build.py` is the native coordinator. It prepares source catalogs, freezes a global covering/cell plan, processes independent cell subtrees and saves coarse geometry for the common low-zoom overview.

- Global covering order must remain identical in every shard, because per-cell feature-ID ranges derive from that order.
- Each shard reads neighboring mosaics for both native and coarser-tier halos. A work cell is not an isolated raster crop with no halo.
- Halo lookups use a cached STRtree keyed by covering path/stat/BBOX, preserving original strict intersection tests and sorted neighbor order. The 65,536-stem regression matches 60 brute-force queries; 10,000 indexed queries took about 2.8 seconds on the preparation computer. Planning also caches repeated aggregation-CSV source lookups and publishes planning counters. Frozen archive roots are cached and archive path components are validated without reopening every original file at every shard startup.
- High-zoom ownership is disjoint. The low-zoom overview is encoded globally once; do not concatenate overlapping low-zoom archives.
- Cell PMTiles and expected-ID sidecars are published before the completion receipt.
- Fine FGBs and intermediate windows can be retired after validated cell output. Coarse t4/t6/t7 geometry is retained for the common overview.
- Source-file reference counts permit deleting **derived normalized caches only** after their last pending shard consumer. Raw originals must never be deleted or hardlinked into writable processing.
- Final assembly should directly join the finished archives. Rerunning a large workflow DAG after deleting intermediates can trigger unwanted regeneration.
- Completed-shard identity must include code/config/input fingerprints and archive checksums. Do not reuse old shards after changing source/mask/geometry settings.
- Free-space and memory guards must preserve a resumable state rather than exhaust D: or kill unrelated processes.

Deep-water optimization in `deep_fast.py`: cache exact native-block maxima on the **final merged mosaic**, include all native/coarse halos, require complete known coverage and no intersecting mapped land. Only strict elevations below -500 m qualify. Exactly -500 m, nodata, incomplete coverage or a shallower high-priority survey must take the normal path. Do not decide from GEBCO alone or approximate overview statistics.

## Offline implementation and acceptance

The earlier missing integrations have been completed:

1. **Operator interface:** root PowerShell wrappers use the private runtime. Preflight checks all frozen raw sizes, private executables/formats, the canonical-coast SHA256, four datum surfaces and the Python network guard. Launch refuses a known active controller; the controller also holds a Windows file lock.
2. **Source preparation:** portable preparation compresses/normalizes each raw asset before staging the next, preserving basename-collision checks and datum accounting. Multi-asset ASCII mosaics remain one logical source. Representative real archives are tested; source receipts/catalogs publish only after success. An interrupted source is restarted from the immutable raw archive. Preparation and shard plans pin the code/config fingerprint.
3. **Shared shore and lakes:** portable low-zoom masks rasterize the canonical vector rather than silently using the obsolete land raster. Selected-lake coverage and historical Caspian normalization are implemented and tested. Marine source WKB identity remains independently validated.
4. **Windows fixes found by integration:** mixed slash/backslash shell paths are normalized; the owned-subtree PMTiles filter uses file reads rather than retaining an mmap across replacement. POSIX allows that replacement, Windows does not. Temporary rasters remain on D:.
5. **Shards and stop/resume:** two adjacent cells pass the actual native mosaic, smoothing, contours, soundings, vector encoding, owned-subtree filtering, checked receipts, stop/resume and source-cache retirement path. All 95 fixture soundings exactly match the unblurred normalized source mosaic. A completed shard is reused byte-for-byte after resumption.
6. **Final assembly:** common overview plus disjoint cell archives are joined, globally deduplicated and verified. All encoded features are checked against the depth product profile. MapBundle uses ZIP STORE, local style/font, source metadata, datum/coast provenance and validation reports. Output gets a SHA256 manifest and final complete status only after success.
7. **Deep-water proof:** all seven regression fixtures pass. The optimization still performs the priority-resolved mosaic read; it skips the subsequent blur/contour/sounding work. Exactly 500 m and any uncertain coverage take the ordinary path.

Evidence is linked from README and under `reports`. The bounded fixture is synthetic ocean bathymetry through the real pipeline; the separate Stockholm pilot provides actual regional cartographic/coastline review. Neither is a claim that the planet has completed.

Remaining operational limits:

- Full-planet elapsed time, worst-case shard memory and final size have not been measured. CPU/RAM settings are scheduling budgets, not Windows hard resource limits. Source preparation is sequential by source and streaming by asset, but all normalized source caches initially coexist until planning; this stage may still need substantial disk space.
- Source recipes were tested on twelve representative real sources, not every file of all 34 sources. Every archived asset is checked for presence/size at preflight; that is not a full new checksum sweep of 498 GB. An unreadable original fails by name and is retained. Datum coverage is recorded separately: a valid file outside a regional correction surface remains unchanged and emits a coverage warning.
- Shard starts reserve 64 GiB; command monitoring stops owned child trees if free space falls below 40 GiB. The current free space cannot certify that every possible working set and final assembly will fit. Preserve logs/receipts if this guard stops the run; do not delete raw data or disable the guard blindly.
- Stockholm numerical alignment outliers remain classified in its reports: most track source-zero/unknown patches, with nine encoding-only samples. The visual was accepted by the user, but the `needs_attention` numerical report is intentionally retained. Do not invent soundings or fill unknown patches white to make that report disappear.
- One-time online preparation/rebuild and historical diagnostic scripts may contain original C:/E: paths. They are archived for development and are not called by Start-World. The optional Stockholm comparison needs its pinned nautical reference; the world launcher does not.

On the destination, run Check-Environment first if desired, then Start-World as documented. No installation or network is necessary. Do not run the destructive test fixture setup against a production WorkDir; its fixed path is under `validation`.

## Reproduce the current native checks

The complete bounded offline coordinator/PowerShell test can run on the destination without preparing a planet:

```powershell
& 'D:\seascape-world\runtime\python\python.exe' `
  'D:\seascape-world\tools\test_world_integration.py'
```

It uses only `validation\world-integration`, preserves an earlier fixture run under a timestamped sibling, creates two synthetic ocean source cells, exercises duplicate launch and stop/resume, and validates the assembled MapBundle. It does not start or modify the default `work` planet job. Report: `reports\world-integration.json`.

`tools\test_real_sources.py` repeats the separate eight-source raw-archive recipe suite. `validation\test_extra_sources.py` covers four additional archive/datum recipes. `tools\test_deep_fast.py`, through `native_test.py`, tests the conservative deep-water optimization. These are development checks; the ordinary operator can use Check-Environment and Start-World directly.

Use the README commands for the existing working fixtures. For the current encoded pilot:

```powershell
$root = 'D:\seascape-world'
$python = "$root\runtime\python\python.exe"
& $python "$root\tools\native_test.py" `
  "$root\repo\pipelines\chart_validate.py" `
  "$root\stockholm-depth-test\state\store\bundle\stockholm-depth-test.pmtiles" `
  "$root\stockholm-depth-test\chart-validation.json"
```

`tools\check_stockholm_alignment.py` additionally requires the pinned external nautical reference PMTiles and masks under `D:\nautical-charts\research\stockholm-reference`. It reads and compares those files; it does not modify nautical source or restart a nautical build.

`tools\run_stockholm_depth_test.py` can reuse its local copied normalized mosaic. Its initial bootstrap still names the original E: mosaic if that copy is missing. Do not delete the local mosaic before moving this test to an offline machine.

`tools\prepare_support.py` and `tools\prepare_datums.py` are **online preparation tools**, not offline launch steps. All four datum surfaces now exist. Copy their output and provenance; do not expect an offline target to rebuild them from web services.

## Historical Baltic recovery

The stopped Linux/WSL Baltic state lives on the original machine at `E:\seascape-build\baltic`, with a STOP marker at `E:\seascape-build\STOP`. It was not copied wholesale to D: and is not required to review the new Stockholm test. Version 1 was preserved separately; do not mislabel partial version 2 as a completed deliverable.

The last failure repaired before the user stopped the build was a GEOS white-band dissolve error. `deep_fill_geometries()` now repairs invalid polygon parts and attempts the dissolve; if GEOS still fails, valid same-colour polygon pieces are emitted separately with original coordinates and island holes. Dissolving is an optimization, not a reason to drop coverage. The failed cell's six display tiers and a forced-failure hole-preservation fixture passed; see `reports\deep-union-regression.json` and the archived `baltic-tools\test_deep_union.py`.

## Moving development to another machine

Copy/preserve:

- The entire `D:\seascape-world` workspace, including `repo\.git`, `tools`, `runtime`, `support`, reports, source archive and the current review inputs.
- `D:\seascape-data` and its manifest/raw files. Never edit the original rasters in place.
- Shared master/reference inputs currently under `D:\nautical-charts\coastline`, `D:\nautical-charts\research\stockholm-reference` and the delivered reference MapBundle if running conversion/comparison tools. These are dependencies only; nautical generation is documented elsewhere.
- Keep seascape-world and seascape-data as sibling folders. Operational roots are derived from the current script location; relocation to another drive is tested with a bounded fixture. Paths with spaces remain unsupported.

No WSL/Docker installation should be introduced merely to run the tested native operations. Retain portable binaries and DLLs beside their private runtime. On exFAT, use real copies for writable staging and assume hardlinks are unavailable.

Before changing source, inspect Git status and preserve the native modifications. Before resuming a planned build, compare its frozen fingerprint. Before distributing final data, keep source/data attribution, ODbL provenance, font licence, runtime licences and validation manifests.

Git may refuse this repository as having "dubious ownership" because exFAT does not record ownership. For this known copied working tree, use a per-command exception rather than changing the machine's global Git configuration:

```powershell
git -c safe.directory=D:/seascape-world/repo -C D:/seascape-world/repo status --short
```

The same `-c safe.directory=...` prefix can be used for other intended Git operations on this repository. This does not install Git; Git must already be available if development needs its CLI. Pipeline execution itself does not depend on Git.

## Cleanup after completion

The user authorized removing obsolete prototypes/results only after the full-world depth product is complete and validated. No cleanup has happened yet. Classify candidates, verify final bundle/PMTiles hashes, archive the code/config/provenance needed for reproduction, and only then remove obsolete scratch/test outputs. Keep raw source data, current source code, portable dependencies, necessary resume state and the final validation evidence.
# Parallel shard scheduling — 19 November 2026

`Start-World.ps1` now defaults to `-ParallelShards 8`, passed through `tools/launch_world.py` to `tools/world_build.py --parallel-shards`. Set 12 explicitly for a later trial, or 0 for the former conservative CPU/RAM heuristic. Positive values override the fixed 24 GiB-per-shard estimate; live RAM and estimated scratch/free-disk admission checks remain. Per-worker tool thread limits are unchanged. The concurrency argument is operational and is not part of the frozen input fingerprint. Changing this argument at restart therefore needs no further metadata migration.

The stopped production build contained 282 completed receipts. All published files were checked against receipt sizes and SHA256 before and after the scheduling-only code migration. Only `coordinate` and `main` changed among existing controller functions; the new `shard_slots` helper selects the limit. Worker, geometry, soundings, packaging, receipt validation, raw inputs and encoder are unchanged. Backup: `validation/parallel-shards-before`. Reports: `reports/parallel-shards-update.json`, `reports/parallel-shards-tests.json`. The actual coordinator was exercised with eight simultaneous synthetic workers, and a second invocation reused all eight receipts without launching any worker. This is a scheduling/resume test, not a benchmark of eight real bathymetry shards. No planet conversion was started on this machine.

Resume from the kit folder on the build computer:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -ParallelShards 8
```

