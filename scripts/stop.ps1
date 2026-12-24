[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development'
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$plan = Get-No7RuntimeProcessPlan -ConfigPath $resolvedConfig -Environment $Environment

$results = New-Object System.Collections.Generic.List[object]
foreach ($name in @('tunnel', 'gateway', 'legacy_dashboard', 'lamplark', 'kanbo', 'api')) {
    $result = Stop-No7OwnedProcess -StateDirectory $plan.state_directory -Environment $Environment -Name $name
    $results.Add($result)
}

$stopped = @($results | Where-Object { $_.state -eq 'stopped' } | ForEach-Object { $_.name })
$notOwned = @($results | Where-Object { $_.state -eq 'not_owned' } | ForEach-Object { $_.name })
Write-No7AutomationLog -Runtime $runtime -Action 'stop' -Outcome 'completed' -Detail ("stopped=" + ($stopped -join ',') + "; not_owned=" + ($notOwned -join ','))
$results | Format-Table -AutoSize
Write-Host 'Only PIDs recorded by start.ps1 with matching process start times were considered. Unrelated listeners and services were not stopped.'
