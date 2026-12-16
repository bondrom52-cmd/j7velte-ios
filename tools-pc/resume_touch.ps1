param(
    [int]$WaitMinutes = 60
)
# Pick up after the 0213 touch build: whichever of the two runs finished, pack
# its kernel and flash it (the phone must be in OrangeFox recovery).
#
#   49670568660  macos-26      sha ea71227  (dispatched in parallel)
#   49661954660  macos-15-intel sha ea71227
#
# Usage:  powershell -ExecutionPolicy Bypass -File resume_touch.ps1
$ErrorActionPreference = "Continue"
$work = "C:\Users\blaze\work\j7velte"
$repo = "bondrom52-cmd/ios-on7xelte"
$env:PATH = $env:PATH + ";C:\Program Files\Git\cmd"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"
function Say($m) { Write-Host ((Get-Date -Format "HH:mm:ss ") + $m) }

$extra = 'sweetfb_hz=30 sweetfb_2x=1 a5fb_noconsole=1 a5log=1 on7input=1 on7touch=1 on7tsp=1 ' +
         'amfi_get_out_of_my_way=1 cs_enforcement_disable=1 unentitled_ios_sim_launch=1 ' +
         'launchd_unsecure_cache=1 assertions=0 wdt=-1 -wdt_no_pmu'

$runs = @(
    @{ Run = 49670568660; Ver = 42 },
    @{ Run = 49661954660; Ver = 41 }
)

foreach ($r in $runs) {
    $boot = Join-Path $work ("boot_v" + $r.Ver + ".img")
    if (Test-Path $boot) {
        Say ("boot_v" + $r.Ver + ".img already packed")
        continue
    }
    $json = (& $gh run view $r.Run -R $repo --json status,conclusion 2>&1 | Out-String)
    Say ("run " + $r.Run + ": " + $json.Trim())
    if ($json -match '"conclusion":"success"') {
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "build_boot_from_run.ps1") `
            -Run $r.Run -Ver $r.Ver -Cpus 8 -NoSpam -Extra $extra
        if (Test-Path $boot) { break }
    } elseif ($json -match '"status":"in_progress"') {
        Say ("still building, watching up to " + $WaitMinutes + " min")
        $env:PATH = $env:PATH + ";C:\Program Files\Git\cmd"
        & $gh run watch $r.Run -R $repo --interval 60 2>&1 | Out-Null
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "build_boot_from_run.ps1") `
            -Run $r.Run -Ver $r.Ver -Cpus 8 -NoSpam -Extra $extra
        if (Test-Path $boot) { break }
    } else {
        Say ("run " + $r.Run + " not usable, saving failed log")
        & $gh run view $r.Run -R $repo --log-failed 2>&1 |
            Set-Content -Path (Join-Path $work ("failrun-" + $r.Run + ".log")) -Encoding utf8
    }
}

$made = Get-ChildItem (Join-Path $work "boot_v4*.img") -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $made) { Say "no boot image was produced"; exit 1 }
$ver = $made.BaseName -replace '^boot_v', ''
Say ("flashing " + $made.Name + " (sha256 " + (Get-FileHash $made -Algorithm SHA256).Hash + ")")
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "flash_boot.ps1") -Ver $ver
Say "done - after boot, read the log with pull_a5log.ps1"
