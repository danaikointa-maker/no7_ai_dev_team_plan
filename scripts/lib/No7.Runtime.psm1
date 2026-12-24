Set-StrictMode -Version Latest

# Shared, deliberately narrow helpers for the native No7 runtime scripts.  The
# module invokes only the validated Python configuration helper; it never evaluates
# a shell string or uses an unbounded process-kill command.

function Get-No7ProjectRoot {
    [CmdletBinding()]
    param()

    return (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}

function Assert-No7Windows {
    [CmdletBinding()]
    param()

    if ($env:OS -ne 'Windows_NT') {
        throw 'These native runtime scripts must run on Windows. They do not require Docker or WSL2.'
    }
    if ($PSVersionTable.PSVersion.Major -lt 7) {
        throw 'PowerShell 7 or newer is required for the native runtime scripts; Windows PowerShell 5.1 is not supported.'
    }
}

function Get-No7Python {
    [CmdletBinding()]
    param()

    $venv = Join-Path (Get-No7ProjectRoot) '.venv'
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
        return $venvPython
    }
    if (Test-Path -LiteralPath $venv -PathType Container) {
        throw 'The project virtual environment is incomplete: .venv\Scripts\python.exe is missing. Repair the approved environment before retrying; global fallback is disabled.'
    }
    foreach ($candidate in @('py', 'python')) {
        $command = Get-Command $candidate -CommandType Application -ErrorAction SilentlyContinue
        if ($null -ne $command) {
            return $command.Source
        }
    }
    throw 'Python 3.11 or newer is required. Install it natively and rerun scripts/check-environment.ps1.'
}

function Get-No7DefaultConfigPath {
    [CmdletBinding()]
    param()

    return (Join-Path (Get-No7ProjectRoot) 'config\runtime.local.json')
}

function Resolve-No7ConfigPath {
    [CmdletBinding()]
    param(
        [string]$ConfigPath
    )

    $candidate = $ConfigPath
    if ([string]::IsNullOrWhiteSpace($candidate)) {
        $candidate = Get-No7DefaultConfigPath
    }
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        throw "Runtime configuration not found: $candidate. Run scripts/setup.ps1 first; do not edit the tracked example in place."
    }
    return (Resolve-Path -LiteralPath $candidate).Path
}

function Assert-No7RuntimeProjectRoot {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [psobject]$Runtime
    )

    $expected = (Resolve-Path -LiteralPath (Get-No7ProjectRoot)).Path
    $actual = (Resolve-Path -LiteralPath ([string]$Runtime.project_root)).Path
    if (-not [string]::Equals($actual, $expected, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Runtime config project_root must be this reviewed checkout: $expected"
    }
}

function Invoke-No7RuntimeConfig {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('check', 'describe', 'process-plan', 'render-caddy', 'render-tunnel')]
        [string]$Action,
        [Parameter(Mandatory = $true)]
        [string]$ConfigPath,
        [Parameter(Mandatory = $true)]
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment,
        [string]$OutputPath
    )

    $python = Get-No7Python
    $scriptPath = Join-Path (Get-No7ProjectRoot) 'scripts\runtime_config.py'
    $arguments = @($scriptPath, '--config', $ConfigPath, '--environment', $Environment, $Action)
    if (-not [string]::IsNullOrWhiteSpace($OutputPath)) {
        $arguments += @('--output', $OutputPath)
    }
    $output = & $python @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Runtime configuration validation failed for $Environment."
    }
    return $output
}

function Get-No7RuntimeDescription {
    [CmdletBinding()]
    param(
        [string]$ConfigPath,
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment = 'development'
    )

    $resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
    $document = Invoke-No7RuntimeConfig -Action 'describe' -ConfigPath $resolvedConfig -Environment $Environment
    $runtime = $document | ConvertFrom-Json -Depth 16
    Assert-No7RuntimeProjectRoot -Runtime $runtime
    return $runtime
}

function Get-No7RuntimeProcessPlan {
    [CmdletBinding()]
    param(
        [string]$ConfigPath,
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment = 'development'
    )

    $resolvedConfig = Resolve-No7ConfigPath -ConfigPath $ConfigPath
    $document = Invoke-No7RuntimeConfig -Action 'process-plan' -ConfigPath $resolvedConfig -Environment $Environment
    return ($document | ConvertFrom-Json -Depth 16)
}

