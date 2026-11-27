[CmdletBinding()]
param([string]$WorkDir)
$ErrorActionPreference = 'Stop'
$kitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($WorkDir)) { $WorkDir = Join-Path $kitRoot 'work' }
& (Join-Path $kitRoot 'Start-World.ps1') -WorkDir $WorkDir -DiagnoseOnly
