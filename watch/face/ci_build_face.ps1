# CI only (windows-latest): build the Clawdy Live faces with Mi Create's command-line compiler.
# Mi Create's setup.exe is installed silently into the runner's temp folder; every step has a
# deadline so a dialog can never hang the build.
$ErrorActionPreference = "Stop"
python -m pip install --quiet pillow

$setup = "$env:RUNNER_TEMP\micreate-setup.exe"
$dir = "$env:RUNNER_TEMP\MiCreate"
Invoke-WebRequest "https://github.com/ooflet/Mi-Create/releases/download/v1.1.1/setup.exe" -OutFile $setup

function Run-WithDeadline($exe, $arguments, $seconds) {
    $p = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -NoNewWindow
    if (-not $p.WaitForExit($seconds * 1000)) {
        Write-Host "  (still running after $seconds s: stopping it)"
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        return $false
    }
    return $true
}

# Inno Setup and NSIS silent switches; whichever the installer understands
Run-WithDeadline $setup "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=`"$dir`"" 240 | Out-Null
if (-not (Test-Path $dir)) { Run-WithDeadline $setup "/S /D=$dir" 240 | Out-Null }
$candidates = @($dir, "$env:LOCALAPPDATA\Programs\Mi Create", "$env:ProgramFiles\Mi Create")
$exe = $null
foreach ($c in $candidates) {
    if (Test-Path $c) {
        $f = Get-ChildItem -Recurse $c -Filter "compile.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($f) { $exe = $f.FullName; break }
    }
}
if (-not $exe) {
    Write-Host "Mi Create's compile.exe not found. Installed files:"
    foreach ($c in $candidates) { if (Test-Path $c) { Get-ChildItem -Recurse $c | Select-Object -First 60 FullName } }
    exit 1
}
Write-Host "compiler: $exe"
$env:CLAWDY_FACE_COMPILER = $exe
$env:PYTHONUNBUFFERED = "1"
python watch/face/make_clawdy_live.py --compile
python watch/face/make_clawdy_live.py --safe --compile
New-Item -ItemType Directory -Force dist | Out-Null
Copy-Item watch/face/build/Clawdy_Live/output/Clawdy_Live.bin dist/
Copy-Item watch/face/build/Clawdy_Live_Safe/output/Clawdy_Live_Safe.bin dist/
Get-ChildItem dist
