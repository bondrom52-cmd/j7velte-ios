param(
    [Parameter(Mandatory = $true)][string]$MesaRun,
    [string]$Out = ""
)
# Build the on7tail blob (xnu 0209) with the GPU userland of a mesa run:
# libon7gl.dylib + Mesa's OSMesa, both into /usr/lib of the iOS root.
$ErrorActionPreference = "Stop"
$work = "C:\Users\blaze\work\j7velte"
$repo = "bondrom52-cmd/ios-on7xelte"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"

$dir = Join-Path $work ("gpu-" + $MesaRun)
if (-not (Test-Path (Join-Path $dir "bin\libon7gl.dylib"))) {
    New-Item -ItemType Directory -Force $dir | Out-Null
    & $gh run download $MesaRun -R $repo -n gpu-userland -D $dir
}
if (-not $Out) { $Out = Join-Path $work ("tmp-payload\on7tail-" + $MesaRun + ".bin") }
New-Item -ItemType Directory -Force (Split-Path $Out) | Out-Null

$specs = @(
    ("/usr/lib/libon7gl.dylib=" + (Join-Path $dir "bin\libon7gl.dylib") + ",0755"),
    ("/usr/lib/libOSMesa.8.dylib=" + (Join-Path $dir "lib\libOSMesa.8.dylib") + ",0755")
)
$glapi = Join-Path $dir "lib\libglapi.0.dylib"
if (Test-Path $glapi) { $specs += ("/usr/lib/libglapi.0.dylib=" + $glapi + ",0755") }

& python (Join-Path $work "ios\tools\on7tail-blob.py") $Out @specs
if (-not (Test-Path $Out)) { throw "blob not made" }
Write-Host ("blob: " + $Out + " (" + (Get-Item $Out).Length + " bytes)")
