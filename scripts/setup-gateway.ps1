[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$TrustLocalCA
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$caddy = Get-No7CommandPath -Name 'caddy'
if ($null -eq $caddy) {
    throw 'Caddy was not found on PATH. Install a verified native Windows Caddy binary, then rerun this script. Docker and WSL2 are not required.'
}

$gatewayDirectory = Join-Path $runtime.state_directory 'gateway'
New-Item -ItemType Directory -Force -Path $gatewayDirectory | Out-Null
$caddyfile = Join-Path $gatewayDirectory 'Caddyfile'
Invoke-No7RuntimeConfig -Action 'render-caddy' -ConfigPath $resolvedConfig -Environment $Environment -OutputPath $caddyfile | Out-Null

& $caddy validate --config $caddyfile --adapter caddyfile
if ($LASTEXITCODE -ne 0) {
    throw "Caddy rejected the generated configuration: $caddyfile"
}

Write-No7AutomationLog -Runtime $runtime -Action 'setup-gateway' -Outcome 'validated' -Detail $caddyfile
Write-Host "Caddy configuration validated: $caddyfile"
Write-Host "It will bind only $($runtime.gateway.listen_host):$(([Uri]$runtime.gateway.local_url).Port) when start.ps1 is used."

if (-not $TrustLocalCA) {
    Write-Host 'The local Caddy CA has not been trusted by this script. After reviewing the generated config, rerun with -TrustLocalCA from an elevated PowerShell session.'
    exit 0
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
$administratorRole = [Security.Principal.WindowsBuiltInRole]::Administrator
if (-not $principal.IsInRole($administratorRole)) {
    throw 'Trusting Caddy''s local CA changes the Windows trust store and requires an elevated PowerShell session.'
}

# Caddy owns the private key in its own data directory. This command adds only
# its public local root certificate to the Windows trust store.
& $caddy trust --config $caddyfile --adapter caddyfile
if ($LASTEXITCODE -ne 0) {
    throw 'Caddy could not install its local root CA into the Windows trust store.'
}

$rootCertificate = Get-No7CaddyRootCertificate
if ($null -eq $rootCertificate) {
    throw 'Caddy trust completed but the public local root certificate could not be located for cloudflared caPool.'
}
$destination = [string]$runtime.gateway.caddy_root_ca_path
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
Copy-Item -LiteralPath $rootCertificate -Destination $destination -Force
Write-No7AutomationLog -Runtime $runtime -Action 'setup-gateway' -Outcome 'local_ca_trusted' -Detail $destination
Write-Host "Trusted Caddy local CA and copied its public root certificate to: $destination"