function Get-No7CommandPath {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        return $null
    }
    return $command.Source
}

function Test-No7TcpEndpoint {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$TargetHost,
        [Parameter(Mandatory = $true)]
        [int]$Port,
        [int]$TimeoutMilliseconds = 2000
    )

    if ($Port -eq 0) {
        return [pscustomobject]@{
            reachable = $false
            detail = 'not configured'
        }
    }
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $task = $client.ConnectAsync($TargetHost, $Port)
        if (-not $task.Wait($TimeoutMilliseconds)) {
            return [pscustomobject]@{
                reachable = $false
                detail = 'timeout'
            }
        }
        if ($client.Connected) {
            return [pscustomobject]@{
                reachable = $true
                detail = 'connected'
            }
        }
        return [pscustomobject]@{
            reachable = $false
            detail = 'not connected'
        }
    }
    catch {
        return [pscustomobject]@{
            reachable = $false
            detail = $_.Exception.Message
        }
    }
    finally {
        $client.Dispose()
    }
}

function Test-No7HttpEndpoint {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Url,
        [int]$TimeoutSeconds = 5
    )

    try {
        # Status/health probes must stay at their validated loopback endpoint;
        # do not follow an unexpected redirect to another host.
        $response = Invoke-WebRequest -Uri $Url -Method Get -UseBasicParsing -MaximumRedirection 0 -TimeoutSec $TimeoutSeconds -ErrorAction Stop
        return [pscustomobject]@{
            reachable = $true
            status_code = [int]$response.StatusCode
            detail = 'http response received'
        }
    }
    catch {
        return [pscustomobject]@{
            reachable = $false
            status_code = $null
            detail = $_.Exception.Message
        }
    }
}

function Get-No7TlsCertificateStatus {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$TargetHost,
        [Parameter(Mandatory = $true)]
        [string]$ServerName,
        [Parameter(Mandatory = $true)]
        [int]$Port,
        [int]$TimeoutMilliseconds = 3000
    )

    $client = New-Object System.Net.Sockets.TcpClient
    $stream = $null
    $tcpConnected = $false
    try {
        $task = $client.ConnectAsync($TargetHost, $Port)
        if (-not $task.Wait($TimeoutMilliseconds)) {
            return [pscustomobject]@{ reachable = $false; trusted = $false; expires_at = $null; days_remaining = $null; detail = 'timeout' }
        }
        if (-not $client.Connected) {
            return [pscustomobject]@{ reachable = $false; trusted = $false; expires_at = $null; days_remaining = $null; detail = 'not connected' }
        }
        $tcpConnected = $true
        # Do not install an accept-any callback. AuthenticateAsClient checks both
        # the intended SNI hostname and the Windows trust chain.
        $stream = New-Object System.Net.Security.SslStream($client.GetStream(), $false)
        try {
            $stream.AuthenticateAsClient($ServerName)
        }
        catch {
            return [pscustomobject]@{
                reachable = $tcpConnected
                trusted = $false
                expires_at = $null
                days_remaining = $null
                detail = "TLS hostname or trust validation failed: $($_.Exception.Message)"
            }
        }
        $certificate = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($stream.RemoteCertificate)
        $expiration = $certificate.NotAfter.ToUniversalTime()
        $daysRemaining = [math]::Floor(($expiration - [DateTime]::UtcNow).TotalDays)
        return [pscustomobject]@{
            reachable = $true
            trusted = $true
            expires_at = $expiration.ToString('o')
            days_remaining = $daysRemaining
            detail = 'trusted certificate chain and hostname'
        }
    }
    catch {
        return [pscustomobject]@{
            reachable = $tcpConnected
            trusted = $false
            expires_at = $null
            days_remaining = $null
            detail = $_.Exception.Message
        }
    }
    finally {
        if ($null -ne $stream) { $stream.Dispose() }
        $client.Dispose()
    }
}

function Get-No7ListeningProcesses {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )

    $connections = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    if ($null -eq $connections) {
        return @()
    }
    return @($connections | Select-Object LocalAddress, LocalPort, OwningProcess)
}

