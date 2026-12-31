@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "TIDE_SOURCE=%~dp0"
set "READY=.work\assets-69a98f5ec3b85674.ready"
if exist "%READY%" if exist "runtime\python\python.exe" if exist "data\HongKong.mbtiles" if exist "data\index.sqlite" if exist "data\city\terrain.npz" if exist "data\physics\ratings.npz" if exist "web\atlas.bin" if exist "web\hk-scene.bin" if exist "data\adaptive\drain-transfer.npz" if exist "data\autonomy\drain-witness.npz" if exist "data\autonomy\drain-test.npz" exit /b 0
echo TIDE Hong Kong v6 - restoring offline files for this source checkout.
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference='Stop';" ^
  "$ProgressPreference='SilentlyContinue';" ^
  "$root=[IO.Path]::GetFullPath($env:TIDE_SOURCE);" ^
  "$manual=Join-Path $root 'TIDE-Hong-Kong-v6-Windows-x64.zip';" ^
  "$zip=$manual;" ^
  "function SafeFolder([string]$path) {" ^
  "    if ($path.TrimEnd('\') -eq $root.TrimEnd('\')) {return};" ^
  "    if (!$path.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)) {throw 'Invalid path'};" ^
  "    SafeFolder ([IO.Path]::GetDirectoryName($path));" ^
  "    [void][IO.Directory]::CreateDirectory($path);" ^
  "    if ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) {throw ('Unexpected link at '+$path)};" ^
  "};" ^
  "SafeFolder (Join-Path $root '.work');" ^
  "if (![IO.File]::Exists($manual)) {" ^
  "    Write-Host 'Downloading the matching Windows package from KevinQianjin/TIDE (513 MB)...';" ^
  "    $zip=Join-Path $root ('.work\assets-'+[guid]::NewGuid().ToString('N')+'.zip');" ^
  "    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;" ^
  "    $client=New-Object Net.WebClient;" ^
  "    try {$client.DownloadFile('https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip',$zip)} finally {$client.Dispose()};" ^
  "};" ^
  "Add-Type -AssemblyName System.IO.Compression;" ^
  "Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "function Digest([IO.Stream]$s) {" ^
  "    $sha=[Security.Cryptography.SHA256]::Create();" ^
  "    try {return [BitConverter]::ToString($sha.ComputeHash($s)).Replace('-','')} finally {$sha.Dispose()};" ^
  "};" ^
  "$h=[IO.File]::OpenRead($zip);" ^
  "try {" ^
  "    if ((Digest $h) -ne '69a98f5ec3b856741075224395abc183679044edfbf8b5409d805af914a9d619') {throw 'Download failed SHA-256 verification. No files were installed.'};" ^
  "    $h.Position=0;" ^
  "    $archive=[IO.Compression.ZipArchive]::new($h,[IO.Compression.ZipArchiveMode]::Read,$true);" ^
  "    $n=0;" ^
  "    foreach ($entry in $archive.Entries) {" ^
  "        if ($entry.FullName -cnotmatch '^TIDE-HK-v6/(runtime/|data/city/|data/physics/|data/autonomy/drain-(test|witness)\.npz$|data/adaptive/drain-transfer\.npz$|data/(HongKong\.mbtiles|index\.sqlite)$|web/(atlas|hk-scene)\.bin$)') {continue};" ^
  "        $rel=$entry.FullName.Substring(11);" ^
  "        $dest=[IO.Path]::GetFullPath((Join-Path $root $rel));" ^
  "        SafeFolder ([IO.Path]::GetDirectoryName($dest));" ^
  "        if (![IO.File]::Exists($dest)) {" ^
  "            $temp=Join-Path $root ('.work\'+[guid]::NewGuid().ToString('N')+'.part');" ^
  "            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$temp);" ^
  "            [IO.File]::Move($temp,$dest);" ^
  "        } else {" ^
  "            if ([IO.File]::GetAttributes($dest) -band [IO.FileAttributes]::ReparsePoint) {throw 'Unexpected asset link'};" ^
  "            $s=$entry.Open();" ^
  "            try {$expected=Digest $s} finally {$s.Dispose()};" ^
  "            $existing=[IO.File]::OpenRead($dest);" ^
  "            try {$actual=Digest $existing} finally {$existing.Dispose()};" ^
  "            if ($actual -ne $expected) {throw ('Existing file differs. Use a fresh checkout or extract the Windows ZIP separately. '+$rel)};" ^
  "        };" ^
  "        $n++;" ^
  "    };" ^
  "    if ($n -ne 493) {throw 'Incomplete set of runtime files'};" ^
  "    Write-Host 'Verified the release ZIP and restored' $n 'runtime and map files.';" ^
  "} finally {" ^
  "    if ($archive) {$archive.Dispose()};" ^
  "    $h.Dispose();" ^
  "    if ($zip -ne $manual) {[IO.File]::Delete($zip)};" ^
  "};"
if errorlevel 1 (
  echo Download the ZIP below, put it next to GET-ASSETS.cmd and try again.
  echo https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip
  if not defined CI pause
  exit /b 1
)
>"%READY%" echo 69a98f5ec3b856741075224395abc183679044edfbf8b5409d805af914a9d619
exit /b 0
