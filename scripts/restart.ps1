[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$ExternalAccess,
    [string]$ExternalApprovalFile
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
& (Join-Path $PSScriptRoot 'stop.ps1') -ConfigPath $resolvedConfig -Environment $Environment

$startArgs = @('-ConfigPath', $resolvedConfig, '-Environment', $Environment)
if ($ExternalAccess) {
    $startArgs += @('-ExternalAccess', '-ExternalApprovalFile', $ExternalApprovalFile)
}
& (Join-Path $PSScriptRoot 'start.ps1') @startArgs
