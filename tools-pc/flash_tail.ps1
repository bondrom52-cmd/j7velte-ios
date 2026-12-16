param(
    [string]$Blob = "C:\Users\blaze\work\j7velte\tmp-payload\on7tail.bin",
    [string]$Device = "/dev/block/by-name/J7WIN",
    [long]$Base = 21474836480
)
# Write the on7tail blob into the unused tail of the J7WIN partition (see
# tools/on7tail-blob.py, xnu 0209).  Needs adb in recovery (OrangeFox).
$ErrorActionPreference = "Stop"
if (-not (Test-Path $Blob)) { throw "no blob: $Blob" }
$size = (Get-Item $Blob).Length
if ($size % 512) { throw "blob size $size is not a multiple of 512" }
$seek = $Base / 512
$count = $size / 512
Write-Host ("blob " + $size + " bytes -> " + $Device + " at byte " + $Base + " (sector " + $seek + ")")

$md5 = (Get-FileHash -Algorithm MD5 $Blob).Hash.ToLower()
& cmd /c "adb push `"$Blob`" /sdcard/on7tail.bin 2>&1"
if ($LASTEXITCODE -ne 0) { throw "adb push failed" }
$remote = (& cmd /c "adb shell md5sum /sdcard/on7tail.bin 2>NUL").Trim().Split()[0]
if ($remote -ne $md5) { throw "push md5 mismatch: $remote != $md5" }
Write-Host ("pushed, md5 " + $md5)

& cmd /c "adb shell `"dd if=/sdcard/on7tail.bin of=$Device bs=512 seek=$seek count=$count conv=notrunc 2>NUL; sync`""
if ($LASTEXITCODE -ne 0) { throw "dd failed" }

& cmd /c "adb shell `"dd if=$Device of=/sdcard/on7tail.chk bs=512 skip=$seek count=$count 2>NUL`""
$back = (& cmd /c "adb shell md5sum /sdcard/on7tail.chk 2>NUL").Trim().Split()[0]
& cmd /c "adb shell rm -f /sdcard/on7tail.bin /sdcard/on7tail.chk" | Out-Null
if ($back -ne $md5) { throw "read-back md5 mismatch: $back != $md5" }
Write-Host "read back OK -- the tail is staged"
