from pathlib import Path
root=Path(__file__).resolve().parent.parent
path=root/'HANDOVER.md';text=path.read_text(encoding='utf-8')
start=text.index('This list is intentionally concrete')
end=text.index('## Reproduce the current native checks',start)
replacement='''The earlier missing integrations have been completed:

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
- Source recipes were tested on eight representative real sources, not every file of all 34 sources. Every archived asset is checked for presence/size at preflight; that is not a full new checksum sweep of 498 GB. An unreadable original fails by name and is retained.
- Shard starts reserve 64 GiB; command monitoring stops owned child trees if free space falls below 40 GiB. The current free space cannot certify that every possible working set and final assembly will fit. Preserve logs/receipts if this guard stops the run; do not delete raw data or disable the guard blindly.
- Stockholm numerical alignment outliers remain classified in its reports: most track source-zero/unknown patches, with nine encoding-only samples. The visual was accepted by the user, but the `needs_attention` numerical report is intentionally retained. Do not invent soundings or fill unknown patches white to make that report disappear.
- One-time online preparation/rebuild and historical diagnostic scripts may contain original C:/E: paths. They are archived for development and are not called by Start-World. The optional Stockholm comparison needs its pinned nautical reference; the world launcher does not.

On the destination, run Check-Environment first if desired, then Start-World as documented. No installation or network is necessary. Do not run the destructive test fixture setup against a production WorkDir; its fixed path is under `validation`.

'''
text=text[:start]+replacement+text[end:]
text=text.replace('All three datum surfaces now exist.','All four datum surfaces now exist.')
path.write_text(text,encoding='utf-8')
print('HANDOVER_UPDATED')
