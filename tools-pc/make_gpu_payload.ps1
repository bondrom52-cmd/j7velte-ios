param(
    [Parameter(Mandatory = $true)][string]$MesaRun,
    [switch]$NoPatch
)
# Turn a gpu-userland artifact into the kernel's on7put payload header and the
# 0204 patch.  Does not commit or push: that waits for the touch kernel build
# to finish (a push would cancel it through the per-runner concurrency group).
$ErrorActionPreference = "Stop"
$work = "C:\Users\blaze\work\j7velte"
$repo = "bondrom52-cmd/ios-on7xelte"
$env:PATH = $env:PATH + ";C:\Program Files\Git\cmd"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"

$dir = Join-Path $work ("gpu-" + $MesaRun)
if (-not (Test-Path (Join-Path $dir "bin\libon7gl.dylib"))) {
    New-Item -ItemType Directory -Force $dir | Out-Null
    & $gh run download $MesaRun -R $repo -n gpu-userland -D $dir
}
Get-ChildItem -Recurse -File $dir | Select-Object FullName, Length | Format-Table -AutoSize

$specs = @(
    ("/usr/lib/libon7gl.dylib=" + (Join-Path $dir "bin\libon7gl.dylib") + ",0755,z"),
    ("/usr/lib/libOSMesa.8.dylib=" + (Join-Path $dir "lib\libOSMesa.8.dylib") + ",0755,z")
)
$glapi = Join-Path $dir "lib\libglapi.0.dylib"
if (Test-Path $glapi) { $specs += ("/usr/lib/libglapi.0.dylib=" + $glapi + ",0755,z") }

$pdir = Join-Path $work ("gpu-payload-" + $MesaRun)
New-Item -ItemType Directory -Force $pdir | Out-Null
$h = Join-Path $pdir "on7put_payload.h"
& python (Join-Path $work "ios\tools\on7put-payload.py") $h ("gpu-" + $MesaRun) @specs
if (-not (Test-Path $h)) { throw "payload header not made" }
Write-Host ("header " + (Get-Item $h).Length + " bytes")

if (-not $NoPatch) {
    & python (Join-Path $work "make_patch_0204.py") $h
    $p = Join-Path $work "ios\xnu\patches\0204-a5xelte-gpu-userland-payload.patch"
    Write-Host ("patch " + (Get-Item $p).Length + " bytes")
}

