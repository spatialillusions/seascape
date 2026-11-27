[CmdletBinding()]
param(
    [string]$WorkDir,
    [ValidateRange(1,128)][int]$Cores = 24,
    [ValidateRange(8,1024)][int]$MemoryGB = 112,
    [ValidateRange(0,128)][int]$ParallelShards = 8,
    [switch]$Foreground,
    [switch]$DiagnoseOnly
)
$ErrorActionPreference = 'Stop'
$kitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($WorkDir)) { $WorkDir = Join-Path $kitRoot 'work' }
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$logDir = Join-Path $WorkDir 'logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$bootstrapLog = Join-Path $logDir ('startup-powershell-' + $PID + '.log')
Start-Transcript -Path $bootstrapLog -Append -Force | Out-Null
$privatePython = Join-Path $kitRoot 'runtime\python\python.exe'
$launchScript = Join-Path $kitRoot 'tools\launch_world.py'
$launchArgs = @($launchScript, '--work', $WorkDir, '--cores', "$Cores", '--memory-gb', "$MemoryGB", '--parallel-shards', "$ParallelShards")
if ($Foreground) { $launchArgs += '--foreground' }
if ($DiagnoseOnly) { $launchArgs += '--diagnose-only' }
try {
    Write-Output ('Startup ' + (Get-Date -Format o))
    Write-Output ('Kit: ' + $kitRoot + '   Work: ' + $WorkDir)
    Write-Output ('Parallel shards: ' + $ParallelShards + ' (0 = conservative automatic sizing)')
    Write-Output ('PowerShell: ' + $PSVersionTable.PSVersion + '   Original directory: ' + (Get-Location))
    Write-Output ('Python: ' + $privatePython + '   Logs: ' + $logDir)
    if (-not (Test-Path -LiteralPath $privatePython -PathType Leaf)) { throw 'Bundled Python is missing.' }
    Push-Location -LiteralPath $kitRoot
    try { & $privatePython -X faulthandler -u @launchArgs; $pythonExit = $LASTEXITCODE }
    finally { Pop-Location }
    Write-Output ('Launcher exit code: ' + $pythonExit)
    if ($pythonExit -ne 0) { throw "Build startup failed (exit $pythonExit). See $logDir and run Collect-Diagnostics.ps1." }
}
catch { Write-Output ($_ | Out-String); throw }
finally {
    Stop-Transcript | Out-Null
    Copy-Item -LiteralPath $bootstrapLog -Destination (Join-Path $logDir 'startup-powershell.log') -Force
}
