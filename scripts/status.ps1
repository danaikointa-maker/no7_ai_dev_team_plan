[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [ValidateRange(1, 100)]
    [int]$ConnectionLogLines = 20,
    [switch]$WriteStatusFile,
    [switch]$AsJson,
    [switch]$FailOnUnhealthy
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$gatewayUri = [Uri]$runtime.gateway.local_url

$caddyListeners = Get-No7ListeningProcesses -Port $gatewayUri.Port
$gatewayHttp = Test-No7HttpEndpoint -Url $runtime.gateway.local_url
$certificate = Get-No7TlsCertificateStatus -TargetHost $gatewayUri.Host -ServerName $runtime.gateway.origin_server_name -Port $gatewayUri.Port

$serviceStatus = [ordered]@{}
foreach ($serviceProperty in $runtime.services.PSObject.Properties) {
    $serviceName = $serviceProperty.Name
    $service = $serviceProperty.Value
    $probe = Test-No7HttpEndpoint -Url $service.url
    $serviceStatus[$serviceName] = [ordered]@{
        url = $service.url
        managed = [bool]$service.managed
        reachable = [bool]$probe.reachable
        status_code = $probe.status_code
        detail = $probe.detail
    }
}

$dependencyStatus = [ordered]@{}
foreach ($dependencyProperty in $runtime.dependencies.PSObject.Properties) {
    $dependencyName = $dependencyProperty.Name
    $dependency = $dependencyProperty.Value
    $probe = Test-No7TcpEndpoint -TargetHost $dependency.host -Port ([int]$dependency.port)
    $dependencyStatus[$dependencyName] = [ordered]@{
        host = $dependency.host
        port = [int]$dependency.port
        reachable = [bool]$probe.reachable
        detail = $probe.detail
    }
}

if (-not $runtime.external_access_enabled) {
    $tunnelStatus = [ordered]@{
        state = 'disabled_by_config'
        name = $runtime.tunnel.name
        detail = 'No tunnel process is expected or claimed while external_access_enabled is false.'
    }
}
else {
    $matchedProcesses = @()
    try {
        $escapedName = [regex]::Escape([string]$runtime.tunnel.name)
        $matchedProcesses = @(
            Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" -ErrorAction Stop |
                Where-Object { $_.CommandLine -match $escapedName } |
                Select-Object ProcessId, CommandLine
        )
    }
    catch {
        $matchedProcesses = @()
    }
    $tunnelStatus = [ordered]@{
        state = if ($matchedProcesses.Count -gt 0) { 'matching_process_detected' } else { 'not_verified' }
        name = $runtime.tunnel.name
        matching_processes = $matchedProcesses.Count
        detail = if ($matchedProcesses.Count -gt 0) { 'A matching cloudflared command line was observed; process ownership and Cloudflare Access policy are not verified by this report.' } else { 'No matching cloudflared command line was observed. An existing system service is intentionally not claimed or controlled by this script.' }
    }
}

$logPath = Join-Path $runtime.state_directory 'logs\automation.jsonl'
$automationLogs = if (Test-Path -LiteralPath $logPath -PathType Leaf) {
    @(Get-Content -LiteralPath $logPath -Tail $ConnectionLogLines -ErrorAction Stop)
}
else {
    @()
}

$result = [ordered]@{
    report_version = 1
    collected_at = [DateTime]::UtcNow.ToString('o')
    source = 'native-runtime-status'
    environment = $Environment
    local_url = $runtime.gateway.local_url
    public_url = $runtime.gateway.public_url
    gateway = [ordered]@{
        listening_processes = $caddyListeners.Count
        https_reachable = [bool]$gatewayHttp.reachable
        http_status_code = $gatewayHttp.status_code
        http_detail = $gatewayHttp.detail
    }
    certificate = [ordered]@{
        reachable = [bool]$certificate.reachable
        trusted = [bool]$certificate.trusted
        expires_at = $certificate.expires_at
        days_remaining = $certificate.days_remaining
        detail = $certificate.detail
    }
    services = $serviceStatus
    dependencies = $dependencyStatus
    tunnel = $tunnelStatus
    automation_logs = $automationLogs
}

$unhealthy = @()
if (-not $gatewayHttp.reachable) { $unhealthy += 'gateway' }
if (-not $certificate.trusted) { $unhealthy += 'certificate' }
foreach ($entry in $serviceStatus.GetEnumerator()) {
    if (-not $entry.Value.reachable) { $unhealthy += "service:$($entry.Key)" }
}
foreach ($entry in $dependencyStatus.GetEnumerator()) {
    if ($entry.Value.port -ne 0 -and -not $entry.Value.reachable) { $unhealthy += "dependency:$($entry.Key)" }
}

if ($WriteStatusFile) {
    $statusDirectory = Join-Path $runtime.state_directory 'status'
    New-Item -ItemType Directory -Force -Path $statusDirectory | Out-Null
    $statusPath = Join-Path $statusDirectory "$Environment.json"
    $temporaryPath = "$statusPath.tmp"
    $result | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $temporaryPath -Encoding UTF8
    Move-Item -LiteralPath $temporaryPath -Destination $statusPath -Force
    Write-No7AutomationLog -Runtime $runtime -Action 'status' -Outcome 'written' -Detail $statusPath
}

if ($AsJson) {
    $result | ConvertTo-Json -Depth 12
}
else {
    Write-Host "Environment: $Environment"
    Write-Host "Local URL: $($runtime.gateway.local_url)"
    Write-Host "Public URL: $($runtime.gateway.public_url)"
    [pscustomobject]$result.gateway | Format-List
    [pscustomobject]$result.certificate | Format-List
    foreach ($entry in $serviceStatus.GetEnumerator()) {
        [pscustomobject]@{ component = $entry.Key; reachable = $entry.Value.reachable; status = $entry.Value.status_code; detail = $entry.Value.detail } | Format-Table -AutoSize
    }
    foreach ($entry in $dependencyStatus.GetEnumerator()) {
        [pscustomobject]@{ component = $entry.Key; reachable = $entry.Value.reachable; detail = $entry.Value.detail } | Format-Table -AutoSize
    }
    [pscustomobject]$tunnelStatus | Format-List
    if ($automationLogs.Count -gt 0) {
        Write-Host 'Recent project-owned automation log entries:'
        $automationLogs | ForEach-Object { Write-Host $_ }
    }
}

if ($FailOnUnhealthy -and $unhealthy.Count -gt 0) {
    Write-Error ("Unhealthy: " + ($unhealthy -join ', '))
    exit 1
}
