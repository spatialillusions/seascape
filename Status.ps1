[CmdletBinding()]
param(
    [string]$WorkDir,
    [switch]$Watch,
    [ValidateRange(1,3600)][int]$IntervalSeconds = 10
)
$kitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($WorkDir)) { $WorkDir = Join-Path $kitRoot 'work' }
do {
    if ($Watch -and -not [Console]::IsOutputRedirected) { Clear-Host }
    Write-Output ('Bathymetry build - ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
    $statusPath = Join-Path $WorkDir 'status.json'
    $buildStatus = $null
    if (Test-Path -LiteralPath $statusPath) {
        try {
            $statusStream = [IO.FileStream]::new($statusPath,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try {
                $statusReader = [IO.StreamReader]::new($statusStream)
                try { $buildStatus = $statusReader.ReadToEnd() | ConvertFrom-Json }
                finally { $statusReader.Dispose() }
            } finally { $statusStream.Dispose() }
        }
        catch { Write-Output 'Status update in progress; try again shortly.' }
    }
    if ($null -eq $buildStatus) { Write-Output 'Preflight or startup: check preflight.json and controller.log.' }
    else {
        Write-Output ('Phase: ' + $buildStatus.phase)
        if ($buildStatus.assembly_step) {
            Write-Output ('Assembly: ' + $buildStatus.assembly_step)
            $assemblyPercent = if ($buildStatus.assembly_total -gt 0) { [math]::Round(100 * $buildStatus.assembly_completed / $buildStatus.assembly_total, 1) } else { 100 }
            Write-Output ('{0} / {1} jobs completed ({2}%)' -f $buildStatus.assembly_completed, $buildStatus.assembly_total, $assemblyPercent)
            Write-Output ('Active jobs: ' + @($buildStatus.active).Count + '   Parallel limit: ' + $buildStatus.parallel_jobs)
            Write-Output ('Active: ' + ($buildStatus.active -join ', '))
            Write-Output ('Completed bathymetry shards: ' + $buildStatus.completed_shards + '   Free disk: ' + $buildStatus.free_gb + ' GiB')
            if ($buildStatus.job_details) {
                foreach ($detail in $buildStatus.job_details.PSObject.Properties) {
                    $value = $detail.Value
                    Write-Output ('{0}: {1} - {2:N2} / {3:N2} GiB' -f $detail.Name, $value.stage_detail, ($value.bytes_done / 1GB), ($value.bytes_total / 1GB))
                }
            }
        }
        if ($null -ne $buildStatus.total) {
            $percent = if ($buildStatus.total -gt 0) { [math]::Round(100 * $buildStatus.completed / $buildStatus.total, 1) } else { 100 }
            $countLabel = if ($buildStatus.phase -eq 'planning') { 'shards planned' } elseif ($buildStatus.phase -eq 'validating_shards') { 'saved shards checked' } else { 'shards completed' }
            Write-Output ('{0} / {1} {2} ({3}%)' -f $buildStatus.completed, $buildStatus.total, $countLabel, $percent)
            Write-Output ('Active: ' + ($buildStatus.active -join ', '))
            Write-Output ('Pending: ' + $buildStatus.pending + '   Free disk: ' + $buildStatus.free_gb + ' GiB')
        }
        elseif ($null -ne $buildStatus.completed) { Write-Output ('Completed shards: ' + $buildStatus.completed) }
        if ($buildStatus.source) { Write-Output ('Preparing source: ' + $buildStatus.source) }
        if ($buildStatus.fast_paths) { Write-Output ('Depth work skipped: ' + $buildStatus.fast_paths.deep_ocean_stems + ' deep-ocean stems; ' + $buildStatus.fast_paths.land_only_stems + ' land-only stems') }
        if ($buildStatus.error) { Write-Output ('Error: ' + $buildStatus.error) }
        if ($buildStatus.output) { Write-Output ('Output: ' + $buildStatus.output) }
        if ($buildStatus.updated_utc) { Write-Output ('Last update (UTC): ' + $buildStatus.updated_utc) }
    }
    $controllerMissing = $false
    $pidPath = Join-Path $WorkDir 'controller-pid.json'
    if ($buildStatus.phase -notin @('preflight','controller_starting','complete','stopped','needs_attention','diagnostics_passed','ready_to_resume') -and (Test-Path -LiteralPath $pidPath)) {
        try {
            $pidInfo = Get-Content -LiteralPath $pidPath -Raw | ConvertFrom-Json
            $running = Get-Process -Id $pidInfo.pid -ErrorAction SilentlyContinue
            if ($null -eq $running) { $controllerMissing = $true; Write-Output ('Controller PID ' + $pidInfo.pid + ' is no longer running. See logs\controller.log and logs\launcher.log.') }
        } catch { Write-Output 'Could not inspect controller PID; check logs\launcher.log.' }
    }
    Write-Output ('Detailed logs: ' + (Join-Path $WorkDir 'logs'))
    if (-not $Watch -or $controllerMissing -or $buildStatus.phase -in @('complete','stopped','needs_attention','diagnostics_passed')) { break }
    Write-Output 'Refreshes automatically. Ctrl+C closes this view; the build keeps running.'
    Start-Sleep -Seconds $IntervalSeconds
} while ($true)
