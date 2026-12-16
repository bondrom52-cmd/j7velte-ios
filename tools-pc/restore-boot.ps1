# Restore the stock BOOT partition to a Galaxy J7 NXT (j7velte / SM-J701F).
# Use when a custom kernel leaves the phone unable to boot.
# Requires: adb on PATH, phone booted into OrangeFox, `adb devices` shows "recovery".

param(
    [string]$Image = "$PSScriptRoot\boot_stock.img",
    [switch]$Yes
)

if (-not (Test-Path $Image)) { throw "missing image: $Image" }

$state = (adb get-state 2>$null)
if ($state -ne "recovery") { throw "device is not in OrangeFox recovery (adb state = '$state')" }

$size = (Get-Item $Image).Length
Write-Host "Image : $Image"
Write-Host "Size  : $size bytes"
Write-Host "Target: /dev/block/by-name/BOOT ($size bytes will be overwritten)"

if (-not $Yes) {
    $answer = Read-Host "Type YES to continue"
    if ($answer -ne "YES") { Write-Host "Aborted."; return }
}

adb push $Image /tmp/boot_restore.img
adb shell "dd if=/tmp/boot_restore.img of=/dev/block/by-name/BOOT bs=1M"
adb shell "sync"
adb shell "rm -f /tmp/boot_restore.img"

Write-Host "BOOT restored. Reboot to system to verify."
