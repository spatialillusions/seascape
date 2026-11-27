# Depth regression checks

Run `runtime\python\python.exe validation\run_checks.py` from the kit root.
The runner uses the private runtime and offline adapters, creates disposable
state under `validation/`, and stops on failure.

The default checks cover fingerprint compatibility and invalidation, exact
deep-water/land shortcuts, selected-lake boundaries, Windows status-file locks,
shortcut workers, and eight-worker scheduling/resume.

Optional checks:

```powershell
.\runtime\python\python.exe .\validation\run_checks.py assembly
.\runtime\python\python.exe .\validation\run_checks.py integration
.\runtime\python\python.exe .\validation\run_checks.py sources
```

`assembly` uses two saved production shards as read-only fixtures and exercises
overview encoding, checkpoint reuse, merge validation and packaging in isolated
state. `integration` creates synthetic sources and exercises two shards through
the actual launcher, stop/resume and package flow. `sources` regenerates bounded
real-archive recipe fixtures and checks the original samples. These checks can
take several minutes. They never launch a world conversion.

Generated runs are ignored by Git. They can be retired after checking that no
fixture process is running. Historical recovery scripts and their old outputs
were retired during the repository cleanup; evidence remains in `reports/` and
source remains in Git history.