function Get-No7CaddyRootCertificate {
    [CmdletBinding()]
    param()

    $candidates = @()
    if (-not [string]::IsNullOrWhiteSpace($env:APPDATA)) {
        $candidates += (Join-Path $env:APPDATA 'Caddy\pki\authorities\local\root.crt')
    }
    if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'Caddy\pki\authorities\local\root.crt')
    }
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

function Write-No7AutomationLog {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [psobject]$Runtime,
        [Parameter(Mandatory = $true)]
        [string]$Action,
        [Parameter(Mandatory = $true)]
        [string]$Outcome,
        [string]$Detail = ''
    )

    $directory = Join-Path $Runtime.state_directory 'logs'
    New-Item -ItemType Directory -Force -Path $directory | Out-Null
    $entry = [ordered]@{
        timestamp = [DateTime]::UtcNow.ToString('o')
        action = $Action
        outcome = $Outcome
        detail = $Detail
    }
    $entry | ConvertTo-Json -Compress | Add-Content -LiteralPath (Join-Path $directory 'automation.jsonl') -Encoding UTF8
}

function Assert-No7PrivateServerAddress {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Address
    )

    [System.Net.IPAddress]$parsed = $null
    if (-not [System.Net.IPAddress]::TryParse($Address, [ref]$parsed)) {
        throw 'VM100 address must be a literal private IP address, not a hostname.'
    }
    $bytes = $parsed.GetAddressBytes()
    $isPrivateV4 = $bytes.Length -eq 4 -and (
        $bytes[0] -eq 10 -or
        ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or
        ($bytes[0] -eq 192 -and $bytes[1] -eq 168)
    )
    if (-not $isPrivateV4) {
        throw 'VM100 address must be RFC1918 private IPv4; public deployment targets are refused.'
    }
}

function Invoke-No7Vm100Deploy {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('staging', 'production')]
        [string]$Environment,
        [Parameter(Mandatory = $true)]
        [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')]
        [string]$ReleaseId,
        [Parameter(Mandatory = $true)]
        [ValidatePattern('^/etc/no7-officer/(staging|production)/approvals/[A-Za-z0-9._-]+\.json$')]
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

    Assert-No7PrivateServerAddress -Address $SshHost
    $expectedApprovalPrefix = "/etc/no7-officer/$Environment/approvals/"
    if (-not $RemoteApprovalFile.StartsWith($expectedApprovalPrefix, [System.StringComparison]::Ordinal)) {
        throw "Remote approval file must belong to the selected $Environment environment."
    }
    if (-not $Apply) {
        throw 'Remote deployment is fail-closed. Pass -Apply only after release/approval review.'
    }
    if (-not (Test-Path -LiteralPath $KnownHostsFile -PathType Leaf)) {
        throw "Known-hosts file is required for strict SSH verification: $KnownHostsFile"
    }
    $resolvedKnownHosts = (Resolve-Path -LiteralPath $KnownHostsFile).Path
    if (-not [string]::IsNullOrWhiteSpace($IdentityFile) -and -not (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
        throw "SSH identity file is missing: $IdentityFile"
    }
    $resolvedIdentity = if ([string]::IsNullOrWhiteSpace($IdentityFile)) { $null } else { (Resolve-Path -LiteralPath $IdentityFile).Path }
    $ssh = Get-No7CommandPath -Name 'ssh'
    if ($null -eq $ssh) { throw 'OpenSSH client was not found on PATH.' }

    # All dynamic remote tokens are constrained by parameter validation. The
    # command executes only the reviewed release's fixed deploy script; callers
    # cannot provide an arbitrary remote shell fragment or source path.
    $remoteRoot = if ($Environment -eq 'staging') { '/opt/no7-officer-stage' } else { '/opt/no7-officer' }
    $remoteArguments = @(
        "$remoteRoot/releases/$ReleaseId/scripts/deploy.sh",
        '--environment', $Environment,
        '--release-id', $ReleaseId,
        '--approval-file', $RemoteApprovalFile,
        '--apply'
    )
    if ($InitialDeployment) { $remoteArguments += '--initial-deployment' }
    # Non-interactive sudo fails closed when the approved VM100 policy is absent;
    # it must never turn a deployment wrapper into a password prompt/session.
    $remoteCommand = 'sudo -n -- ' + ($remoteArguments -join ' ')
    $sshArguments = @(
        '-o', 'BatchMode=yes',
        '-o', 'StrictHostKeyChecking=yes',
        '-o', "UserKnownHostsFile=$resolvedKnownHosts"
    )
    if ($null -ne $resolvedIdentity) { $sshArguments += @('-i', $resolvedIdentity) }
    $sshArguments += @("$SshUser@$SshHost", $remoteCommand)

    & $ssh @sshArguments
    if ($LASTEXITCODE -ne 0) {
        throw 'VM100 deploy command failed. The SSH host key was not bypassed and no fallback target was used.'
    }
}

function Get-No7ProcessRecordPath {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$StateDirectory,
        [Parameter(Mandatory = $true)]
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment,
        [Parameter(Mandatory = $true)]
        [ValidatePattern('^[a-z_]+$')]
        [string]$Name
    )

    return (Join-Path $StateDirectory ("processes\$Environment\$Name.json"))
}

