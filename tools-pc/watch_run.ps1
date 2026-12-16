param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$Ver = "33",
    [int]$Cpus = 8,
    [string]$Extra = ""
)
# Watch one already-dispatched run, pack its kernel into boot_v<Ver>.img and
# drop READY_V<Ver>.txt for wait_flash.ps1.
$ErrorActionPreference = "Continue"
$work = "C:\Users\blaze\work\j7velte"
$repo = "bondrom52-cmd/ios-on7xelte"
$env:PATH = $env:PATH + ";C:\Program Files\Git\cmd"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"
function Say($m) { Write-Host ((Get-Date -Format "HH:mm:ss ") + $m) }

Say ("watching run " + $Run + " for v" + $Ver)
& $gh run watch $Run -R $repo --interval 60 2>&1 | Out-Null
$j = (& $gh run view $Run -R $repo --json status,conclusion 2>&1 | Out-String)
Say ("run state: " + $j.Trim())
if ($j -notmatch '"conclusion":"success"') {
    Say "run did not succeed, saving log"
    & $gh run view $Run -R $repo --log-failed 2>&1 | Set-Content -Path (Join-Path $work ("failrun-" + $Run + ".log")) -Encoding utf8
    exit 1
}

& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $work "build_boot_from_run.ps1") -Run $Run -Ver $Ver -Cpus $Cpus -NoSpam -Extra $Extra
$boot = Join-Path $work ("boot_v" + $Ver + ".img")
if (-not (Test-Path $boot)) { Say "packing failed"; exit 1 }
$sha = (Get-FileHash $boot -Algorithm SHA256).Hash
Say ("IMAGE READY boot_v" + $Ver + ".img " + (Get-Item $boot).Length + " bytes sha256 " + $sha)
Set-Content -Path (Join-Path $work ("READY_V" + $Ver + ".txt")) -Value ("boot_v" + $Ver + ".img " + $sha + " from run " + $Run)
exit 0
