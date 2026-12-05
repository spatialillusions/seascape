# Our independent Seascape fork

The Windows world-depth kit is maintained in our own GitHub fork. Keep the
inherited upstream history and license. Use GitHub Desktop's **For my own
purposes** fork behavior; the working release branch is `local/chart-overlay`.
The upstream default branch contains a different repository layout and must not
replace this Windows kit by switching branches in the production checkout.

To obtain this maintained tree explicitly, clone our release branch:

```powershell
git clone --branch local/chart-overlay https://github.com/spatialillusions/seascape.git
```

`origin` is our fork under `spatialillusions`; pushes and branch tracking target
that fork. The versioned `.githooks/pre-push` guard allows only our fork; enable
it on a new clone with `git config core.hooksPath .githooks`.
`upstream` retains `https://github.com/openwatersio/seascape.git` for
explicit fetch/comparison only. Its local push URL is disabled. Upstream updates
require a deliberate review/merge on a development branch. Do not open an
upstream pull request or push our Windows changes to the original repository.

Before committing, run the source/data guard and the small installed-runtime
checks:

```powershell
runtime/python/python.exe validation/check_git_sources.py
runtime/python/python.exe validation/run_checks.py fingerprint deep status worker scheduler
```

The portable CI job checks source hygiene and synthetic fingerprint invalidation
without downloading datasets or private runtimes. Full GIS/encoder checks use the
installed offline runtime; additional assembly, real-source and integration
checks remain explicit options in `validation/README.md`.

Never commit `runtime`, `work`, raw rasters/archives, generated maps or credentials.
Small source catalogs, datum/coastline provenance, release receipts and licensed
font glyphs are source assets. Keep the sibling `seascape-data` archive separate.
Preserve the completed depth release and fingerprint compatibility records;
source-readiness changes must not rewrite production checkpoints or grant new
fingerprint aliases. Later processing-code changes require a fresh work directory.
