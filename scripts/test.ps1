[CmdletBinding()]
param(
    [string]$ConfigPath,
    [ValidateSet('development', 'staging', 'production')]
    [string]$Environment = 'development',
    [switch]$PythonOnly
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'lib\No7.Runtime.psm1') -Force
Assert-No7Windows

$resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
$runtime = Get-No7RuntimeDescription -ConfigPath $resolvedConfig -Environment $Environment
$plan = Get-No7RuntimeProcessPlan -ConfigPath $resolvedConfig -Environment $Environment
$root = Get-No7ProjectRoot
$python = Get-No7Python

Invoke-No7RuntimeConfig -Action 'check' -ConfigPath $resolvedConfig -Environment $Environment | Out-Null
& $python -m ruff check apps/api scripts
if ($LASTEXITCODE -ne 0) { throw 'Ruff check failed.' }
& $python -m ruff format --check apps/api scripts
if ($LASTEXITCODE -ne 0) { throw 'Ruff format check failed.' }
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Python test suite failed.' }

$caddy = Get-No7CommandPath -Name 'caddy'
if ($null -ne $caddy -and (Test-Path -LiteralPath $plan.gateway.caddyfile -PathType Leaf)) {
    & $caddy validate --config $plan.gateway.caddyfile --adapter caddyfile
    if ($LASTEXITCODE -ne 0) { throw 'Caddy validation failed.' }
}
else {
    Write-Host 'Caddy validation skipped: Caddy or generated Caddyfile is unavailable.'
}

if ($PythonOnly) {
    Write-No7AutomationLog -Runtime $runtime -Action 'test' -Outcome 'python_only_passed' -Detail 'Frontend source/build gates intentionally not run.'
    Write-Host 'Python-only validation passed. This is not frontend/gateway acceptance evidence.'
    exit 0
}

$frontendAudit = Join-Path $root 'scripts\verify_frontend_gateway.py'
& $python $frontendAudit --kanbo-dir $plan.services.kanbo.working_directory --lamplark-dir $plan.services.lamplark.working_directory --strict
if ($LASTEXITCODE -ne 0) { throw 'Licensed frontend source/gateway audit failed.' }

$node = Get-No7CommandPath -Name 'node'
$npm = Get-No7CommandPath -Name 'npm'
if ($null -eq $node -or $null -eq $npm) { throw 'Node.js 22 and npm are required for frontend validation.' }
$nodeVersion = (& $node --version).Trim().TrimStart('v')
$nodeMajor = [int]($nodeVersion.Split('.')[0])
if ($nodeMajor -lt 22) { throw "Node.js 22 or newer is required; found $nodeVersion." }

foreach ($serviceName in @('kanbo', 'lamplark')) {
    $source = [string]$plan.services.$serviceName.working_directory
    Push-Location $source
    try {
        & $npm ci --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "$serviceName npm ci failed." }
        & $npm run typecheck
        if ($LASTEXITCODE -ne 0) { throw "$serviceName typecheck failed." }
        if ($serviceName -eq 'kanbo') {
            & $npm run verify
        }
        else {
            & $npm run test:phase-a
            if ($LASTEXITCODE -eq 0) { & $npm run build }
        }
        if ($LASTEXITCODE -ne 0) { throw "$serviceName regression/build validation failed." }
    }
    finally {
        Pop-Location
    }
}

Write-No7AutomationLog -Runtime $runtime -Action 'test' -Outcome 'passed' -Detail 'Python, source audit, frontend regression, and available Caddy validation passed.'
Write-Host 'All requested local test gates passed.'