function Get-No7ProcessRecord {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$RecordPath
    )

    if (-not (Test-Path -LiteralPath $RecordPath -PathType Leaf)) {
        return $null
    }
    try {
        return (Get-Content -LiteralPath $RecordPath -Raw -Encoding UTF8 | ConvertFrom-Json -Depth 8)
    }
    catch {
        throw "Project process record is invalid: $RecordPath"
    }
}

function Test-No7ProcessRecordOwnership {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [psobject]$Record
    )

    try {
        $process = Get-Process -Id ([int]$Record.pid) -ErrorAction Stop
        $recordStart = [DateTime]::Parse([string]$Record.started_at).ToUniversalTime()
        $actualStart = $process.StartTime.ToUniversalTime()
        return [math]::Abs(($actualStart - $recordStart).TotalSeconds) -lt 2
    }
    catch {
        return $false
    }
}

function ConvertTo-No7WindowsCommandLineArgument {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyString()]
        [string]$Value
    )

    # Start-Process ultimately receives one Windows command-line string. Quote
    # each already-validated argv value with the documented CommandLineToArgvW
    # backslash rules so paths such as `D:\No7 Office\...` are not split or
    # reinterpreted by a shell.
    if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') {
        return $Value
    }
    $builder = New-Object System.Text.StringBuilder
    [void]$builder.Append('"')
    $backslashes = 0
    foreach ($character in $Value.ToCharArray()) {
        if ($character -eq '\') {
            $backslashes += 1
            continue
        }
        if ($character -eq '"') {
            [void]$builder.Append(('\' * (($backslashes * 2) + 1)))
            [void]$builder.Append('"')
        }
        else {
            [void]$builder.Append(('\' * $backslashes))
            [void]$builder.Append($character)
        }
        $backslashes = 0
    }
    [void]$builder.Append(('\' * ($backslashes * 2)))
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Assert-No7ApprovedProcessCommand {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [Parameter(Mandatory = $true)]
        [psobject]$Plan,
        [Parameter(Mandatory = $true)]
        [string[]]$Command
    )

    switch ($Name) {
        'kanbo' {
            $expected = @('npm', 'run', 'start', '--', '--hostname', [string]$Plan.host, '--port', [string][int]$Plan.port)
        }
        'lamplark' {
            $expected = @('npm', 'run', 'start', '--', '--hostname', [string]$Plan.host, '--port', [string][int]$Plan.port)
        }
        'legacy_dashboard' {
            $expected = @('npm', 'run', 'preview', '--', '--host', [string]$Plan.host, '--port', [string][int]$Plan.port)
        }
        'api' {
            $expected = @($Command[0], '-m', 'uvicorn', 'no7_api.main:app', '--host', [string]$Plan.host, '--port', [string][int]$Plan.port)
        }
        'gateway' {
            $expected = @('caddy', 'run', '--config', [string]$Plan.caddyfile, '--adapter', 'caddyfile')
        }
        'tunnel' {
            $expected = @('cloudflared', '--config', [string]$Command[2], 'tunnel', 'run')
        }
        default {
            throw "Process plan has an unsupported component name: $Name"
        }
    }
    if ($Command.Count -ne $expected.Count) {
        throw "Process plan for $Name does not match its approved command template."
    }
    for ($index = 0; $index -lt $expected.Count; $index += 1) {
        if ($Command[$index] -cne $expected[$index]) {
            throw "Process plan for $Name does not match its approved command template."
        }
    }
}

function Start-No7OwnedProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [psobject]$Plan,
        [Parameter(Mandatory = $true)]
        [string]$StateDirectory,
        [Parameter(Mandatory = $true)]
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment
    )

    $name = [string]$Plan.name
    if ($name -notmatch '^[a-z_]+$') { throw 'Process plan has an invalid name.' }
    $command = @($Plan.command | ForEach-Object { [string]$_ })
    if ($command.Count -lt 1) { throw "Process plan for $name has no command." }
    if ($command[0].ToLowerInvariant() -notin @('caddy', 'cloudflared', 'npm', 'py', 'python', 'python.exe')) {
        throw "Process plan for $name requests an unapproved executable."
    }
    Assert-No7ApprovedProcessCommand -Name $name -Plan $Plan -Command $command
    # Resolve only after validating the symbolic command; config cannot supply an
    # arbitrary executable path. Diagnostics, tests and the API share this choice.
    if ($name -eq 'api') {
        $command[0] = Get-No7Python
    }
    $workingDirectory = [string]$Plan.working_directory
    if (-not (Test-Path -LiteralPath $workingDirectory -PathType Container)) {
        throw "Working directory for $name is missing: $workingDirectory"
    }
    $recordPath = Get-No7ProcessRecordPath -StateDirectory $StateDirectory -Environment $Environment -Name $name
    $existing = Get-No7ProcessRecord -RecordPath $recordPath
    if ($null -ne $existing -and (Test-No7ProcessRecordOwnership -Record $existing)) {
        throw "Project-owned $name is already running with PID $($existing.pid)."
    }
    if ($null -ne $existing) {
        Remove-Item -LiteralPath $recordPath -Force
    }
    $ports = if ($null -ne $Plan.PSObject.Properties['ports']) {
        @($Plan.ports | ForEach-Object { [int]$_ })
    }
    else {
        @([int]$Plan.port)
    }
    if ($ports.Count -eq 0 -or @($ports | Select-Object -Unique).Count -ne $ports.Count) {
        throw "Process plan for $name has an invalid port list."
    }
    foreach ($port in $ports) {
        if ($port -lt 0 -or $port -gt 65535) {
            throw "Process plan for $name has an invalid port."
        }
        if ($port -eq 0) { continue }
        $listeners = Get-No7ListeningProcesses -Port $port
        if ($listeners.Count -gt 0) {
            throw "Port $port is already listening. Refusing to take ownership of an unknown process for $name."
        }
    }

    $logsDirectory = Join-Path $StateDirectory 'logs'
    New-Item -ItemType Directory -Force -Path $logsDirectory | Out-Null
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    $stdoutPath = Join-Path $logsDirectory ("$name-$stamp.stdout.log")
    $stderrPath = Join-Path $logsDirectory ("$name-$stamp.stderr.log")

    $savedEnvironment = @{}
    $processResolutionVariables = @('PATH', 'PATHEXT', 'COMSPEC', 'PSMODULEPATH', 'PYTHONHOME', 'NODE_OPTIONS')
    foreach ($property in $Plan.environment.PSObject.Properties) {
        $variableName = [string]$property.Name
        $variableValue = [string]$property.Value
        if ($variableName -match '(PASSWORD|SECRET|TOKEN|PRIVATE_KEY|API_KEY)$' -and -not $variableName.EndsWith('_KEY_ID')) {
            throw "Process plan for $name contains a secret-bearing environment key."
        }
        if ($processResolutionVariables -contains $variableName.ToUpperInvariant()) {
            throw "Process plan for $name attempts to override a process-resolution environment variable."
        }
        if ($variableValue.IndexOfAny([char[]]"`0`r`n") -ge 0) {
            throw "Process plan for $name contains an invalid environment value."
        }
        $savedEnvironment[$variableName] = [Environment]::GetEnvironmentVariable($variableName, 'Process')
        [Environment]::SetEnvironmentVariable($variableName, $variableValue, 'Process')
    }
    try {
        $arguments = @()
        if ($command.Count -gt 1) { $arguments = $command[1..($command.Count - 1)] }
        $argumentLine = ($arguments | ForEach-Object { ConvertTo-No7WindowsCommandLineArgument -Value $_ }) -join ' '
        $started = Start-Process -FilePath $command[0] -ArgumentList $argumentLine -WorkingDirectory $workingDirectory -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
    }
    finally {
        foreach ($variableName in $savedEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($variableName, $savedEnvironment[$variableName], 'Process')
        }
    }

    Start-Sleep -Milliseconds 150
    $actual = Get-Process -Id $started.Id -ErrorAction Stop
    $record = [ordered]@{
        version = 1
        name = $name
        environment = $Environment
        pid = $started.Id
        started_at = $actual.StartTime.ToUniversalTime().ToString('o')
        port = [int]$Plan.port
        ports = $ports
        command = $command
        working_directory = $workingDirectory
        stdout = $stdoutPath
        stderr = $stderrPath
    }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $recordPath) | Out-Null
    $record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $recordPath -Encoding UTF8
    return [pscustomobject]$record
}

function Stop-No7OwnedProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$StateDirectory,
        [Parameter(Mandatory = $true)]
        [ValidateSet('development', 'staging', 'production')]
        [string]$Environment,
        [Parameter(Mandatory = $true)]
        [ValidatePattern('^[a-z_]+$')]
        [string]$Name
    )

    $recordPath = Get-No7ProcessRecordPath -StateDirectory $StateDirectory -Environment $Environment -Name $Name
    $record = Get-No7ProcessRecord -RecordPath $recordPath
    if ($null -eq $record) {
        return [pscustomobject]@{ name = $Name; state = 'not_owned'; detail = 'No project-owned process record exists.' }
    }
    if (-not (Test-No7ProcessRecordOwnership -Record $record)) {
        Remove-Item -LiteralPath $recordPath -Force
        return [pscustomobject]@{ name = $Name; state = 'stale_record'; detail = 'PID is gone or was reused; no process was stopped.' }
    }

    & "$env:SystemRoot\System32\taskkill.exe" /PID ([string]$record.pid) /T /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Could not stop the project-owned $Name process tree (PID $($record.pid))."
    }
    Remove-Item -LiteralPath $recordPath -Force
    return [pscustomobject]@{ name = $Name; state = 'stopped'; detail = "Stopped recorded project process PID $($record.pid)." }
}

