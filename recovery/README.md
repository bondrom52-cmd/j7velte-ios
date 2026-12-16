iOS on Samsung Galaxy J7 NXT/Neo (j7velte, SM-J701F) - OrangeFox/TWRP flashable installer
========================================================================================

Four zips, flash in order 1 -> 2 -> 3 -> 4 (each is < 4 GiB so both adb sideload and
file-path install work on OrangeFox recovery):

  iOS-j7velte-flash-part1.zip   739323048 bytes  (~0.74 GB)
      payload: BOOT (boot_v34; or v41 via /sdcard/Fox/USE_V41_BOOT) + GPU tail + root slice 1: bytes 0..2.5 GiB
  iOS-j7velte-flash-part2.zip  1583954248 bytes  (~1.58 GB)
      payload: root slice 2: bytes 2.5..5 GiB
  iOS-j7velte-flash-part3.zip  1472026375 bytes  (~1.47 GB)
      payload: root slice 3: bytes 5..7.5 GiB
  iOS-j7velte-flash-part4.zip  2095953047 bytes  (~2.10 GB)
      payload: root slice 4: bytes 7.5..20 GiB

WHY 4 PARTS: OrangeFox's zip reader rejects archives > 4 GiB, and its adb sideload
service mishandles files >= 4 GiB (sideload size is truncated to 32 bits). The 20 GiB HFSX iOS root
compresses to 5.8 GiB of gzip, so it is split on gzip-member boundaries into 4
independently verified slices. Each part checks its slice by SHA-256 read-back
and writes a marker in /tmp and /sdcard/Fox; parts 2-4 refuse to run until the
earlier parts are installed/verified.

HOW TO FLASH FROM A PC (adb sideload; no SD card needed)
--------------------------------------------------------
In OrangeFox main menu choose ADB Sideload and swipe, then on the PC run:
  adb sideload iOS-j7velte-flash-part1.zip
When it finishes and OrangeFox returns to the menu, repeat for part2, part3, part4
(start ADB Sideload again before each command). Or from a PC shell with the phone
in recovery (not sideload mode):
  adb shell "/sbin/twrp set tw_signed_zip_verify 0"
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part1.zip
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part2.zip
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part3.zip
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part4.zip

Or copy all 4 zips to a microSD card / USB OTG drive and install them in order
from OrangeFox (Install -> select zip). If OrangeFox reports "Zip signature
verification failed", disable Zip signature verification in OrangeFox settings
(or adb shell "/sbin/twrp set tw_signed_zip_verify 0"). The zips are unsigned.

Boot notes: part1 installs boot_v34 (verified boots iOS home screen; touch does not
work). boot_v41.img (experimental MMS-438 touch driver + LDO34 touch power patch)
is included in part1 but not installed by default; create an empty file
/sdcard/Fox/USE_V41_BOOT before flashing part1 to install it instead.
WARNING: overwrites BOOT and J7WIN only (iOS root + GPU tail); EFS/modem/PERSISTENT untouched.
You may reboot between parts; markers persist in /sdcard/Fox.

Boot: reboot to system after part4. iOS root on J7WIN; boot args read
emmcroot=J7WIN rootrw=1 (on7tail=1 installs GPU libs from the 20 GiB tail).

Full 20 GiB root image SHA-256: d488b2c2f67485efeb76553d04a0ae111b249bcff46f6813d2260eb09a36b335
Original pre-iOS J7WIN backup on PC: C:\Users\blaze\work\j7velte\backup\j7win.raw (22.5 GB, only copy - keep it)

Part zip SHA-256:
  64a3a80a36e86935f49763bf5d5bba3d8f25c82a54dec00d1f2fac534cf6cf72  iOS-j7velte-flash-part1.zip  (739323048 bytes)
  651c83676d75355f02e0c961af76a8404b045c98373bb40b9e77f56ee1a267bd  iOS-j7velte-flash-part2.zip  (1583954248 bytes)
  bf0c029b83bb6bcab6f967c1ef47559e18aa9b0decf4aa7602322f767c1c6ee6  iOS-j7velte-flash-part3.zip  (1472026375 bytes)
  6b36f902726fcf5d25f3bd22819a851e14dc2020a4d17474647d3301dceb0cc2  iOS-j7velte-flash-part4.zip  (2095953047 bytes)

Tested end-to-end on 2026-12-16 via adb sideload from OrangeFox recovery (all 4 parts
from scratch, phone rebooted between parts). On-device read-back after part4: BOOT
SHA-256 962f8703..., tail SHA-256 bef1c573..., HFS+ magic "HX", full 20 GiB root
SHA-256 d488b2c2... (matches).

