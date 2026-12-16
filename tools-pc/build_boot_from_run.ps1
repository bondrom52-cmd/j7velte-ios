param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$Ver = "28",
    [int]$Usb = 3,
    [int]$Cpus = 8,
    [switch]$NoSpam,
    [string]$Extra = "sweetfb_hz=30 sweetfb_2x=1 a5fb_noconsole=1 amfi_get_out_of_my_way=1 cs_enforcement_disable=1 unentitled_ios_sim_launch=1 launchd_unsecure_cache=1 assertions=0 wdt=-1 -wdt_no_pmu"
)
$ErrorActionPreference = "Stop"
$work = "C:\Users\blaze\work\j7velte"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"
$env:PATH = $env:PATH + ";C:\Program Files\Git\cmd"

$dest = Join-Path $work ("artifacts\run-" + $Run)
New-Item -ItemType Directory -Force $dest | Out-Null
Write-Host ("downloading xnu-kernel of run " + $Run)
& $gh run download $Run -R bondrom52-cmd/ios-on7xelte -n xnu-kernel -D $dest 2>&1 | Out-String | Write-Host

$kd = Join-Path $work ("artifacts\xnu-" + $Run)
New-Item -ItemType Directory -Force $kd | Out-Null
$k = Get-ChildItem $dest -Recurse -Filter "kernel.development.a5xelte" | Select-Object -First 1
if (-not $k) { throw "kernel.development.a5xelte not found under $dest" }
Copy-Item $k.FullName (Join-Path $kd "kernel.development.a5xelte") -Force
$sha = (Get-FileHash (Join-Path $kd "kernel.development.a5xelte") -Algorithm SHA256).Hash
Write-Host ("kernel " + (Get-Item (Join-Path $kd "kernel.development.a5xelte")).Length + " bytes sha256 " + $sha)

& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "pack_boot.ps1") -Ver $Ver -KernelRun $Run -Usb $Usb -Cpus $Cpus -NoSpam -Extra $Extra
