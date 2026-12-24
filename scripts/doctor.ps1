[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$AsJson
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$checks = New-Object System.Collections.Generic.List[object]
function Add-DoctorCheck {
    param([string]$Name, [string]$Status, [string]$Detail)
    $checks.Add([pscustomobject]@{ name = $Name; status = $Status; detail = $Detail })
}

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$plan = Get-No7RuntimeProcessPlan -ConfigPath $resolvedConfig -Environment $Environment

try {
    Invoke-No7RuntimeConfig -Action 'check' -ConfigPath $resolvedConfig -Environment $Environment | Out-Null
    Add-DoctorCheck -Name 'runtime_config' -Status 'passed' -Detail 'validated fail-closed central configuration'
}
catch {
    Add-DoctorCheck -Name 'runtime_config' -Status 'failed' -Detail $_.Exception.Message
}

$python = Get-No7Python
$frontendAudit = Join-Path (Get-No7ProjectRoot) 'scripts\verify_frontend_gateway.py'
& $python $frontendAudit --kanbo-dir $plan.services.kanbo.working_directory --lamplark-dir $plan.services.lamplark.working_directory --strict | Out-Host
if ($LASTEXITCODE -eq 0) {
    Add-DoctorCheck -Name 'frontend_gateway_audit' -Status 'passed' -Detail 'licensed source, basePath and browser-path gate passed'
}
else {
    Add-DoctorCheck -Name 'frontend_gateway_audit' -Status 'failed' -Detail 'See JSON audit above; no source was modified.'
}

$caddy = Get-No7CommandPath -Name 'caddy'
if ($null -eq $caddy) {
    Add-DoctorCheck -Name 'caddy' -Status 'not_configured' -Detail 'Caddy is not on PATH.'
}
elseif (-not (Test-Path -LiteralPath $plan.gateway.caddyfile -PathType Leaf)) {
    Add-DoctorCheck -Name 'caddy' -Status 'not_configured' -Detail 'Generated Caddyfile is absent; run setup-gateway.ps1.'
}
else {
    & $caddy validate --config $plan.gateway.caddyfile --adapter caddyfile
    if ($LASTEXITCODE -eq 0) {
        Add-DoctorCheck -Name 'caddy' -Status 'passed' -Detail 'Generated Caddyfile accepted by Caddy.'
    }
    else {
        Add-DoctorCheck -Name 'caddy' -Status 'failed' -Detail 'Caddy rejected the generated configuration.'
    }
}

$cloudflared = Get-No7CommandPath -Name 'cloudflared'
if ($null -eq $cloudflared) {
    Add-DoctorCheck -Name 'cloudflared' -Status 'not_configured' -Detail 'cloudflared is not on PATH; this is expected for local-only mode.'
}
elseif (-not $runtime.external_access_enabled) {
    Add-DoctorCheck -Name 'cloudflared' -Status 'disabled_by_config' -Detail 'External access remains intentionally disabled.'
}
else {
    Add-DoctorCheck -Name 'cloudflared' -Status 'requires_acceptance' -Detail 'Run setup-tunnel.ps1 only with reviewed Access/tunnel evidence.'
}

$gatewayUri = [Uri]$runtime.gateway.local_url
$certificate = Get-No7TlsCertificateStatus -TargetHost $gatewayUri.Host -ServerName $runtime.gateway.origin_server_name -Port $gatewayUri.Port
$certificateStatus = if (-not $certificate.reachable) { 'not_running' } elseif ($certificate.trusted) { 'passed' } else { 'failed' }
Add-DoctorCheck -Name 'local_certificate' -Status $certificateStatus -Detail $certificate.detail

$result = [pscustomobject]@{
    environment = $Environment
    local_url = $runtime.gateway.local_url
    public_url = $runtime.gateway.public_url
    ok = -not (@($checks | Where-Object { $_.status -eq 'failed' }).Count -gt 0)
    checks = @($checks)
}
$doctorOutcome = if ($result.ok) { 'passed' } else { 'findings' }
Write-No7AutomationLog -Runtime $runtime -Action 'doctor' -Outcome $doctorOutcome -Detail 'Read-only diagnostics completed.'

if ($AsJson) {
    $result | ConvertTo-Json -Depth 8
}
else {
    $checks | Format-Table -AutoSize
    Write-Host 'doctor.ps1 made no configuration, process, service, firewall, tunnel or source change.'
}

if (-not $result.ok) { exit 1 }
