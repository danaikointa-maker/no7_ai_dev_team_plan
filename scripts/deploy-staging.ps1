[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')]
    [string]$ReleaseId,
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^/etc/no7-officer/staging/approvals/[A-Za-z0-9._-]+\.json$')]
    [string]$RemoteApprovalFile,
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z_][A-Za-z0-9_-]{0,31}$')]
    [string]$SshUser,
    [Parameter(Mandatory = $true)]
    [string]$SshHost,
    [Parameter(Mandatory = $true)]
    [string]$KnownHostsFile,
    [string]$IdentityFile,
    [switch]$InitialDeployment,
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

Invoke-No7Vm100Deploy -Environment staging -ReleaseId $ReleaseId -RemoteApprovalFile $RemoteApprovalFile -SshUser $SshUser -SshHost $SshHost -KnownHostsFile $KnownHostsFile -IdentityFile $IdentityFile -InitialDeployment:$InitialDeployment -Apply:$Apply
