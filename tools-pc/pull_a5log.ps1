param(
    [int]$WaitMinutes = 20,
    [string]$OutDir = "C:\Users\blaze\work\j7velte\logs",
    [string]$Adb = "C:\Program Files\platform-tools\adb.exe",
    [string]$Decoder = ""
)
# Pull the kernel's persistent console ring (a5xelte_emmc.c: header in the
# first sector of the log partition, 4 MiB ring after it) from OrangeFox
# recovery.  Read-only: dd 8193 sectors out, decode with tools/a5log.py or
# tools-pc/../tools/a5log.py.  0212: j7velte has no SYSTEM, the ring lives in
# USERDATA; older layouts put it in SYSTEM, so both are probed.
$ErrorActionPreference = "Continue"
$work = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($work -match "tools-pc$") { $work = Split-Path -Parent $work }
if (-not (Test-Path $Adb)) { $Adb = "adb" }
if (-not $Decoder) {
    foreach ($c in @((Join-Path $work "tools\a5log.py"), (Join-Path $work "ios\tools\a5log.py"))) {
        if (Test-Path $c) { $Decoder = $c; break }
    }
}
if (-not $Decoder -or -not (Test-Path $Decoder)) { Write-Host "a5log.py not found"; exit 1 }
function Say($m) { Write-Host ((Get-Date -Format "HH:mm:ss ") + $m) }
New-Item -ItemType Directory -Force $OutDir | Out-Null

Say "waiting for the phone in recovery (force power-off, then vol-up+home+power)"
$deadline = (Get-Date).AddMinutes($WaitMinutes)
$state = ""
while ((Get-Date) -lt $deadline) {
    $state = ((& $Adb get-state 2>$null) | Out-String).Trim()
    if ($state -eq "recovery") { break }
    Start-Sleep -Seconds 5
}
if ($state -ne "recovery") { Say "no recovery within $WaitMinutes min"; exit 1 }
Say "recovery is up"

# Find the partition whose first sector starts with A5XLOG1 or A5LOG1.
$part = ""
$probe = Join-Path $OutDir "a5log-probe.bin"
foreach ($name in @("USERDATA", "SYSTEM")) {
    $exists = ((& $Adb shell "if [ -e /dev/block/by-name/$name ]; then echo yes; else echo no; fi" 2>$null) | Out-String).Trim()
    if ($exists -ne "yes") { continue }
    & $Adb shell "dd if=/dev/block/by-name/$name of=/sdcard/a5log-probe.bin bs=512 count=1 2>/dev/null; sync" 2>$null | Out-Null
    Remove-Item $probe -Force -ErrorAction SilentlyContinue
    & $Adb pull /sdcard/a5log-probe.bin $probe 2>$null | Out-Null
    & $Adb shell "rm -f /sdcard/a5log-probe.bin" 2>$null | Out-Null
    if (-not (Test-Path $probe)) { continue }
    $bytes = [System.IO.File]::ReadAllBytes($probe)
    Remove-Item $probe -Force -ErrorAction SilentlyContinue
    if ($bytes.Length -lt 8) { continue }
    $magic = [System.Text.Encoding]::ASCII.GetString($bytes, 0, 8)
    Say ("$name first sector magic: " + $magic.TrimEnd([char]0))
    if ($magic.StartsWith("A5XLOG1") -or $magic.StartsWith("A5LOG1")) { $part = $name; break }
}
if (-not $part) { Say "no USERDATA/SYSTEM partition with an A5XLOG1/A5LOG1 header"; exit 1 }
Say ("partition: " + $part)

& $Adb shell "dd if=/dev/block/by-name/$part of=/sdcard/a5log.bin bs=512 count=8193 2>/dev/null; sync" 2>$null | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$area = Join-Path $OutDir ("a5log-" + $stamp + ".bin")
& $Adb pull /sdcard/a5log.bin $area 2>$null | Out-Null
& $Adb shell "rm -f /sdcard/a5log.bin" 2>$null | Out-Null
if (-not (Test-Path $area)) { Say "pull failed"; exit 1 }
Say ("area " + (Get-Item $area).Length + " bytes -> " + $area)

$txt = Join-Path $OutDir ("a5log-" + $stamp + ".txt")
& python -X utf8 $Decoder $area $txt
if (Test-Path $txt) {
    Say ("log " + (Get-Item $txt).Length + " bytes -> " + $txt)
    Say "=== touch / input / GPU / panic lines ==="
    Select-String -Path $txt -Pattern "ON7 INPUT|USB> tsp|A5XELTE TOUCH|SweetHID|ON7 MALI|ON7 GL|panic" |
        Select-Object -Last 60 | ForEach-Object { $_.Line.Trim() }
} else {
    Say "decode failed"
}
