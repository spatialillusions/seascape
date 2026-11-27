[CmdletBinding()]
param([string]$WorkDir)
$ErrorActionPreference = 'Stop'
$kitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($WorkDir)) { $WorkDir = Join-Path $kitRoot 'work' }
if (-not (Test-Path -LiteralPath $WorkDir)) { throw 'That WorkDir does not exist.' }
Set-Content -LiteralPath (Join-Path $WorkDir 'STOP') -Value 'User requested stop; preserve completed shards.' -Encoding ascii
Write-Output 'Stop requested. Owned build processes stop at the monitor interval; completed shards remain. Run Start-World.ps1 to resume.'
