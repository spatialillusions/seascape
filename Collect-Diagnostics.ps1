[CmdletBinding()]
param([string]$WorkDir)
$ErrorActionPreference = 'Stop'
$kitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($WorkDir)) { $WorkDir = Join-Path $kitRoot 'work' }
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$diagnosticRoot = Join-Path $WorkDir 'diagnostics'
$stage = Join-Path $diagnosticRoot $stamp
New-Item -ItemType Directory -Path $stage -Force | Out-Null
@{created=(Get-Date -Format o);kit=$kitRoot;work=$WorkDir;powershell=$PSVersionTable.PSVersion.ToString();os=[Environment]::OSVersion.ToString();cores=[Environment]::ProcessorCount;current_directory=(Get-Location).Path} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $stage 'machine.json') -Encoding UTF8
foreach ($name in @('status.json','preflight.json','controller-pid.json','controller-startup.json','controller.log','preparation-fingerprint.json')) {
    $src = Join-Path $WorkDir $name
    if (Test-Path -LiteralPath $src -PathType Leaf) {
        if ($name.EndsWith('.log')) { Get-Content -LiteralPath $src -Tail 4000 | Set-Content -LiteralPath (Join-Path $stage $name) -Encoding UTF8 }
        else { Copy-Item -LiteralPath $src -Destination (Join-Path $stage $name) }
    }
}
$logRoot = Join-Path $WorkDir 'logs'
if (Test-Path -LiteralPath $logRoot) {
    New-Item -ItemType Directory -Path (Join-Path $stage 'logs') -Force | Out-Null
    Get-ChildItem -LiteralPath $logRoot -File | Sort-Object LastWriteTime -Descending | Select-Object -First 60 | ForEach-Object {
        $out = Join-Path (Join-Path $stage 'logs') $_.Name
        if ($_.Extension -eq '.json') { Copy-Item -LiteralPath $_.FullName -Destination $out }
        else { Get-Content -LiteralPath $_.FullName -Tail 4000 | Set-Content -LiteralPath $out -Encoding UTF8 }
    }
}
try {
    Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddHours(-2);Id=1000,1001} -MaxEvents 100 -ErrorAction Stop |
        Where-Object { $_.Message -match 'seascape-world|python.exe|gdalinfo.exe|tippecanoe' } |
        Select-Object TimeCreated,Id,ProviderName,Message | Format-List | Out-String -Width 300 |
        Set-Content -LiteralPath (Join-Path $stage 'windows-application-errors.txt') -Encoding UTF8
} catch { $_.Exception.Message | Set-Content -LiteralPath (Join-Path $stage 'event-log-unavailable.txt') -Encoding UTF8 }
$zip = Join-Path $diagnosticRoot ('seascape-diagnostics-' + $stamp + '.zip')
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -Force
Write-Output ('Diagnostics saved: ' + $zip)
Write-Output 'Contains startup reports and bounded log tails; no bathymetry rasters or raw archives.'
