$ErrorActionPreference = "Stop"
$dir = "C:\Users\blaze\work\j7velte\backup"
New-Item -ItemType Directory -Force $dir | Out-Null
$out = Join-Path $dir "j7win.raw"
$expect = 22523395072   # mmcblk0p25 = 21995503 KiB

# J7WIN (GPT p25, 21 GiB, NTFS) is the only area big enough for the iOS root.
# It holds real content, so take a raw copy on the PC first: then the write is
# reversible and Android/whatever was there can be restored with
#   adb push j7win.raw /tmp/ && adb shell dd if=/tmp/j7win.raw of=/dev/block/by-name/J7WIN
if (Test-Path $out) {
    $have = (Get-Item $out).Length
    if ($have -eq $expect) { Write-Host "backup already complete ($have bytes)"; exit 0 }
    Write-Host "removing partial backup ($have bytes)"
    Remove-Item $out -Force
}

$sw = [Diagnostics.Stopwatch]::StartNew()
$arg = 'adb exec-out "dd if=/dev/block/by-name/J7WIN bs=1M 2>nul" > "' + $out + '"'
Write-Host "streaming J7WIN to $out ..."
$p = Start-Process -FilePath "cmd.exe" -ArgumentList "/c", $arg -NoNewWindow -Wait -PassThru
$len = (Get-Item $out).Length
Write-Host ("streamed " + $len + " bytes in " + [int]$sw.Elapsed.TotalMinutes + " min (" + [math]::Round($len / 1MB / [math]::Max($sw.Elapsed.TotalSeconds, 1), 1) + " MB/s)")
if ($len -ne $expect) { throw ("size mismatch: got " + $len + " want " + $expect) }

$h = (Get-FileHash $out -Algorithm SHA256).Hash
Set-Content -Path (Join-Path $dir "j7win.raw.sha256") -Value ($h + "  j7win.raw") -Encoding ascii
Write-Host "sha256 $h"
Write-Host "backup OK: $out"
