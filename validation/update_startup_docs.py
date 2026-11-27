from pathlib import Path
root=Path(__file__).resolve().parent.parent
readme=r'''# Bathymetry generation: portable Windows kit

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

Defaults request 24 cores and 112 GiB, clamped to available cores and 85% of physical RAM. These are concurrency budgets, not Windows hard resource limits. Optional override:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-World.ps1 -Cores 24 -MemoryGB 100
```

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
'''
(root/'README.md').write_text(readme,encoding='utf-8')
p=root/'HANDOVER.md';text=p.read_text(encoding='utf-8')
text=text.replace('10. Prepare for Windows 11 x64 / 30 cores / 128 GB RAM, offline, using only portable tools. D: is the only available build drive.','10. Prepare for Windows 11 x64 / 30 cores / 128 GB RAM, offline, using only portable tools. The attached archive disk is the only build drive; its letter can change.')
text=text.replace('The same D: layout. Relocation to another drive or paths with spaces is not certified.','Keep seascape-world and seascape-data as sibling folders. Operational roots are derived from the current script location; relocation to another drive is tested with a bounded fixture. Paths with spaces remain unsupported.')
text=text.replace('## Current state','''## Startup diagnostics and relocation update, 11 November 2026

The parameter defaults now resolve inside script bodies, using the executing script path. The original integration always supplied WorkDir explicitly and missed the no-argument PowerShell default. The default path is now exercised in Windows PowerShell 5.1.

The old launcher printed preflight only to the console, wrote controller output outside the logs directory, and reported a successful Popen as startup without child confirmation. Early exceptions could precede the controller's handler. These were observability gaps, not a confirmed diagnosis of the offline machine's failure.

Start-World now records a PowerShell transcript before Python, logs bootstrap/resolved environment, saves preflight stdout/stderr and stage markers, enables native-fault traces, and waits for a token/PID-matched controller startup checkpoint. Immediate child exit is surfaced with decimal/hex Windows exit code. Main controller errors before normal scheduling also get saved traceback/status files. Status warns when the last controller PID is gone. Collect-Diagnostics is pure PowerShell and packages bounded logs/status plus available recent application-error events without raw data.

Run Start-World -DiagnoseOnly on the target first. The next diagnostic attempt can use -Foreground; it waits for the controller and saves detailed output to work/logs/controller.log. Bring back Collect-Diagnostics output if it fails. preflight.json is generated output, not configuration; never edit it to relocate execution.

Operational Python paths and the embedded Python ._pth entries are relative to the kit. The source_fetch archive fallback no longer assumes the original E: root. Current raw paths derive from the sibling archive; final output manifests are relative and completed-output lookup rebases to the current WorkDir. Inherited external PROJ/GDAL configuration is cleared; private GDAL CLI projection data is supplied per child while Python wheels use their own data. Historical source contracts/datum records retain original provenance paths without using them for execution.

The relocation test copies the actual portable runtime and canonical marine FGB to a separate volume. Its raw archive and inland mask are controlled test fixtures, not a copy/audit of the planet archive. It deliberately tests missing Python, preflight failure and an immediate controller exit, then the real two-shard stop/resume/package path. See reports/relocated-startup-tests.json. Original-machine historical paths below are references; use the current kit root for operator commands in README.

## Current state''',1)
p.write_text(text,encoding='utf-8')
print('STARTUP_DOCS_UPDATED')
