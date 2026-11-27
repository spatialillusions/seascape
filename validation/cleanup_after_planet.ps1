[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$kitRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$kitRoot = (Resolve-Path -LiteralPath $kitRoot).ProviderPath
$release = Get-Content -LiteralPath (Join-Path $kitRoot 'reports\world-release.json') -Raw | ConvertFrom-Json
if ($release.status -ne 'complete' -or -not $release.embedded_pmtiles_hash_matches_validated_archive) { throw 'Validated planet release required before cleanup.' }
$bundle = Get-Item -LiteralPath (Join-Path $kitRoot $release.mapbundle)
if ($bundle.Length -ne $release.bytes) { throw 'Final MapBundle is missing or changed.' }
$golden = (Get-Content -LiteralPath (Join-Path $kitRoot 'reports\assembly-tests.json') -Raw | ConvertFrom-Json).test_work.Replace('/','\')
$targets = @(
    'work\scratch\tmp\chart-seqs-ne4kxfsf',
    'validation\assembly-tests\run-bmt11hud',
    'validation\assembly-tests\run-hdhe1i26',
    'validation\assembly-tests\run-j3ly0i6_'
)
$removed = @()
foreach ($relative in $targets) {
    if ($relative -eq $golden -or $golden.StartsWith($relative + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Refusing to delete the retained golden regression.' }
    $target = Join-Path $kitRoot $relative
    if (-not (Test-Path -LiteralPath $target)) { continue }
    $absolute = (Resolve-Path -LiteralPath $target).ProviderPath
    $allowed = if ($relative.StartsWith('validation\')) { Join-Path $kitRoot 'validation\assembly-tests' } else { Join-Path $kitRoot 'work\scratch\tmp' }
    $allowed = (Resolve-Path -LiteralPath $allowed).ProviderPath
    if (-not $absolute.StartsWith($allowed.TrimEnd('\') + '\',[StringComparison]::OrdinalIgnoreCase)) { throw "Cleanup escaped its allowed directory: $absolute" }
    # Inspect without following links; never recurse into a reparse target.
    $stack = New-Object 'System.Collections.Generic.Stack[System.IO.FileSystemInfo]'
    $stack.Push((Get-Item -LiteralPath $absolute -Force))
    [long]$bytes = 0
    while ($stack.Count -gt 0) {
        $item = $stack.Pop()
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing cleanup through a reparse point: $($item.FullName)" }
        if ($item.Attributes -band [IO.FileAttributes]::Directory) {
            foreach ($child in $item.GetFileSystemInfos()) { $stack.Push($child) }
        }
        else {
            if ($item.Extension -in @('.py','.ps1','.go','.cpp','.hpp','.c','.h')) { throw "Source code found in cleanup target: $($item.FullName)" }
            $bytes += $item.Length
        }
    }
    Remove-Item -LiteralPath $absolute -Recurse -Force
    $removed += [pscustomobject]@{ path=$relative.Replace('\','/'); bytes=$bytes }
}
$report = [pscustomobject]@{
    status='complete'
    removed=$removed
    bytes_removed=[long](($removed | Measure-Object bytes -Sum).Sum)
    final_outputs_preserved=$true
    raw_archives_source_runtime_support_and_regression_fixtures_preserved=$true
    retained_golden_test=$golden.Replace('\','/')
}
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $kitRoot 'reports\post-release-cleanup.json') -Encoding UTF8
$report | ConvertTo-Json -Depth 6
