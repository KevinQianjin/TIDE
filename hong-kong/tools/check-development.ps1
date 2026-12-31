param(
    [switch]$RestoreAssets,
    [switch]$Browser,
    [string]$BrowserPath = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    [string]$NpmCommand = 'npm.cmd',
    [string[]]$NpmArguments = @()
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:OS -ne 'Windows_NT') { throw 'Use Windows x64 with the bundled runtime.' }
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root '.work'
[void][IO.Directory]::CreateDirectory($work)
$results = [Collections.Generic.List[object]]::new()
$saved = @{}
$server = $null
$completed = $false
$names = @('CI', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'TIDE_BROWSER', 'TIDE_TEST_PORT', 'TIDE_PREVIEW')
foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
function Step([string]$Name, [scriptblock]$Command) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $global:LASTEXITCODE = 0
    & $Command
    $code = $LASTEXITCODE
    $results.Add([pscustomobject]@{ name = $Name; exitCode = $code; seconds = $timer.Elapsed.TotalSeconds })
    if ($code -ne 0) { throw "$Name failed with exit code $code" }
    Write-Host "PASS $Name"
}
Push-Location $root
try {
    $env:CI = '1'
    $env:OPENBLAS_NUM_THREADS = $env:OMP_NUM_THREADS = $env:MKL_NUM_THREADS = '1'
    if ($RestoreAssets) { Step 'restore release assets' { & .\GET-ASSETS.cmd } }
    $python = Join-Path $root 'runtime\python\python.exe'
    if (!(Test-Path -LiteralPath $python)) { throw 'Missing runtime: rerun with -RestoreAssets.' }
    foreach ($folder in @('ui', 'tools')) {
        Push-Location (Join-Path $root $folder)
        try { Step "npm ci ($folder)" { & $NpmCommand @NpmArguments ci --no-fund --no-audit } }
        finally { Pop-Location }
    }
    Step 'preview build' { & node ui\bundle-blind.cjs --preview }
    Step 'Python suite' { & $python -I -B -X utf8 -u -m unittest discover -s tests -p 'test_*.py' -v }
    if ($Browser) {
        if (!(Test-Path -LiteralPath $BrowserPath)) { throw 'Set -BrowserPath to a compatible Chrome or Chromium executable.' }
        $env:TIDE_BROWSER = $BrowserPath
        $env:TIDE_TEST_PORT = '8909'
        $env:TIDE_PREVIEW = '1'
        # Refuse to touch an existing demo or another developer's test room.
        $occupied = Get-NetTCPConnection -LocalPort 8909 -State Listen -ErrorAction SilentlyContinue
        if ($occupied) { throw 'Port 8909 is occupied. Stop your test server or use a separate machine.' }
        $server = Start-Process -FilePath $python -ArgumentList @('-I', '-B', '-X', 'utf8', '-u', '-m', 'metropolis', '--port', '8909', '--no-browser', '--test-records') -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $work 'checks-server.out.log') -RedirectStandardError (Join-Path $work 'checks-server.err.log')
        $ready = $false
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            if ($server.HasExited) { throw 'Test server exited before readiness; inspect .work/checks-server.err.log.' }
            try {
                $health = Invoke-RestMethod 'http://127.0.0.1:8909/api/health' -TimeoutSec 2
                if ($health.solverGeneration -eq 6 -and $health.challengeOnly) { $ready = $true; break }
            } catch { Start-Sleep -Milliseconds 500 }
        }
        if (!$ready) { throw 'Test server did not become ready.' }
        Step 'bilingual map help' { & node tools\map_help.cjs }
        Step 'public 3D scene' { & node tools\scene_check.cjs }
        Step 'inspection forecast reveal' { & node tools\six_browser.cjs drain normal en map }
    }
    $completed = $true
} finally {
    if ($server -and !$server.HasExited) { Stop-Process -Id $server.Id -ErrorAction Continue }
    @{ completed = $completed; steps = @($results.ToArray()) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $work 'development-checks.json') -Encoding utf8
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
    Pop-Location
}
