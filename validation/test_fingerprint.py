"""Check pinned legacy compatibility and refusal after any build-input edit."""
from pathlib import Path
import json, tempfile
from unittest.mock import patch
import world_build as w

production=w.ROOT
if (production/'work/plan.json').is_file() and (production.parent/'seascape-data/manifest.sqlite').is_file():
    frozen=json.loads((production/'work/plan.json').read_text())['fingerprint']
    assert w.fingerprint_matches(frozen),'Completed release lost cleanup compatibility'
    current=w.fingerprint()
    assert w.fingerprint_matches(current)
    assert not w.fingerprint_matches('unrecognized-build')
else:
    print('Production compatibility check needs the external completed run; synthetic fingerprint checks still run.')
with tempfile.TemporaryDirectory(prefix='depth-fingerprint-') as tmp:
    root=Path(tmp)/'seascape-world'
    for name in ['repo/pipelines','repo/sources/fixture','repo/style','tools','reports','support/datum','support/coastline']:
        (root/name).mkdir(parents=True,exist_ok=True)
    for name in ['repo/pipelines/config.py','repo/sources/fixture/metadata.json','repo/style/chart-overlay.json',
                 'tools/world_build.py','reports/runtime-versions.json','reports/tippecanoe-build.json',
                 'reports/water-domain-policy.json','support/coastline/conversion.json','support/datum/test.json','Start.ps1']:
        (root/name).write_bytes(b'line one\nline two\n')
    archive=root.parent/'seascape-data';archive.mkdir();(archive/'manifest.sqlite').write_bytes(b'archive index')
    with patch.object(w,'ROOT',root),patch.dict(w.os.environ,{'SEASCAPE_SOURCES_DIR':str(root/'repo/sources')}):
        before=w.fingerprint()
        alias=root/'reports/build-fingerprint-aliases.json'
        alias.write_text(json.dumps({'aliases':{before:['legacy-release']}}))
        assert w.fingerprint_matches('legacy-release')
        code=root/'repo/pipelines/config.py';code.write_bytes(b'line one\r\nline two\r\n')
        assert w.fingerprint()==before,'Line endings changed recipe identity'
        test=root/'repo/pipelines/test_example.py';test.write_text('test only')
        assert w.fingerprint()==before,'Regression source entered production identity'
        for name in ['repo/pipelines/config.py','repo/sources/fixture/metadata.json','repo/style/chart-overlay.json',
                     'tools/world_build.py','reports/water-domain-policy.json','support/datum/test.json']:
            path=root/name;original=path.read_bytes();path.write_bytes(original+b'changed')
            assert not w.fingerprint_matches('legacy-release'),name
            path.write_bytes(original)
        (archive/'manifest.sqlite').write_bytes(b'changed archive index')
        assert not w.fingerprint_matches('legacy-release'),'Archive change bypassed guard'
print('FINGERPRINT_CHECK_PASSED: exact alias, unknown snapshot rejection, CRLF/LF parity, code/recipe/style/policy/datum/archive invalidation')
