param([string]$ServerHost = "192.168.1.10")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$failed = $false
foreach ($name in @("git","node","npm","py","caddy","cloudflared")) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { Write-Host "[FOUND] $name" } else { Write-Host "[MISSING] $name"; $failed = $true }
}
foreach ($dir in @("resource/07-kanbo","resource/134-lamplark","apps/api")) {
    if (Test-Path -LiteralPath $dir) {
        Write-Host "[FOUND] $dir"
        if ($dir -like "resource/*") {
            $manifest = Join-Path $dir "package.json"
            if (Test-Path -LiteralPath $manifest) {
                $pkg = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
                Write-Host ("  Package: " + $pkg.name)
                Write-Host ("  Scripts: " + ($pkg.scripts.PSObject.Properties.Name -join ", "))
                foreach ($lock in @("package-lock.json","pnpm-lock.yaml","yarn.lock")) {
                    if (Test-Path (Join-Path $dir $lock)) { Write-Host "  Lockfile: $lock" }
                }
            } else { Write-Warning "Locate nested package.json before installation"; $failed = $true }
        }
    } else { Write-Warning "Missing $dir"; $failed = $true }
}
if (Get-Command git -ErrorAction SilentlyContinue) {
    git status --short
    $tracked = @(git ls-files -- resource/)
    if ($LASTEXITCODE -ne 0) { throw "Git inspection failed" }
    if ($tracked.Count -gt 0) { Write-Warning "Purchased resource files are tracked; do not push"; $failed = $true }
    git check-ignore -- resource/07-kanbo/ resource/134-lamplark/
    if ($LASTEXITCODE -ne 0) { Write-Warning "Check resource ignore rules"; $failed = $true }
}
foreach ($port in @(8080,3000,3001,8000,5173)) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 0) { Write-Warning "Port $port is occupied; inspect owning process before startup"; $failed = $true }
    else { Write-Host "[FREE] $port" }
}
$ssh = Test-NetConnection -ComputerName $ServerHost -Port 22 -InformationLevel Quiet
Write-Host "VM100 SSH TCP reachable: $ssh"
if (-not $ssh) { $failed = $true }
Write-Host "Preflight only: no installation, no cloud changes, no runtime validation."
if ($failed) { exit 1 }
exit 0