If the phone has since been used for another project: ALWAYS start with part1
(it rewrites BOOT, the GPU tail and root slice 1). Do not start at part2/3/4,
even if /sdcard/Fox/.ios-root-s*-ok marker files still exist from an old install.


# recovery/ - OrangeFox restore installer (j7velte)

The phone is restored from backup with four sequential classic (non-zip64) ZIPs
on the PC desktop (`C:\Users\blaze\Desktop\iOS-j7velte-flash-part{1..4}.zip`).
They are not stored in this git repo (5.9 GB total). The rules that produced
them are in `make_parts4.py` and the output is reproducible from the 5.8 GB
gzip stream `ios-root.img.gz` (sha256
`ed95e8c6d72c8b883cb8541906c7495c69e93a7e2e82331f1c53e1b26b3f8ca8`)
plus `recovery/boot/boot_v34.img`, `boot_v41.img`, `on7tail.bin` and
`recovery/zcopy`.

Why four parts:
- OrangeFox recovery on this phone (Android 9, libziparchive) rejects any ZIP
  file larger than 4 GiB with "ZIP file is corrupt!" (tested: 3 GB OK,
  4.3 GB / 5.89 GB rejected).
- adb sideload truncates the file size to 32 bits (5,857,798,826 bytes showed
  up as 1,562,831,530), so a zip must stay under 4 GiB for sideload too.
- The 20 GiB HFSX iOS root compresses to ~5.8 GiB of gzip, split on
  gzip-member boundaries into raw slices:
  s1 0..2.5 GiB, s2 2.5..5 GiB, s3 5..7.5 GiB, s4 7.5..20 GiB.

Each part:
- stores `rootN.img.gz` uncompressed (stored) at offset 42 (classic local header);
- has a shell-script `META-INF/com/google/android/update-binary` (`#!/sbin/sh`);
- extracts the embedded base64 static aarch64 `zcopy` helper to `/tmp/ios-zcopy`;
- part 1 writes BOOT (`boot_v34.img`, or `boot_v41.img` if `/sdcard/Fox/USE_V41_BOOT`
  exists), GPU tail `on7tail.bin` at J7WIN byte 20 GiB (sector 41943040), and root
  slice 1; parts 2-4 write root slices 2-4;
- decompresses via `zcopy ZIP OFF LEN | gunzip -c | dd of=/dev/block/by-name/J7WIN bs=1M seek=<MiB> conv=notrunc`
  (do not use dd `count=` on the pipe: busybox counts partial reads as records);
- verifies by SHA-256 read-back of the slice, checks HFS+ magic `HX` at byte 1024,
  and writes markers `/tmp/.ios-root-sN-ok` and `/sdcard/Fox/.ios-root-sN-ok`.

PC-side verification: `python check_parts4.py` (checks CRC, entry sizes, gzip
sha256 in README, extracts update-binary-p*.sh). Builder: `python make_parts4.py`
(expects files under `C:\Users\blaze\work\j7velte`; edit the paths at the top if
re-hosting). The `slices-info.txt` / `parts-info.txt` files record hashes and
sizes of the gzip members.

End-to-end test 2026-12-16 via adb sideload from OrangeFox:
part1 144 s, part2 217 s, part3 203 s, part4 520 s, all slices SHA-256 matched;
final on-device J7WIN 0..20 GiB SHA-256 =
`d488b2c2f67485efeb76553d04a0ae111b249bcff46f6813d2260eb09a36b335`,
BOOT SHA-256 = `962f8703a115fb96235c833add5e38c147f27eeedbf4d1064b21241cbf562efa`,
tail SHA-256 = `bef1c573e5820d58ec129d4b31a82f8f9e7e9a3b792fbe3c61577edad7974ca1`.

Flashing from a PC (phone in OrangeFox recovery, unsigned zips require disabling
zip signature verification):
```
adb shell "/sbin/twrp set tw_signed_zip_verify 0; ( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
adb sideload iOS-j7velte-flash-part1.zip
# repeat the two lines for part2, part3, part4
```
If the phone has since been used for another project, always start with part1
(it rewrites BOOT, the GPU tail and root slice 1); do not start at part2/3/4
even if old `/sdcard/Fox/.ios-root-s*-ok` marker files exist.
See top-level `NOTES.md` for the complete project log and `README.md` for the
partition/root image details. The original pre-iOS J7WIN backup
(`work\j7velte\backup\j7win.raw`, 22.5 GB) and uncompressed root
(`work\j7velte\ios-root.raw`, 20 GiB) are PC-only, not in this repo.