function Wait-No7HttpEndpoint {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Url,
        [ValidateRange(1, 120)]
        [int]$TimeoutSeconds = 30
    )

    for ($attempt = 1; $attempt -le $TimeoutSeconds; $attempt += 1) {
        $probe = Test-No7HttpEndpoint -Url $Url -TimeoutSeconds 2
        if ($probe.reachable) { return $probe }
        Start-Sleep -Seconds 1
    }
    return (Test-No7HttpEndpoint -Url $Url -TimeoutSeconds 2)
}

Export-ModuleMember -Function @(
    'Assert-No7Windows',
    'Get-No7ProjectRoot',
    'Get-No7Python',
    'Get-No7DefaultConfigPath',
    'Resolve-No7ConfigPath',
    'Invoke-No7RuntimeConfig',
    'Get-No7RuntimeDescription',
    'Get-No7RuntimeProcessPlan',
    'Get-No7CommandPath',
    'Test-No7TcpEndpoint',
    'Test-No7HttpEndpoint',
    'Get-No7TlsCertificateStatus',
    'Get-No7ListeningProcesses',
    'Get-No7CaddyRootCertificate',
    'Write-No7AutomationLog',
    'Assert-No7PrivateServerAddress',
    'Invoke-No7Vm100Deploy',
    'Get-No7ProcessRecordPath',
    'Get-No7ProcessRecord',
    'Test-No7ProcessRecordOwnership',
    'Start-No7OwnedProcess',
    'Stop-No7OwnedProcess',
    'Wait-No7HttpEndpoint'
)
