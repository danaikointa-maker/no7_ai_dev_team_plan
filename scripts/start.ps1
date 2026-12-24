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

function Assert-ExternalApproval {
    param(
        [Parameter(Mandatory = $true)] [string]$ApprovalPath,
        [Parameter(Mandatory = $true)] [psobject]$Runtime,
        [Parameter(Mandatory = $true)] [string]$ExpectedEnvironment
    )

    if ([string]::IsNullOrWhiteSpace($ApprovalPath) -or -not (Test-Path -LiteralPath $ApprovalPath -PathType Leaf)) {
        throw 'External access requires an operator-supplied, non-repository approval evidence file.'
    }
    try {
        $approval = Get-Content -LiteralPath $ApprovalPath -Raw -Encoding UTF8 | ConvertFrom-Json -Depth 8
    }
    catch {
        throw 'External approval evidence is not valid JSON.'
    }
    foreach ($name in @('environment', 'public_hostname', 'approved_by', 'approved_at', 'expires_at', 'release_commit')) {
        if ($null -eq $approval.PSObject.Properties[$name] -or [string]::IsNullOrWhiteSpace([string]$approval.$name)) {
            throw "External approval evidence is missing $name."
        }
    }
    $expectedHost = ([Uri]$Runtime.gateway.public_url).Host
    if ($approval.environment -ne $ExpectedEnvironment -or $approval.public_hostname -ne $expectedHost) {
        throw 'External approval evidence does not match the selected environment/public hostname.'
    }
    if ([DateTime]::Parse([string]$approval.expires_at).ToUniversalTime() -le [DateTime]::UtcNow) {
        throw 'External approval evidence has expired.'
    }
    $git = Get-No7CommandPath -Name 'git'
    if ($null -eq $git) { throw 'Git is required to bind external approval evidence to the reviewed release.' }
    $head = (& $git -C $Runtime.project_root rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $approval.release_commit -ne $head) {
        throw 'External approval evidence is not bound to the current reviewed Git commit.'
    }
}

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$plan = Get-No7RuntimeProcessPlan -ConfigPath $resolvedConfig -Environment $Environment

$caddy = Get-No7CommandPath -Name 'caddy'
if ($null -eq $caddy) { throw 'Caddy is required before any project service is started through the unified gateway.' }
if (-not (Test-Path -LiteralPath $plan.gateway.caddyfile -PathType Leaf)) {
    throw "Generated Caddyfile is missing: $($plan.gateway.caddyfile). Run setup-gateway.ps1 first."
}
& $caddy validate --config $plan.gateway.caddyfile --adapter caddyfile
if ($LASTEXITCODE -ne 0) { throw 'Caddy validation failed; no service was started.' }

# The read-only audit is intentionally mandatory. It prevents a convenient but
# unlicensed or incorrectly rooted checkout from becoming a public application.
$python = Get-No7Python
$frontendAudit = Join-Path (Get-No7ProjectRoot) 'scripts\verify_frontend_gateway.py'
& $python $frontendAudit --kanbo-dir $plan.services.kanbo.working_directory --lamplark-dir $plan.services.lamplark.working_directory --strict
if ($LASTEXITCODE -ne 0) {
    throw 'Frontend source/gateway audit failed; no process was started.'
}

foreach ($serviceName in @('kanbo', 'lamplark')) {
    $service = $plan.services.$serviceName
    if ($service.managed -and -not (Test-Path -LiteralPath (Join-Path $service.working_directory '.next\BUILD_ID') -PathType Leaf)) {
        throw "Production build marker is missing for $serviceName. Run its approved production build before start.ps1."
    }
}

