#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true,Position=0)][string]$BaseZip,
    [string]$Destination=(Join-Path $PSScriptRoot 'TIDE-HK-v9'),
    [switch]$VerifyOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$trusted='69a98f5ec3b856741075224395abc183679044edfbf8b5409d805af914a9d619'
$lockFile=Join-Path $PSScriptRoot 'V9-LOCK.json'
$manifest=Get-Content -LiteralPath $lockFile -Raw -Encoding UTF8 | ConvertFrom-Json
$archive=(Get-Item -LiteralPath $BaseZip).FullName
$root=[IO.Path]::GetFullPath($Destination)
$derived='data/v8/drain-response.npz'
if ($manifest.version -ne 9 -or $manifest.edition -ne 'distribution' -or $manifest.baseSHA256 -ne $trusted) {
    throw 'Unexpected distribution manifest.'
}
if (-not $VerifyOnly -and (Test-Path -LiteralPath $root)) {
    throw 'Choose a new destination. Existing installations are never overwritten.'
}
$hash=[Security.Cryptography.SHA256]::Create()
function Get-InputDigest([IO.Stream]$Stream) {
    $result=$hash.ComputeHash($Stream)
    return [BitConverter]::ToString($result).Replace('-','').ToLowerInvariant()
}
$overlay=@{}
foreach ($name in $manifest.sources) { $overlay[$name]=$true }
$entries=$manifest.files.PSObject.Properties
$stream=[IO.File]::Open($archive,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
try {
    if ((Get-InputDigest $stream) -ne $trusted) { throw 'Wrong V6 archive. Download the original Windows x64 release.' }
    $stream.Position=0
    $zip=[IO.Compression.ZipArchive]::new($stream,[IO.Compression.ZipArchiveMode]::Read,$true)
    try {
        if (-not $VerifyOnly) {
            $parent=[IO.Path]::GetDirectoryName($root)
            if (-not [IO.Directory]::Exists($parent)) { throw 'Create the parent directory first.' }
            New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
        }
        $checked=0
        foreach ($record in $entries) {
            $name=[string]$record.Name
            if ($name -eq $derived) { continue }
            if ($name -match '(^|/)\.{1,2}(/|$)|[:\\]|^/|//' -or $name -match '[*?<>|"]') {
                throw "Invalid installation path $name"
            }
            $out=[IO.Path]::GetFullPath([IO.Path]::Combine($root,$name))
            if (-not $out.StartsWith($root.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) {
                throw 'Path escapes installation.'
            }
            if ($overlay.ContainsKey($name)) {
                $source=[IO.File]::OpenRead([IO.Path]::Combine($PSScriptRoot,$name))
            } else {
                $member=$zip.GetEntry('TIDE-HK-v6/'+$name)
                if ($null -eq $member) { throw "Missing V6 dependency $name" }
                $source=$member.Open()
            }
            try {
                if ($VerifyOnly) {
                    $actual=Get-InputDigest $source
                } else {
                    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($out)) | Out-Null
                    $target=[IO.File]::Open($out,[IO.FileMode]::CreateNew,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
                    try {
                        $source.CopyTo($target)
                        $target.Position=0
                        $actual=Get-InputDigest $target
                    } finally { $target.Dispose() }
                }
                if ($actual -ne $record.Value) { throw "Invalid bytes in $name" }
                $checked++
            } finally { $source.Dispose() }
        }
    } finally { $zip.Dispose() }
} finally {
    $hash.Dispose()
    $stream.Dispose()
}
Write-Host "Verified $checked source files in the pinned V6 release and V9 sources."
if ($VerifyOnly) { return }
[IO.File]::Copy($lockFile,(Join-Path $root 'V9-LOCK.json'),$false)
# Restore the caller's process environment after the isolated build.
$envNames=@('PYTHONDONTWRITEBYTECODE','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')
$before=@{}
Push-Location -LiteralPath $root
try {
    foreach ($key in $envNames) {
        $before[$key]=[Environment]::GetEnvironmentVariable($key,'Process')
        [Environment]::SetEnvironmentVariable($key,'1','Process')
    }
    $python=Join-Path $root 'runtime\python\python.exe'
    & $python -I -B -X utf8 'tools\eight_map.py'
    if ($LASTEXITCODE -ne 0) { throw 'Public table reconstruction failed.' }
    if ((Get-FileHash -LiteralPath (Join-Path $root $derived) -Algorithm SHA256).Hash -ne $manifest.files.$derived) {
        throw 'Public table bytes differ from the validated Windows build.'
    }
    & $python -I -B -X utf8 'tools\nine_verify.py'
    if ($LASTEXITCODE -ne 0) { throw 'Observer verification failed.' }
    & $python -I -B -X utf8 'tests\test_nine.py'
    if ($LASTEXITCODE -ne 0) { throw 'Offline controls failed.' }
} finally {
    foreach ($key in $before.Keys) { [Environment]::SetEnvironmentVariable($key,$before[$key],'Process') }
    Pop-Location
}
Write-Host "Ready. Run TIDE-V9.bat in $root."
