[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$EnableExternalAccess,
    [Parameter(Mandatory = $true)]
    [string]$ConfirmPublicHostname,
    [switch]$InspectExistingTunnel
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

if (-not $EnableExternalAccess) {
    throw 'This script is fail-closed. Pass -EnableExternalAccess only after Cloudflare Access and the security acceptance gates have been approved.'
}

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$expectedHostname = ([Uri]$runtime.gateway.public_url).Host
if ($ConfirmPublicHostname.Trim().ToLowerInvariant() -ne $expectedHostname.ToLowerInvariant()) {
    throw "Confirmation hostname does not match this profile. Expected: $expectedHostname"
}
if (-not $runtime.external_access_enabled) {
    throw 'external_access_enabled is false in the local configuration. This script will not change it; complete the acceptance gates, review the local config, and rerun.'
}
if (-not $runtime.cloudflare_access_required) {
    throw 'Cloudflare Access is not required by this profile, so external setup is refused.'
}

$cloudflared = Get-No7CommandPath -Name 'cloudflared'
if ($null -eq $cloudflared) {
    throw 'cloudflared was not found on PATH. Install the verified native binary; this script will not install or modify a global service.'
}
$rootCertificate = [string]$runtime.gateway.caddy_root_ca_path
if (-not (Test-Path -LiteralPath $rootCertificate -PathType Leaf)) {
    throw "Caddy public root certificate is missing: $rootCertificate. Run setup-gateway.ps1 -TrustLocalCA first."
}

$tunnelConfigPath = [string]$runtime.tunnel.config_path
Invoke-No7RuntimeConfig -Action 'render-tunnel' -ConfigPath $resolvedConfig -Environment $Environment -OutputPath $tunnelConfigPath | Out-Null
& $cloudflared --config $tunnelConfigPath tunnel ingress validate
if ($LASTEXITCODE -ne 0) {
    throw "cloudflared rejected the generated ingress configuration: $tunnelConfigPath"
}

Write-No7AutomationLog -Runtime $runtime -Action 'setup-tunnel' -Outcome 'validated_not_started' -Detail $tunnelConfigPath
Write-Host "Validated tunnel configuration: $tunnelConfigPath"
Write-Host 'This script did not install, stop, restart, or start any Windows cloudflared service or tunnel process.'

if ($InspectExistingTunnel) {
    Write-Host "Read-only tunnel inspection for: $($runtime.tunnel.name)"
    & $cloudflared tunnel info $runtime.tunnel.name
    if ($LASTEXITCODE -ne 0) {
        throw 'The configured tunnel could not be inspected. Check Cloudflare authentication and tunnel ownership; no service was changed.'
    }
}
