param(
    [int]$WaitMinutes = 120,
    [switch]$NoFlash
)
# Pick up after the 0214/0215/0216 build (xnu run 49875039550, sha 761dd83):
# wait for it if needed, pack boot_v42.img with Cpus=8 Usb=3 -NoSpam and the
# v34/+touch/+log args (no GPU args), and flash it from OrangeFox recovery.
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

$run = 49875039550
$ver = 42
$boot = Join-Path $work ("boot_v" + $ver + ".img")

if (-not (Test-Path $boot)) {
    $deadline = (Get-Date).AddMinutes($WaitMinutes)
    while ($true) {
        $json = (& $gh run view $run -R $repo --json status,conclusion 2>&1 | Out-String).Trim()
        Say ("run " + $run + ": " + $json)
        if ($json -match '"conclusion":"success"') { break }
        if ($json -match '"status":"completed"') {
            Say "run did not succeed, saving failed log"
            & $gh run view $run -R $repo --log-failed 2>&1 |
                Set-Content -Path (Join-Path $work ("failrun-" + $run + ".log")) -Encoding utf8
            exit 1
        }
        if ((Get-Date) -ge $deadline) { Say "timed out waiting for the build"; exit 1 }
        Start-Sleep -Seconds 30
    }
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "build_boot_from_run.ps1") `
        -Run $run -Ver $ver -Cpus 8 -Usb 3 -NoSpam -Extra $extra
}
if (-not (Test-Path $boot)) { Say "boot image was not produced"; exit 1 }
Say ("boot image " + $boot + " sha256 " + (Get-FileHash $boot -Algorithm SHA256).Hash)
if ($NoFlash) { Say "-NoFlash: not flashing"; exit 0 }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "flash_boot.ps1") -Ver $ver
Say "done - after boot, read the log with pull_a5log.ps1"
