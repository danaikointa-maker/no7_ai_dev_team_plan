# Offline harness: no listeners, process starts/stops, dependency installs or DB access.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$module = Import-Module (Join-Path $root 'scripts\lib\No7.Runtime.psm1') -Force -PassThru
$failures = [System.Collections.Generic.List[string]]::new()

function Assert-Equal($Actual, $Expected, [string]$Message) {
    if ($Actual -cne $Expected) { throw "$Message; expected=$Expected actual=$Actual" }
}
function Test-Case([string]$Name, [scriptblock]$Body) {
    try { & $Body; Write-Output "PASS $Name" }
    catch { $failures.Add("${Name}: $($_.Exception.Message)"); Write-Output "FAIL $Name" }
}

Test-Case 'project virtualenv wins over PATH' {
    $selected = & $module {
        function Get-No7ProjectRoot { Join-Path ([System.IO.Path]::GetTempPath()) 'No7 Office Fixture' }
        function Test-Path { param($LiteralPath, $PathType) return $true }
        function Get-Command { throw 'PATH must not be consulted when project venv exists' }
        Get-No7Python
    }
    $fixtureRoot = Join-Path ([System.IO.Path]::GetTempPath()) 'No7 Office Fixture'
    Assert-Equal $selected (Join-Path $fixtureRoot '.venv\Scripts\python.exe') 'wrong interpreter'
}

Test-Case 'incomplete project virtualenv refuses global fallback' {
    $message = & $module {
        function Get-No7ProjectRoot { Join-Path ([System.IO.Path]::GetTempPath()) 'No7 Office Fixture' }
        function Test-Path {
            param($LiteralPath, $PathType)
            return $LiteralPath -eq (Join-Path (Get-No7ProjectRoot) '.venv')
        }
        function Get-Command { throw 'unsafe fallback consulted' }
        try { Get-No7Python; return 'did not refuse' } catch { return $_.Exception.Message }
    }
    if ($message -notlike '*virtual environment*incomplete*') { throw "unexpected result: $message" }
}

Test-Case 'fallback resolves only native applications in stable order' {
    $selected = & $module {
        function Get-No7ProjectRoot { Join-Path ([System.IO.Path]::GetTempPath()) 'No7 Office Fixture' }
        function Test-Path { param($LiteralPath, $PathType) return $false }
        function Get-Command {
            param($Name, $CommandType, $ErrorAction)
            if ($CommandType -ne 'Application') { throw 'non-application command lookup' }
            if ($Name -eq 'py') { return $null }
            return [pscustomobject]@{ Source = 'C:\Python\python.exe' }
        }
        Get-No7Python
    }
    Assert-Equal $selected 'C:\Python\python.exe' 'wrong fallback'
}

Test-Case 'missing Python fails with actionable error' {
    $message = & $module {
        function Get-No7ProjectRoot { Join-Path ([System.IO.Path]::GetTempPath()) 'No7 Office Fixture' }
        function Test-Path { param($LiteralPath, $PathType) return $false }
        function Get-Command { param($Name, $CommandType, $ErrorAction) return $null }
        try { Get-No7Python; return 'did not refuse' } catch { return $_.Exception.Message }
    }
    if ($message -notlike '*Python 3.11*required*') { throw "unexpected result: $message" }
}

# Execute the actual start.ps1 rollback catch body, not a copy of its algorithm.
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $root 'scripts\start.ps1'), [ref]$tokens, [ref]$parseErrors
)
if ($parseErrors.Count) { throw 'start.ps1 has parse errors' }
$startupTry = $ast.Find({ param($node)
    $node -is [System.Management.Automation.Language.TryStatementAst] -and
    $node.Body.Extent.Text.Contains('Start-No7OwnedProcess')
}, $true)
if ($null -eq $startupTry) { throw 'startup try/catch not found' }
$catchText = $startupTry.CatchClauses[0].Body.Extent.Text
$catchBody = [scriptblock]::Create($catchText.Substring(1, $catchText.Length - 2))

foreach ($scenario in @('normal', 'stop_failure', 'log_failure', 'empty')) {
    Test-Case "rollback $scenario preserves original failure" {
        $startedNames = [System.Collections.Generic.List[string]]::new()
        if ($scenario -ne 'empty') {
            foreach ($name in @('api', 'kanbo', 'lamplark')) { $startedNames.Add($name) }
        }
        $script:stopped = [System.Collections.Generic.List[string]]::new()
        $plan = [pscustomobject]@{ state_directory = 'unused-test-path' }
        $runtime = [pscustomobject]@{}
        $Environment = 'development'
        function Stop-No7OwnedProcess {
            param($StateDirectory, $Environment, $Name)
            $script:stopped.Add($Name)
            if ($scenario -eq 'stop_failure' -and $Name -eq 'kanbo') { throw 'stop failed' }
        }
        function Write-No7AutomationLog {
            param($Runtime, $Action, $Outcome, $Detail)
            if ($scenario -eq 'log_failure') { throw 'log failed' }
            Assert-Equal $Detail 'startup failed' 'lost original failure detail'
        }
        $caught = ''
        try {
            try { throw 'startup failed' }
            catch { . $catchBody }
        }
        catch { $caught = $_.Exception.Message }
        Assert-Equal $caught 'startup failed' 'rollback masked startup failure'
        $expected = if ($scenario -eq 'empty') { '' } else { 'lamplark,kanbo,api' }
        Assert-Equal ($script:stopped -join ',') $expected 'wrong cleanup order/scope'
    }
}

Test-Case 'API launch resolves Python after command validation before mutations' {
    $text = (Get-Command Start-No7OwnedProcess).ScriptBlock.ToString()
    $resolution = '$command[0] = Get-No7Python'
    if (-not $text.Contains($resolution)) { throw 'API launch still uses PATH command directly' }
    if ($text.IndexOf($resolution) -lt $text.IndexOf('Assert-No7ApprovedProcessCommand')) {
        throw 'interpreter resolution bypasses approved command validation'
    }
    if ($text.IndexOf($resolution) -gt $text.IndexOf('$recordPath =')) {
        throw 'interpreter failure may occur after state mutations'
    }
    if (-not $text.Contains("if (`$name -eq 'api')")) { throw 'non-API executables can be replaced' }
}

if ($failures.Count) {
    $failures | ForEach-Object { Write-Output $_ }
    exit 1
}
Write-Output 'PASS native lifecycle offline harness (9 scenarios)'