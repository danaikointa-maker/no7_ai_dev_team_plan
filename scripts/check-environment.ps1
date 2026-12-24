[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$RequireGatewayTools,
    [switch]$RequireTunnelTool,
    [switch]$CheckVm100,
    [switch]$AsJson
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$checks = New-Object System.Collections.Generic.List[object]
function Add-Check {
    param(
        [string]$Name,
        [string]$Status,
        [string]$Detail
    )
    $checks.Add([pscustomobject]@{
        name = $Name
        status = $Status
        detail = $Detail
    })
}

try {
    $resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
    $runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
    Add-Check -Name 'runtime_config' -Status 'passed' -Detail $resolvedConfig
}
catch {
    Add-Check -Name 'runtime_config' -Status 'failed' -Detail $_.Exception.Message
    $result = [pscustomobject]@{
        environment = $Environment
        ok = $false
        checks = @($checks)
    }
    if ($AsJson) { $result | ConvertTo-Json -Depth 8 } else { $checks | Format-Table -AutoSize }
    exit 1
}

foreach ($toolName in @('git', 'node', 'npm')) {
    $tool = Get-No7CommandPath -Name $toolName
    if ($null -eq $tool) {
        Add-Check -Name "tool_$toolName" -Status 'failed' -Detail 'not found on PATH'
    }
    else {
        Add-Check -Name "tool_$toolName" -Status 'passed' -Detail $tool
    }
}

try {
    $python = Get-No7Python
    Add-Check -Name 'tool_python' -Status 'passed' -Detail $python
}
catch {
    Add-Check -Name 'tool_python' -Status 'failed' -Detail $_.Exception.Message
}

if ($RequireGatewayTools) {
    $caddy = Get-No7CommandPath -Name 'caddy'
    if ($null -eq $caddy) {
        Add-Check -Name 'tool_caddy' -Status 'failed' -Detail 'Caddy is required for setup-gateway.ps1'
    }
    else {
        Add-Check -Name 'tool_caddy' -Status 'passed' -Detail $caddy
    }
}

if ($RequireTunnelTool) {
    $cloudflared = Get-No7CommandPath -Name 'cloudflared'
    if ($null -eq $cloudflared) {
        Add-Check -Name 'tool_cloudflared' -Status 'failed' -Detail 'cloudflared is required only for explicitly approved external access'
    }
    else {
        Add-Check -Name 'tool_cloudflared' -Status 'passed' -Detail $cloudflared
    }
}

foreach ($serviceProperty in $runtime.services.PSObject.Properties) {
    $serviceName = $serviceProperty.Name
    $service = $serviceProperty.Value
    $parts = [Uri]$service.url
    $listeners = Get-No7ListeningProcesses -Port $parts.Port
    if ($service.managed -and $listeners.Count -gt 0) {
        Add-Check -Name "port_$serviceName" -Status 'warning' -Detail "port $($parts.Port) is already listening; start.ps1 will refuse to take ownership of an unknown process"
    }
    elseif ($listeners.Count -gt 0) {
        Add-Check -Name "port_$serviceName" -Status 'passed' -Detail "port $($parts.Port) is listening for an unmanaged dependency or operator-managed service"
    }
    else {
        Add-Check -Name "port_$serviceName" -Status 'passed' -Detail "port $($parts.Port) is free"
    }
}

foreach ($serviceName in @('kanbo', 'lamplark')) {
    $service = $runtime.services.$serviceName
    if (-not $service.managed) { continue }
    # The canonical source paths come from the validated central config; there
    # is deliberately no fallback to an unrelated checkout.
    $expected = [string]$service.working_directory
    if (-not (Test-Path -LiteralPath $expected -PathType Container)) {
        Add-Check -Name "source_$serviceName" -Status 'failed' -Detail "expected source is unavailable: $expected"
    }
    elseif (-not (Test-Path -LiteralPath (Join-Path $expected 'package.json') -PathType Leaf)) {
        Add-Check -Name "source_$serviceName" -Status 'failed' -Detail "package.json is missing: $expected"
    }
    else {
        Add-Check -Name "source_$serviceName" -Status 'passed' -Detail $expected
    }
}

foreach ($dependencyProperty in $runtime.dependencies.PSObject.Properties) {
    $dependencyName = $dependencyProperty.Name
    $dependency = $dependencyProperty.Value
    if ($dependency.port -eq 0) {
        Add-Check -Name "dependency_$dependencyName" -Status 'not_configured' -Detail 'no authorized health port is configured'
        continue
    }
    if ($dependencyName -eq 'ai_server' -and -not $CheckVm100) {
        Add-Check -Name "dependency_$dependencyName" -Status 'not_checked' -Detail 'pass -CheckVm100 only after an operator configures an authorized private health port'
        continue
    }
    $probe = Test-No7TcpEndpoint -TargetHost $dependency.host -Port ([int]$dependency.port)
    $status = if ($probe.reachable) { 'passed' } else { 'failed' }
    Add-Check -Name "dependency_$dependencyName" -Status $status -Detail "$($dependency.host):$($dependency.port) $($probe.detail)"
}

$result = [pscustomobject]@{
    environment = $Environment
    local_url = $runtime.gateway.local_url
    public_url = $runtime.gateway.public_url
    ok = -not (@($checks | Where-Object { $_.status -eq 'failed' }).Count -gt 0)
    checks = @($checks)
}

if ($AsJson) {
    $result | ConvertTo-Json -Depth 8
}
else {
    $checks | Format-Table -AutoSize
    Write-Host "Local URL: $($runtime.gateway.local_url)"
    Write-Host "Public URL: $($runtime.gateway.public_url)"
    if (-not $result.ok) {
        Write-Error 'Environment check failed. No process was started or stopped.'
    }
}

if (-not $result.ok) { exit 1 }