$startedNames = New-Object System.Collections.Generic.List[string]
try {
    foreach ($serviceName in @('api', 'kanbo', 'lamplark', 'legacy_dashboard')) {
        $service = $plan.services.$serviceName
        if (-not $service.managed) { continue }
        Start-No7OwnedProcess -Plan $service -StateDirectory $plan.state_directory -Environment $Environment | Out-Null
        $startedNames.Add($serviceName)
        $probe = Wait-No7HttpEndpoint -Url $service.health_url -TimeoutSeconds 30
        if (-not $probe.reachable) {
            throw "$serviceName did not pass its real HTTP health probe: $($probe.detail)"
        }
    }

    Start-No7OwnedProcess -Plan $plan.gateway -StateDirectory $plan.state_directory -Environment $Environment | Out-Null
    $startedNames.Add('gateway')
    $gatewayUri = [Uri]$runtime.gateway.local_url
    $gatewayProbe = Test-No7TcpEndpoint -TargetHost $gatewayUri.Host -Port $gatewayUri.Port
    if (-not $gatewayProbe.reachable) {
        throw "Caddy did not listen on the configured local HTTPS port: $($gatewayProbe.detail)"
    }

    if ($ExternalAccess) {
        if (-not $runtime.external_access_enabled -or -not $runtime.cloudflare_access_required) {
            throw 'The selected profile does not authorize external access.'
        }
        Assert-ExternalApproval -ApprovalPath $ExternalApprovalFile -Runtime $runtime -ExpectedEnvironment $Environment
        $cloudflared = Get-No7CommandPath -Name 'cloudflared'
        if ($null -eq $cloudflared) { throw 'cloudflared is required for explicitly approved external access.' }
        if (-not (Test-Path -LiteralPath $plan.tunnel.config_path -PathType Leaf)) {
            throw "Validated tunnel config is missing: $($plan.tunnel.config_path). Run setup-tunnel.ps1 first."
        }
        if (-not (Test-Path -LiteralPath $runtime.gateway.caddy_root_ca_path -PathType Leaf)) {
            throw "Caddy public root certificate is missing: $($runtime.gateway.caddy_root_ca_path)."
        }
        $expectedTunnelConfig = ((Invoke-No7RuntimeConfig -Action 'render-tunnel' -ConfigPath $resolvedConfig -Environment $Environment) -join "`n").TrimEnd("`r", "`n") -replace "`r`n", "`n"
        $actualTunnelConfig = ((Get-Content -LiteralPath $plan.tunnel.config_path -Raw -Encoding UTF8).TrimEnd("`r", "`n")) -replace "`r`n", "`n"
        if ($actualTunnelConfig -ne $expectedTunnelConfig) {
            throw 'Tunnel config differs from the validated current runtime configuration; rerun setup-tunnel.ps1 after review.'
        }
        & $cloudflared --config $plan.tunnel.config_path tunnel ingress validate
        if ($LASTEXITCODE -ne 0) {
            throw 'cloudflared rejected the tunnel ingress configuration; tunnel process was not started.'
        }
        $tunnelPlan = [pscustomobject]@{
            name = 'tunnel'
            port = 0
            working_directory = $runtime.project_root
            command = @('cloudflared', '--config', [string]$plan.tunnel.config_path, 'tunnel', 'run')
            environment = [pscustomobject]@{}
        }
        Start-No7OwnedProcess -Plan $tunnelPlan -StateDirectory $plan.state_directory -Environment $Environment | Out-Null
        $startedNames.Add('tunnel')
    }

    Write-No7AutomationLog -Runtime $runtime -Action 'start' -Outcome 'started' -Detail ($startedNames -join ',')
    Write-Host ("Started project-owned components: " + ($startedNames -join ', '))
    Write-Host "Local URL: $($runtime.gateway.local_url)"
}
catch {
    $startupFailure = $_
    for ($index = $startedNames.Count - 1; $index -ge 0; $index -= 1) {
        $name = $startedNames[$index]
        try {
            Stop-No7OwnedProcess -StateDirectory $plan.state_directory -Environment $Environment -Name $name | Out-Null
        }
        catch {
            Write-Warning "Rollback could not stop project-owned component: $name" -WarningAction Continue
        }
    }
    try {
        Write-No7AutomationLog -Runtime $runtime -Action 'start' -Outcome 'failed' -Detail $startupFailure.Exception.Message
    }
    catch {
        Write-Warning 'Could not write startup failure automation log.' -WarningAction Continue
    }
    throw $startupFailure
}
