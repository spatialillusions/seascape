# Vector depth overlay

The local `CHART_OVERLAY=1` profile builds only `vector_join`. It does not target
terrain rendering, raster PMTiles, publication, or the legacy raster launcher.

The stored zoom ceiling is 13. Metre contours through zoom 10 are 5, 30, 50,
100, 200, 300, 400 and 500. Zooms 11–13 add 2, 10 and 20. A coarse input can
produce these additional vertical levels from its existing grid, but its grid is
never upsampled to create extra horizontal detail. All metre levels are compiled
consistently into depth-area boundaries and derived contour lines. The metre
ladder is the only exported unit ladder.

Depth polygons are retained internally down to and beyond the 500m contour so
that the contour has both neighbouring band owners. Only the 0–30m band features
are exported; deeper and unknown water use the independent white `ocean` layer.
The white layer uses the ocean side of the land mask only, preserving islands;
it does not cover inland lakes or rivers. The same sea-only clip applies to actual depth features. Inland lakes and
rivers are left to the underlying map. Full-water features have no IDs or location properties, permitting PMTiles
to deduplicate identical MVT payloads. The source covering must partition the
area (the global build includes GEBCO). Regional BBOX builds clip the ocean layer
to the requested rectangle, leaving everything outside it transparent. The chart
profile writes a dense addressed vector pyramid through z13 in populated cells;
full-water payloads deduplicate. This avoids sparse-tile fallback dependencies in
ordinary PMTiles and MapBundle clients without creating upsampled raster data.

The source window used for soundings skips smoothing and pond filling. Values
are unblurred normalized mosaic samples, including the source datum handling,
reprojection and source-priority merge. They are not a replacement for raw survey
soundings. The stored `depth_m` is the sample value; label rounding happens in the
style. Values deeper than 500m are excluded before export. The working raster is
not clamped at 500m. Exact shoreline clipping removes features on land.

`style/chart-overlay.json` contains no background layer. Ocean fill is opaque
white; 0–5m uses `#BDE1F6`, and 5–30m uses `#DDF0FB`, sampled from the supplied
S-4 illustration's screen rendering. These are not normative IHO RGB values.
Contours and contour labels are cyan blue, and soundings are darker. Glyphs are
packaged with the overlay, so the mapbundle needs no external resources.

Local controls live in `E:\seascape-build`: `Start-baltic-build.ps1`,
`Start-world-build.ps1`, `Stop-world-build.ps1` and `Status-world-build.ps1`.
The compatibility `tools/run_world.py` now calls the WSL vector launcher and
defaults to the Baltic. Planet startup requires the Baltic validation marker.
`LOCAL_ARCHIVE_ONLY=1` uses frozen inventories and retained raw inputs, including
restoring consumed temporary raws from the read-only `/archive` mount.

Run `python pipelines/chart_check.py` in the toolchain container for the profile
regressions. `chart_validate.py` streams all encoded features to check zoom-level
contour ladders, depth limits and exported band ranges. The MapLibre pilot also
checks transparency, cold-load sparse-tile fallback and overzooming. The bundle
client uses the default MapBundle protocol; no missing-tile adapter is needed for
the dense vector overlay.

The chart profile also recovers near-coincident shared band edges with different
vertex subdivisions at 2mm precision in EPSG:3857. This prevents rounding and
validity repair from leaving missing contour segments. Only unmatched edges
are repaired; the normal shared chains keep their original coordinates.
### Baltic revision 2: smoothing and coastal colour fringes

10 November overview repair: at tier 6, GEOS reported invalid shared edges whose
reported vertices were already protected. The opposite owner's rounded vertices
were not included in that report, so exact coordinate matching could not make
progress. The local guard now queries candidate segments touching those edges
and protects both owners' source endpoints. The actual failed coarse partition
passes after six additional local vertices are protected, with both Chaikin
passes retained and no change to the validity/feature-preservation requirements.

10 November correction: a flat exact-zero chart surface is put into GDAL's drying
bucket. The initial 0m boundary therefore still left white rims despite matching
OSM land. Chart-only boundary cells and valid datum zeros now use -0.01m as a
computational tie-break; measured soundings and original rasters remain unchanged.
In the Fjällbacka 10m sampling grid, all 9,888 previously unclassified samples
disappear after the fix; every remaining white sample is in a >=30m depth band.
The white `ocean` layer is now derived explicitly from those deep depth bands,
using the same display tiers as the blue polygons. Unknown data stays transparent.
Full deep-ocean tile payloads retain empty properties/IDs and can still deduplicate.

The first overnight run stopped at 87% during shallow encoding: `make_valid`
returned polygon-plus-line remnants which fixed-precision overlay rejects as
mixed dimensions. Area clipping now extracts polygonal repair components before
retrying. Both a regression fixture and the actual Norway feature passed. The
controller also checks coastal partition completeness at tiers 9, 11 and 13.

The first Baltic review exposed a cartographic issue not covered by the archive
and source-value tests. The reference `bst-rbt-vectorvector` pipeline applies
Gaussian blur, unrounded isolines, two Chaikin passes, then simplification and
clipping. The original pilot used shallow sigma 1 and a pixelwise shoal clamp,
and never rounded the polygon boundary chains. Coverage simplification alone
removes vertices but does not round corners.

Revision 2 uses water-normalized Gaussian blur (sigma 1.5 native pixels shallow,
4 deep). Compact significant source shoal maxima get smooth positive corrections;
the old pointwise maximum against the whole noisy source is bypassed. Soundings
continue to bypass all blur and geometry smoothing. The filter halo includes
the sum of the blur and correction supports, not just the largest kernel.

`chart_smooth.py` applies two Chaikin passes to both owners of each shared depth
edge. Outer edges and junctions stay fixed. Local topology guards pin only the
vertices responsible for a crossing or excessive component area change. They
retain component and hole counts and at least 75% of each component's area.
A tile-wide adaptive smoothing amount would have made otherwise identical
shared seams depend on unrelated distant features. All input coverages use the
same 2 mm projected world grid. Residual invalid source edges are normalized by
polygonizing one noded boundary network and reassigning its faces to their
original bands. Tiny overlaps favour the shallower owner. A failed topology
or area check stops the job rather than silently retaining an angular whole tile.

In the Fjällbacka sample, 313 current OSM coastline ways matched the prepared
land mask to floating-point precision. The old encoded ocean boundary was
within 1.63 projected metres of that coast at z13 (10,500 source-coast samples).
Much of the apparent island
mismatch was instead the coloured bands retreating from the exact ocean holes:
the legacy +1000 m land sentinel places contour crossings almost at the adjacent
water-cell centre. For chart working surfaces only, valid mapped land now supplies
a 0 m interpolation boundary. Final vector sea clipping still provides exact OSM
land transparency. The new coastal interpolation is derived display geometry,
not a new measured depth or sounding. Nodata remains nodata; no arbitrary unknown
ocean strip is labelled shallow merely to hide white gaps.

The user's OSM MapBundle on D: was unavailable during this revision. Consequently
the check establishes alignment with current OSM, not with every generalized
or older basemap snapshot. No replacement coastline download is warranted by
the measured sample.

The unattended controller is `E:/seascape-build/tools/run_baltic_revision.py`.
It snapshots revision 1, rebuilds the existing Baltic state, checks archive depth
levels and source-valued soundings, checks selected horizontal/vertical seams,
and packages `outputs/baltic-depth-v2/baltic-depth-z13.mapbundle`. It rejects silent
unsmoothed coverage fallbacks and keeps the planet gate closed until visual review.
