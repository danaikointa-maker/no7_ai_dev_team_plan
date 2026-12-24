[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$ConfigureGateway,
    [switch]$TrustLocalCA,
    [switch]$EnableExternalAccess,
    [string]$ConfirmPublicHostname,
    [switch]$InspectExistingTunnel
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
    $ConfigPath = Get-No7DefaultConfigPath
}

if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
    $example = Join-Path (Get-No7ProjectRoot) 'config\runtime.example.json'
    $parent = Split-Path -Parent $ConfigPath
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Copy-Item -LiteralPath $example -Destination $ConfigPath -ErrorAction Stop
    Write-Host "Created local runtime config: $ConfigPath"
    Write-Host 'Review source directories, OIDC values, and approved private dependency paths before starting any service.'
}

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
New-Item -ItemType Directory -Force -Path $runtime.state_directory | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $runtime.state_directory 'gateway') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $runtime.state_directory 'cloudflared') | Out-Null
Write-No7AutomationLog -Runtime $runtime -Action 'setup' -Outcome 'initialized' -Detail "environment=$Environment"

Write-Host "Validated central configuration for $Environment."
Write-Host "Local URL: $($runtime.gateway.local_url)"
Write-Host "Public URL: $($runtime.gateway.public_url)"
Write-Host 'No process, tunnel, or firewall rule has been created by the default setup action.'

if ($ConfigureGateway) {
    $gatewayArgs = @('-ConfigPath', $resolvedConfig, '-Environment', $Environment)
    if ($TrustLocalCA) { $gatewayArgs += '-TrustLocalCA' }
    & (Join-Path $PSScriptRoot 'setup-gateway.ps1') @gatewayArgs
}
elseif ($TrustLocalCA) {
    throw '-TrustLocalCA requires -ConfigureGateway so Caddy validates the generated configuration first.'
}

if ($EnableExternalAccess) {
    if (-not $ConfigureGateway) {
        throw '-EnableExternalAccess requires -ConfigureGateway and successful local HTTPS validation first.'
    }
    $tunnelArgs = @(
        '-ConfigPath', $resolvedConfig,
        '-Environment', $Environment,
        '-EnableExternalAccess',
        '-ConfirmPublicHostname', $ConfirmPublicHostname
    )
    if ($InspectExistingTunnel) { $tunnelArgs += '-InspectExistingTunnel' }
    & (Join-Path $PSScriptRoot 'setup-tunnel.ps1') @tunnelArgs
}
