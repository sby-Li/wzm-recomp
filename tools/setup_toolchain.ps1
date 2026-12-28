# setup_toolchain.ps1 - downloads (once) a portable Python and the llvm-mingw compiler into -Dest.
# Paths always go to -LiteralPath: in -Path a folder name like "WZM [beta]" is a pattern that fits nothing.
param([Parameter(Mandatory = $true)][string]$Dest)
$ErrorActionPreference = 'Stop'
# Faster download (2026-12-07): Windows PowerShell 5's progress bar slows Invoke-WebRequest down many times over.
$ProgressPreference = 'SilentlyContinue'
# Unpack with Windows' own tar.exe (Windows 10 1803+), much faster than Expand-Archive for llvm-mingw's thousands of files.
function Expand-Fast([string]$Zip, [string]$To) {
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    if (Test-Path -LiteralPath $tar) {
        New-Item -ItemType Directory -Force -Path $To | Out-Null
        & $tar -xf $Zip -C $To
        if ($LASTEXITCODE -eq 0) { return }
        Write-Host 'tar could not unpack it, using Expand-Archive...'
    }
    Expand-Archive -Force -LiteralPath $Zip -DestinationPath $To
}
# Download with three tries (#0079, 2026-12-16): the target folder is made again before each try, and Windows' own curl.exe
# takes over when Invoke-WebRequest cannot write the file. Ends with a message that says what to do.
function Get-File([string]$Url, [string]$File) {
    $curl = Join-Path $env:SystemRoot 'System32\curl.exe'; $why = ''
    foreach ($try in 1..3) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $File) | Out-Null
        try {
            if (($try -eq 2 -or $File -match '[\[\]]') -and (Test-Path -LiteralPath $curl)) {   # (-OutFile takes [ ] as a pattern)
                & $curl -fsSL --connect-timeout 20 -o $File $Url
                if ($LASTEXITCODE -ne 0) { throw "curl error $LASTEXITCODE" }
            } else { Invoke-WebRequest -UseBasicParsing $Url -OutFile $File }
            if ((Test-Path -LiteralPath $File) -and (Get-Item -LiteralPath $File).Length -gt 1MB) { return }
            $why = 'the file is missing after the download (removed by an antivirus program?)'
        } catch { $why = $_.Exception.Message }
        Write-Host ('  try {0} failed: {1}' -f $try, $why)
        if ($try -lt 3) { Start-Sleep -Seconds 3 }
    }
    throw "Could not download $Url ($why). Check the internet connection, turn off a VPN, add this folder to the exceptions of your antivirus program, then start the install again: $Dest"
}
# The newest llvm-mingw without GitHub's API (#0079): the API allows 60 requests an hour for each address, which players
# behind a VPN or a shared address run into ("API rate limit exceeded"). github.com/.../releases/latest answers with a
# redirect to the newest tag and has no such limit. Then the API, then a version known to work.
function Get-MingwUrl {
    $base = 'https://github.com/mstorsjo/llvm-mingw/releases'
    try {
        $q = [Net.HttpWebRequest]::Create("$base/latest"); $q.AllowAutoRedirect = $false; $q.Method = 'HEAD'; $q.UserAgent = 'setup'; $q.Timeout = 20000
        $a = $q.GetResponse(); $loc = $a.Headers['Location']; $a.Close()
        if ($loc -match '/tag/([0-9A-Za-z._-]+)$') { return ('{0}/download/{1}/llvm-mingw-{1}-ucrt-x86_64.zip' -f $base, $Matches[1]) }
    } catch { Write-Host ('  ' + $_.Exception.Message) }
    try {
        $rel = Invoke-RestMethod -UseBasicParsing 'https://api.github.com/repos/mstorsjo/llvm-mingw/releases/latest'
        $asset = $rel.assets | Where-Object { $_.name -like '*-ucrt-x86_64.zip' } | Select-Object -First 1
        if ($asset) { return $asset.browser_download_url }
    } catch { Write-Host ('  ' + $_.Exception.Message) }
    return "$base/download/20261117/llvm-mingw-20261117-ucrt-x86_64.zip"
}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
Start-Transcript -LiteralPath (Join-Path $Dest 'setup_log.txt') -Force | Out-Null

$py = Join-Path $Dest 'python'
if (-not (Test-Path -LiteralPath (Join-Path $py 'python.exe'))) {
    Write-Host 'Downloading portable Python 3.12 (about 11 MB)...'
    $zip = Join-Path $Dest 'python.zip'
    Get-File 'https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip' $zip
    $tmp = Join-Path $Dest 'python-tmp'   # whole or not at all: a python.exe without the rest would count as installed
    if (Test-Path -LiteralPath $tmp) { Remove-Item -Recurse -Force -LiteralPath $tmp }
    Expand-Fast $zip $tmp
    if (Test-Path -LiteralPath $py) { Remove-Item -Recurse -Force -LiteralPath $py }
    Move-Item -LiteralPath $tmp -Destination $py
    Remove-Item -LiteralPath $zip
}

$mingw = Join-Path $Dest 'llvm-mingw'
if (-not (Test-Path -LiteralPath (Join-Path $mingw 'bin\x86_64-w64-mingw32-clang.exe'))) {
    Write-Host 'Looking up the latest llvm-mingw release...'
    $url = Get-MingwUrl
    Write-Host ('Downloading {0} (about 200 MB)...' -f ($url -split '/')[-1])
    $zip = Join-Path $Dest 'llvm-mingw.zip'
    Get-File $url $zip
    Write-Host 'Unpacking...'
    $tmp = Join-Path $Dest 'llvm-mingw-tmp'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -Recurse -Force -LiteralPath $tmp }
    Expand-Fast $zip $tmp
    $inner = Get-ChildItem -LiteralPath $tmp | Select-Object -First 1
    if (Test-Path -LiteralPath $mingw) { Remove-Item -Recurse -Force -LiteralPath $mingw }
    Move-Item -LiteralPath $inner.FullName -Destination $mingw
    Remove-Item -Recurse -Force -LiteralPath $tmp; Remove-Item -LiteralPath $zip
}
foreach ($t in 'x86_64-w64-mingw32-clang.exe', 'llvm-objdump.exe') {
    if (-not (Test-Path -LiteralPath (Join-Path $mingw "bin\$t"))) { throw "llvm-mingw is missing bin\$t" }
}
Write-Host 'Toolchain ready.'
Stop-Transcript | Out-Null
