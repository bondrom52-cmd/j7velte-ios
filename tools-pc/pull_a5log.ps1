param(
    [int]$WaitMinutes = 20,
    [string]$OutDir = "C:\Users\blaze\work\j7velte\logs"
)
# Pull the kernel's persistent console ring (a5xelte_emmc.c: header in the
# first sector of the log partition, 4 MiB ring after it) from OrangeFox
# recovery.  Read-only: dd 8193 sectors out, decode with ios/tools/a5log.py.
# 0212: j7velte has no SYSTEM, so the ring lives in USERDATA.
$ErrorActionPreference = "Continue"
$work = "C:\Users\blaze\work\j7velte"
function Say($m) { Write-Host ((Get-Date -Format "HH:mm:ss ") + $m) }
New-Item -ItemType Directory -Force $OutDir | Out-Null

Say "waiting for the phone in recovery (force power-off, then vol-up+home+power)"
$deadline = (Get-Date).AddMinutes($WaitMinutes)
while ((Get-Date) -lt $deadline) {
    $state = ((& cmd /c "adb get-state 2>&1") | Out-String).Trim()
    if ($state -eq "recovery") { break }
    Start-Sleep -Seconds 5
}
if ($state -ne "recovery") { Say "no recovery within $WaitMinutes min"; exit 1 }
Say "recovery is up"

$part = ""
foreach ($name in @("USERDATA", "SYSTEM")) {
    $p = ((& cmd /c "adb shell 'readlink -f /dev/block/by-name/$name 2>NUL'") | Out-String).Trim()
    if ($p -match "^/dev/block/") { $part = $name; break }
}
if (-not $part) { Say "no USERDATA or SYSTEM by-name entry"; exit 1 }
Say ("partition: " + $part)

& cmd /c "adb shell `"dd if=/dev/block/by-name/$part of=/sdcard/a5log.bin bs=512 count=8193 2>NUL; sync`"" 2>&1 | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$area = Join-Path $OutDir ("a5log-" + $stamp + ".bin")
& cmd /c "adb pull /sdcard/a5log.bin `"$area`"" 2>&1 | Out-Null
& cmd /c "adb shell rm -f /sdcard/a5log.bin" 2>&1 | Out-Null
if (-not (Test-Path $area)) { Say "pull failed"; exit 1 }
Say ("area " + (Get-Item $area).Length + " bytes -> " + $area)

$txt = Join-Path $OutDir ("a5log-" + $stamp + ".txt")
& python -X utf8 (Join-Path $work "ios\tools\a5log.py") $area $txt
if (Test-Path $txt) {
    Say ("log " + (Get-Item $txt).Length + " bytes -> " + $txt)
    Say "=== touch / input lines ==="
    Select-String -Path $txt -Pattern "ON7 INPUT|USB> tsp|A5XELTE TOUCH|sweet_hid|SweetHID" |
        Select-Object -Last 60 | ForEach-Object { $_.Line.Trim() }
} else {
    Say "decode failed (no A5LOG1 header?)"
}
