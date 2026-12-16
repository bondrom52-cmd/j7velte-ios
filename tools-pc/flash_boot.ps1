param(
    [Parameter(Mandatory = $true)][string]$Ver,
    [int]$WaitMinutes = 8,
    [string]$Tail = ""
)
$work = "C:\Users\blaze\work\j7velte"
$repo = Join-Path $work "ios"
$logs = Join-Path $work "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$ErrorActionPreference = "Continue"
function Say($m) { Write-Host ((Get-Date -Format "HH:mm:ss ") + $m) }

$boot = Join-Path $work ("boot_v" + $Ver + ".img")
if (-not (Test-Path $boot)) { throw "missing $boot" }
$sha = (Get-FileHash $boot -Algorithm SHA256).Hash
Say ("flashing " + $boot + " sha256 " + $sha)

Say "waiting for the phone in recovery (force power-off, then vol-up+home+power)"
while ($true) {
    $state = ((& cmd /c "adb get-state 2>&1") | Out-String).Trim()
    if ($state -eq "recovery") { break }
    Start-Sleep -Seconds 10
}
Say "recovery is up"

# stop any previous capture so the new one owns the port
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'on7xelte-usb-log' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

& cmd /c "adb push `"$boot`" /tmp/v$Ver.img 2>&1"
& cmd /c "adb shell `"dd if=/tmp/v$Ver.img of=/dev/block/by-name/BOOT bs=1048576; sync; rm -f /tmp/v$Ver.img`" 2>&1"
& cmd /c "adb shell `"dd if=/dev/block/by-name/BOOT of=/sdcard/chk$Ver.img bs=1048576 count=32 2>NUL; sync`" 2>&1"
& cmd /c "adb pull /sdcard/chk$Ver.img `"$work\chk$Ver.img`" 2>&1"
& cmd /c "adb shell `"rm -f /sdcard/chk$Ver.img`" 2>&1"
$got = (Get-FileHash (Join-Path $work ("chk" + $Ver + ".img")) -Algorithm SHA256).Hash
if ($got -ne $sha) { throw ("BOOT verification failed: " + $got + " != " + $sha) }
Say "BOOT verified on the phone"

if ($Tail) {
    # Stage the GPU userland / any payload in the unused tail of J7WIN (xnu
    # 0209, boot-arg on7tail=1): the HFS+ root volume ends at 20 GiB, the
    # partition is ~1 GiB longer, so nothing there is ever allocated.
    if (-not (Test-Path $Tail)) { throw "no tail blob: $Tail" }
    $tlen = (Get-Item $Tail).Length
    if ($tlen % 512) { throw "tail blob size $tlen is not a multiple of 512" }
    $tseek = 41943040          # 20 GiB in 512-byte sectors
    $tcnt = $tlen / 512
    $tmd5 = (Get-FileHash $Tail -Algorithm MD5).Hash.ToLower()
    Say ("staging " + $Tail + " (" + $tlen + " bytes) at J7WIN + 20 GiB")
    & cmd /c "adb push `"$Tail`" /sdcard/on7tail.bin 2>&1"
    $rmd5 = ((& cmd /c "adb shell md5sum /sdcard/on7tail.bin 2>NUL") | Out-String).Trim().Split()[0]
    if ($rmd5 -ne $tmd5) { throw ("tail push md5 " + $rmd5 + " != " + $tmd5) }
    & cmd /c "adb shell `"dd if=/sdcard/on7tail.bin of=/dev/block/by-name/J7WIN bs=512 seek=$tseek count=$tcnt conv=notrunc 2>NUL; sync`" 2>&1"
    & cmd /c "adb shell `"dd if=/dev/block/by-name/J7WIN of=/sdcard/on7tail.chk bs=512 skip=$tseek count=$tcnt 2>NUL; sync`" 2>&1"
    $bmd5 = ((& cmd /c "adb shell md5sum /sdcard/on7tail.chk 2>NUL") | Out-String).Trim().Split()[0]
    & cmd /c "adb shell rm -f /sdcard/on7tail.bin /sdcard/on7tail.chk" | Out-Null
    if ($bmd5 -ne $tmd5) { throw ("tail read-back md5 " + $bmd5 + " != " + $tmd5) }
    Say "tail verified on the phone"
}

Start-Process -FilePath "python" -ArgumentList @("-X", "utf8", (Join-Path $repo "tools\on7xelte-usb-log.py"), $logs) `
    -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs ("usbcap-v" + $Ver + ".out")) `
    -RedirectStandardError (Join-Path $logs ("usbcap-v" + $Ver + ".err")) | Out-Null
Start-Process -FilePath "powershell" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass",
    "-File", (Join-Path $work "watch_com.ps1"), "-Minutes", [string]($WaitMinutes + 4), "-OutDir", $logs) `
    -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs ("comcap-v" + $Ver + ".out")) `
    -RedirectStandardError (Join-Path $logs ("comcap-v" + $Ver + ".err")) | Out-Null
Say ("USB console capture started; rebooting into v" + $Ver)
& cmd /c "adb reboot 2>&1" | Out-Null

Start-Sleep -Seconds ($WaitMinutes * 60)
$newest = Get-ChildItem $logs -Filter "usblog-*.txt" |
    Where-Object { $_.Name -notlike "*-ts.txt" } | Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if ($newest) { Say ("USB log " + $newest.Name + " = " + $newest.Length + " bytes") }
else { Say "no USB log appeared" }
$com = Get-ChildItem $logs -Filter "com-*.log" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($com) { Say ("COM log " + $com.Name + " = " + $com.Length + " bytes") }
else { Say "no COM log appeared" }
Say "done waiting; capture keeps running"
