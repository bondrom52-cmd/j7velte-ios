import os, sys, time, struct, zlib, base64, textwrap, hashlib

W = r"C:\Users\blaze\work\j7velte"
ZB = os.path.join(W, "zipbuild")
GZ = os.path.join(ZB, "ios-root.img.gz")
BOOT34 = os.path.join(W, "boot_v34.img")
BOOT41 = os.path.join(W, "boot_v41.img")
TAIL = os.path.join(W, "tmp-payload", "on7tail.bin")
HELPER = os.path.join(W, "mmstest", "zcopy")
DESK = os.path.join(os.environ.get("USERPROFILE", r"C:\Users\blaze"), "Desktop")
OUTS = [os.path.join(DESK, "iOS-j7velte-flash-part%d.zip" % i) for i in (1, 2, 3, 4)]
README_DESK = os.path.join(DESK, "iOS-j7velte-flash-README.txt")

MIB = 1 << 20
ROOT_RAW_SHA = "d488b2c2f67485efeb76553d04a0ae111b249bcff46f6813d2260eb09a36b335"
ROOT_RAW_SIZE = 21474836480
# slices from the 8-member gzip stream; members 1..3 = 2.5 GiB raw each, members 4..8 = last 12.5 GiB raw
SLICES = [
    dict(name="s1", raw_off=0, raw_mib=2560, gz_off=0, gz_size=660_313_091),
    dict(name="s2", raw_off=2684354560, raw_mib=2560, gz_off=660_313_091, gz_size=1_583_943_713),
    dict(name="s3", raw_off=5368709120, raw_mib=2560, gz_off=2_244_256_804, gz_size=1_472_015_731),
    dict(name="s4", raw_off=8053063680, raw_mib=12800, gz_off=3_716_272_535, gz_size=2_095_941_455),
]
# raw shas per slice: compute/check from ios-root.raw (slice4 known from slices-info)
RAW_SHAS = {
    "s1": None, "s2": None, "s3": None,
    "s4": "b542cbd0e213910d0403e057ed47b647ae86fbb62fba7d48593f8a071b978449",
}
GZ_SHAS = {
    "s1": None, "s2": None, "s3": None, "s4": "243451c2f20a63714a5338f90e2b6102a738db3c64e6e223e8e280fef06b370b",
}
for s in SLICES:
    assert s["raw_off"] + s["raw_mib"] * MIB <= ROOT_RAW_SIZE
    if s["name"] != "s4":
        assert s["raw_off"] + s["raw_mib"] * MIB == SLICES[SLICES.index(s) + 1]["raw_off"]

def log(m): print("%s %s" % (time.strftime("%H:%M:%S"), m), flush=True)

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()

# raw slice hashes for slices 1..3 from raw image (slice4 already verified)
h = {s["name"]: hashlib.sha256() for s in SLICES}
t0 = time.time()
with open(os.path.join(W, "ios-root.raw"), "rb") as f:
    for s in SLICES:
        rem = s["raw_mib"] * MIB
        while rem > 0:
            b = f.read(min(8 << 20, rem))
            if not b: raise RuntimeError("short raw read")
            h[s["name"]].update(b); rem -= len(b)
for s in SLICES:
    if RAW_SHAS[s["name"]] is None:
        RAW_SHAS[s["name"]] = h[s["name"]].hexdigest()
    assert RAW_SHAS[s["name"]] == h[s["name"]].hexdigest(), (s["name"], RAW_SHAS[s["name"]], h[s["name"]].hexdigest())
log("raw slice shas OK (%.0fs): %s" % (time.time() - t0, {k: v[:12] for k, v in RAW_SHAS.items()}))

# gz slice CRCs and missing gz shas
crcs = {}; gzh = {s["name"]: hashlib.sha256() for s in SLICES}
t0 = time.time()
with open(GZ, "rb") as f:
    for s in SLICES:
        f.seek(s["gz_off"])
        c = 0; rem = s["gz_size"]
        while rem > 0:
            b = f.read(min(8 << 20, rem))
            if not b: raise RuntimeError("short gz read")
            c = zlib.crc32(b, c); gzh[s["name"]].update(b); rem -= len(b)
        crcs[s["name"]] = c & 0xffffffff
for s in SLICES:
    if GZ_SHAS[s["name"]] is None:
        GZ_SHAS[s["name"]] = gzh[s["name"]].hexdigest()
    assert GZ_SHAS[s["name"]] == gzh[s["name"]].hexdigest()
log("gz slice crcs/shas OK (%.0fs): %s" % (time.time() - t0, {k: "%08x" % v for k, v in crcs.items()}))
assert sum(s["gz_size"] for s in SLICES) == os.path.getsize(GZ) == 5812213990
assert sum(s["raw_mib"] for s in SLICES) * MIB == ROOT_RAW_SIZE

BOOT_SIZE = os.path.getsize(BOOT34); BOOT_SHA = sha256_file(BOOT34)
BOOT41_SIZE = os.path.getsize(BOOT41); BOOT41_SHA = sha256_file(BOOT41)
TAIL_SIZE = os.path.getsize(TAIL); TAIL_SHA = sha256_file(TAIL)
assert BOOT_SIZE == BOOT41_SIZE == 33554432 and TAIL_SIZE == 11887616
assert BOOT_SHA == "962f8703a115fb96235c833add5e38c147f27eeedbf4d1064b21241cbf562efa"
assert BOOT41_SHA == "6fed1942d28af982b46b844545428b96ef33c3226e1db4d2aeb4068fa2e78a9d"
assert TAIL_SHA == "bef1c573e5820d58ec129d4b31a82f8f9e7e9a3b792fbe3c61577edad7974ca1"

helper_b64 = "\n".join(textwrap.wrap(base64.b64encode(open(HELPER, "rb").read()).decode("ascii"), 76))

SIZE_LABELS = {1: "~0.74 GB", 2: "~1.58 GB", 3: "~1.47 GB", 4: "~2.10 GB"}

def common_header(part):
    nxt = ("Now flash iOS-j7velte-flash-part%d.zip the same way." % (part + 1)) if part < 4 else \
          "All 4 parts are installed. Reboot to system to boot iOS."
    return nxt

MARK_FUNCS = """write_mark() {
  echo "$1" > /tmp/.ios-root-$2-ok 2>/dev/null
  mkdir -p /sdcard/Fox 2>/dev/null
  echo "$1" > /sdcard/Fox/.ios-root-$2-ok 2>/dev/null
}
check_mark() {
  for f in /tmp/.ios-root-$1-ok /sdcard/Fox/.ios-root-$1-ok; do
    [ -f "$f" ] || continue
    v=$(cat "$f" 2>/dev/null)
    [ "$v" = "$2" ] && return 0
  done
  return 1
}
"""

def slice_ub(part, root_data_off, boot34_off, boot41_off, tail_off):
    s = SLICES[part - 1]
    is_first = (part == 1)
    is_last = (part == 4)
    lines = []
    lines.append("#!/sbin/sh")
    lines.append("# iOS-on-j7velte installer PART %d of 4 (OrangeFox/TWRP shell-script zip)." % part)
    lines.append("OUTFD=$2")
    lines.append("ZIP=$3")
    lines.append("LOG=/tmp/ios-install-part%d.log" % part)
    lines.append(': > "$LOG"')
    lines.append("set -o pipefail")
    lines.append('ui() { echo "ui_print $*" >&"$OUTFD"; echo "$*" >> "$LOG"; }')
    lines.append('log() { echo "$*" >> "$LOG"; }')
    lines.append('fail() { ui "ERROR: $*"; ui "Install FAILED. Details: $LOG"; exit 1; }')
    lines.append("")
    lines.append("ROOT_GZ_OFF=%d" % root_data_off)
    lines.append("ROOT_GZ_SIZE=%d" % s["gz_size"])
    lines.append("ROOT_SHA256=%s" % RAW_SHAS[s["name"]])
    lines.append("ROOT_RAW_MIB=%d" % s["raw_mib"])
    lines.append("ROOT_SEEK_MIB=%d" % (s["raw_off"] // MIB))
    if is_first:
        lines.append("BOOT_OFF=%d" % boot34_off)
        lines.append("BOOT_SIZE=%d" % BOOT_SIZE)
        lines.append("BOOT_SHA256=%s" % BOOT_SHA)
        lines.append("BOOT41_OFF=%d" % boot41_off)
        lines.append("BOOT41_SIZE=%d" % BOOT41_SIZE)
        lines.append("BOOT41_SHA256=%s" % BOOT41_SHA)
        lines.append("TAIL_OFF=%d" % tail_off)
        lines.append("TAIL_SIZE=%d" % TAIL_SIZE)
        lines.append("TAIL_SHA256=%s" % TAIL_SHA)
    lines.append("")
    lines.append('ui "iOS on Galaxy J7 NXT (j7velte) - installer PART %d of 4"' % part)
    if is_first:
        lines.append('ui "Overwrites BOOT and J7WIN (iOS root + GPU tail)."')
    else:
        lines.append('ui "Writes J7WIN bytes %d..%d of the iOS root."' % (s["raw_off"], s["raw_off"] + s["raw_mib"] * MIB))
    lines.append('[ -r "$ZIP" ] || fail "cannot read zip: $ZIP"')
    lines.append('J7SZ=$(blockdev --getsize64 /dev/block/by-name/J7WIN 2>/dev/null)')
    lines.append('[ -n "$J7SZ" ] || fail "J7WIN partition not found"')
    lines.append('[ "$J7SZ" -ge 22523395584 ] || fail "J7WIN partition too small: $J7SZ"')
    if is_first:
        lines.append('BTSZ=$(blockdev --getsize64 /dev/block/by-name/BOOT 2>/dev/null)')
        lines.append('[ -n "$BTSZ" ] || fail "BOOT partition not found"')
        lines.append('[ "$BTSZ" -ge 33554432 ] || fail "BOOT partition too small: $BTSZ"')
    lines.append('log "device=$(getprop ro.product.device) model=$(getprop ro.product.model) J7WIN=$J7SZ zip=$ZIP"')
    lines.append(MARK_FUNCS.rstrip())
    if part > 1:
        lines.append("# require all earlier parts to have been installed and verified")
        lines.append("missing=")
        for i in range(1, part):
            sname = SLICES[i - 1]["name"]
            lines.append('check_mark %s "%s" || missing="$missing part%d"' % (sname, RAW_SHAS[sname], i))
        lines.append('[ -z "$missing" ] || fail "Earlier part(s) not installed:$missing. Flash the missing zip(s) first, in order 1,2,3,4."')
        lines.append('magic=$(dd if=/dev/block/by-name/J7WIN bs=1 skip=1024 count=2 2>/dev/null)')
        lines.append('log "pre-check HFS magic: $magic"')
    if is_first:
        lines.append('if [ -e /sdcard/Fox/USE_V41_BOOT ]; then')
        lines.append('  BOOT_OFF=$BOOT41_OFF; BOOT_SHA256=$BOOT41_SHA256')
        lines.append('  BOOT_LABEL="boot_v41 (experimental MMS-438 touch kernel)"')
        lines.append('else')
        lines.append('  BOOT_LABEL="boot_v34 (verified display/lag-fixed kernel)"')
        lines.append('fi')
    lines.append("H=/tmp/ios-zcopy")
    lines.append("base64 -d > \"$H\" <<'IOSHELPER_EOF'")
    lines.append(helper_b64)
    lines.append("IOSHELPER_EOF")
    lines.append('[ -s "$H" ] || fail "could not write helper"')
    lines.append('chmod 755 "$H" || fail "could not chmod helper"')
    lines.append("")
    if is_first:
        lines.append('ui "[1/5] Flashing BOOT: $BOOT_LABEL"')
        lines.append('"$H" "$ZIP" "$BOOT_OFF" "$BOOT_SIZE" 2>>"$LOG" | dd of=/dev/block/by-name/BOOT bs=1M 2>>"$LOG"')
        lines.append('rc=$?')
        lines.append('[ "$rc" -eq 0 ] || fail "BOOT write failed (rc=$rc)"')
        lines.append('sync')
        lines.append("got=$(dd if=/dev/block/by-name/BOOT bs=1M 2>/dev/null | sha256sum | cut -d' ' -f1)")
        lines.append('[ "$got" = "$BOOT_SHA256" ] || fail "BOOT verify failed: got $got expected $BOOT_SHA256"')
        lines.append('ui "BOOT OK"')
        lines.append('ui "[2/5] Writing GPU userland tail (11.3 MiB) at J7WIN 20 GiB..."')
        lines.append('"$H" "$ZIP" "$TAIL_OFF" "$TAIL_SIZE" 2>>"$LOG" | dd of=/dev/block/by-name/J7WIN bs=512 seek=41943040 conv=notrunc 2>>"$LOG"')
        lines.append('rc=$?')
        lines.append('[ "$rc" -eq 0 ] || fail "tail write failed (rc=$rc)"')
        lines.append('sync')
        lines.append("got=$(dd if=/dev/block/by-name/J7WIN bs=512 skip=41943040 count=%d 2>/dev/null | sha256sum | cut -d' ' -f1)" % (TAIL_SIZE // 512))
        lines.append('[ "$got" = "$TAIL_SHA256" ] || fail "tail verify failed: got $got expected $TAIL_SHA256"')
        lines.append('ui "Tail OK"')
        lines.append('ui "[3/5] Writing iOS root slice 1/4 (%d MiB) to J7WIN..."' % s["raw_mib"])
        step = "[3/5]"
    else:
        lines.append('ui "[1/3] Writing iOS root slice %d/4 (%d MiB) to J7WIN at offset %d MiB..."' % (part, s["raw_mib"], s["raw_off"] // MIB))
        step = "[1/3]"
    lines.append('ui "Decompressing to eMMC: takes a few minutes. Do NOT unplug the phone."')
    lines.append('"$H" "$ZIP" "$ROOT_GZ_OFF" "$ROOT_GZ_SIZE" 2>>"$LOG" | gunzip -c 2>>"$LOG" | dd of=/dev/block/by-name/J7WIN bs=1M seek=$ROOT_SEEK_MIB conv=notrunc 2>>"$LOG"')
    lines.append('rc=$?')
    lines.append('[ "$rc" -eq 0 ] || fail "root slice write failed (rc=$rc; corrupt stream or helper/dd error)"')
    lines.append('sync')
    if is_first:
        lines.append('ui "[4/5] Verifying slice 1/4 by SHA-256 read-back (about 1 minute)..."')
        vstep = "[4/5]"
    else:
        lines.append('ui "[2/3] Verifying slice %d/4 SHA-256 read-back (about %d minute(s))..."' % (part, max(1, int(round(s["raw_mib"]/2560*0.9)))))
        vstep = "[2/3]"
    lines.append("got=$(dd if=/dev/block/by-name/J7WIN bs=1M skip=$ROOT_SEEK_MIB count=$ROOT_RAW_MIB 2>/dev/null | sha256sum | cut -d' ' -f1)")
    lines.append('[ "$got" = "$ROOT_SHA256" ] || fail "root slice %d verify failed: got $got expected $ROOT_SHA256"' % part)
    if is_first:
        lines.append('magic=$(dd if=/dev/block/by-name/J7WIN bs=1 skip=1024 count=2 2>/dev/null)')
        lines.append('log "HFS magic: $magic"')
        lines.append('[ "$magic" = "HX" ] || [ "$magic" = "H+" ] || fail "bad HFS magic after write: $magic"')
    lines.append('write_mark "$ROOT_SHA256" %s' % s["name"])
    lines.append('ui "Root slice %d/4 OK (SHA-256 matches, HFS magic $magic)"' % part if is_first else 'ui "Root slice %d/4 OK (SHA-256 matches)"' % part)
    if is_last:
        lines.append('ui "[3/4] Checking HFS+ signature and final markers..."')
        lines.append('magic=$(dd if=/dev/block/by-name/J7WIN bs=1 skip=1024 count=2 2>/dev/null)')
        lines.append('log "HFS magic: $magic"')
        lines.append('[ "$magic" = "HX" ] || [ "$magic" = "H+" ] || fail "bad HFS magic after write: $magic"')
        lines.append("missing=")
        for i in range(1, 5):
            sname = SLICES[i - 1]["name"]
            lines.append('check_mark %s "%s" || missing="$missing part%d"' % (sname, RAW_SHAS[sname], i))
        lines.append('[ -z "$missing" ] || fail "Slice verification marker(s) missing:$missing"')
        lines.append('ui "[3/4] All 4 slices verified; HFS magic $magic"')
        lines.append('rm -f "$H"')
        lines.append('ui "[4/4] PART 4 of 4 DONE! All parts installed. Reboot to system to boot iOS."')
    else:
        lines.append('rm -f "$H"')
        if is_first:
            lines.append('ui "[5/5] PART 1 of 4 DONE. Now flash part 2: iOS-j7velte-flash-part2.zip"')
        elif part == 2:
            lines.append('ui "[3/3] PART 2 of 4 DONE. Now flash part 3: iOS-j7velte-flash-part3.zip"')
        elif part == 3:
            lines.append('ui "[3/3] PART 3 of 4 DONE. Now flash part 4: iOS-j7velte-flash-part4.zip"')
    lines.append("exit 0")
    return "\n".join(lines) + "\n"

def make_readme(part, zip_size, ub_size, root_data_off):
    s = SLICES[part - 1]
    if part == 1:
        role = """PARTS (flash in order 1 -> 2 -> 3 -> 4; Order is enforced by verification markers.)
  part1  ~0.74 GB  BOOT (boot_v34 or boot_v41) + GPU tail + root slice 1: bytes 0..2.5 GiB
  part2  ~1.58 GB  root slice 2: bytes 2.5..5 GiB
  part3  ~1.47 GB  root slice 3: bytes 5..7.5 GiB
  part4  ~2.10 GB  root slice 4: bytes 7.5..20 GiB + final checks
"""
        first_detail = """1. BOOT    <- boot.img  boot_v34 (32 MiB), verified to boot iOS home screen
              with the display/lag fix (sweetfb_hz=30 sweetfb_2x=1 a5fb_noconsole=1
              cpus=8 and the AMFI/launchd boot args).
              Optional: boot_v41.img (MMS-438 touch driver + LDO34 touch power
              patch, experimental/untested) is also in this zip; to install it
              instead create an empty file /sdcard/Fox/USE_V41_BOOT before part 1.
2. J7WIN @ byte 20 GiB (sector 41943040) <- on7tail.bin (11,887,616 bytes):
              GPU userland (libon7gl.dylib + Mesa panfrost); the kernel installs
              it into /usr/lib when booted with on7tail=1.
3. J7WIN @ byte 0 <- root1.img.gz decompressed = 2,684,354,560 bytes (2.5 GiB)
              of the 21,474,836,480-byte HFSX iOS root image.
4. Verifies BOOT, tail and slice 1 by SHA-256 read-back + HFS+ "HX" magic.
"""
    else:
        role = "This is PART %d of 4. Flash parts 1 -> 2 -> 3 -> 4 in order.\n" % part
        first_detail = """Writes J7WIN @ byte %d (seek %d MiB) <- root%d.img.gz decompressed =
%d bytes (%d MiB) of the 21,474,836,480-byte HFSX iOS root image, then
verifies the slice by SHA-256 read-back.
""" % (s["raw_off"], s["raw_off"] // MIB, part, s["raw_mib"] * MIB, s["raw_mib"])
    contents = """root%d.img.gz   %d bytes at zip offset %d
  decompressed size %d bytes
  decompressed SHA-256 %s
  gzip SHA-256         %s
""" % (part, s["gz_size"], root_data_off, s["raw_mib"] * MIB, RAW_SHAS[s["name"]], GZ_SHAS[s["name"]])
    if part == 1:
        contents += """boot.img          %d bytes  SHA-256 %s
boot_v41.img      %d bytes  SHA-256 %s
on7tail.bin       %d bytes  SHA-256 %s
""" % (BOOT_SIZE, BOOT_SHA, BOOT41_SIZE, BOOT41_SHA, TAIL_SIZE, TAIL_SHA)
    nxt = ("Now flash iOS-j7velte-flash-part%d.zip." % (part + 1)) if part < 4 else \
          "All parts are installed. Reboot to system to boot iOS."
    return """iOS on Samsung Galaxy J7 NXT/Neo (j7velte, SM-J701F)
OrangeFox/TWRP flashable installer - PART %(part)d of 4
========================================================================================

Flash parts 1, 2, 3, 4 in order (each is a separate zip under 2 GiB, so both
adb sideload and file-path install work on this OrangeFox recovery).

%(role)s
WARNING: overwrites BOOT and J7WIN only (the iOS root + GPU tail). Nothing else
(EFS/modem/PERSISTENT/Android partitions) is touched.

HOW TO FLASH FROM A PC (adb sideload; no SD card needed)
--------------------------------------------------------
In OrangeFox main menu choose ADB Sideload and swipe to start it, then on the PC:
  adb sideload iOS-j7velte-flash-part1.zip
Wait until it finishes and OrangeFox returns to the menu, then repeat for part2,
part3, part4 (start ADB Sideload again before each adb sideload command).
Or with the phone in normal recovery (not sideload mode) from a PC shell:
  adb shell "/sbin/twrp set tw_signed_zip_verify 0"
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part1.zip
  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"
  adb sideload iOS-j7velte-flash-part2.zip
  ... (same for part3 and part4)

Alternative microSD / USB OTG: copy all 4 zips to the card/drive and install in
order from OrangeFox, or adb shell "/sbin/twrp install /external_sd/iOS-j7velte-flash-part1.zip".

If OrangeFox reports "Zip signature verification failed", turn OFF "Zip signature
verification" in OrangeFox settings (or adb shell "/sbin/twrp set tw_signed_zip_verify 0").
The zips are unsigned.

You may reboot between parts; progress markers are kept in /sdcard/Fox and
/tmp. Parts 2..4 verify that earlier slices were installed correctly.

WHAT PART %(part)d DOES
-----------------
%(first_detail)s
After each slice is verified a marker is written. Part 4 additionally checks the
HFS+ magic and all 4 slice markers. Full 20 GiB image SHA-256:
%(root_sha)s

KNOWN LIMITATIONS
-----------------
boot.img (boot_v34): boots iOS with display working; touch does NOT work.
boot_v41.img: MMS-438 touch driver + LDO34 regulator fix included, not yet
boot-tested. Re-run part 1 to restore boot_v34 (or delete USE_V41_BOOT first).

%(restore)s
PART %(part)d ZIP CONTENTS
-------------------
%(contents)sMETA-INF/com/google/android/update-binary  %(ub_size)d bytes  installer script
META-INF/com/google/android/updater-script dummy
README.txt        this file
Total part %(part)d zip size: %(zip_size)d bytes

NEXT STEP
---------
%(nxt)s
""" % dict(part=part, role=role, first_detail=first_detail, root_sha=ROOT_RAW_SHA,
           restore="If you need the original pre-iOS J7WIN contents back, the backup is on the PC at\nC:\\Users\\blaze\\work\\j7velte\\backup\\j7win.raw (22.5 GB; only copy - keep it).\n",
           contents=contents, ub_size=ub_size, zip_size=zip_size, nxt=nxt)

def build_zip(part, fixed, make_dynamic):
    items = []
    for name, data in fixed:
        if isinstance(data, tuple):
            sname = data[3]
            items.append(dict(name=name, kind="gz", goff=data[1],
                              size=data[2], crc=crcs[sname]))
        else:
            items.append(dict(name=name, kind="bytes", data=data, size=len(data)))
    off = 0
    for it in items:
        it["off"] = off
        it["data_off"] = off + 30 + len(it["name"].encode())
        off += 30 + len(it["name"].encode()) + it["size"]
    fixed_data_offs = {it["name"]: it["data_off"] for it in items}
    ub_name = "META-INF/com/google/android/update-binary"
    us_name = "META-INF/com/google/android/updater-script"
    rm_name = "README.txt"
    us_b = b"# dummy: installer is update-binary\n"
    est = off + 30 + len(ub_name) + 9000 + 30 + len(us_name) + len(us_b) + 30 + len(rm_name) + 6000 + 500
    for iteration in range(15):
        ub, readme = make_dynamic(fixed_data_offs, est)
        ub_b = ub.encode("ascii"); rd_b = readme.encode("ascii")
        assert b"\r" not in ub_b
        dynam = [
            dict(name=ub_name, kind="bytes", data=ub_b, size=len(ub_b)),
            dict(name=us_name, kind="bytes", data=us_b, size=len(us_b)),
            dict(name=rm_name, kind="bytes", data=rd_b, size=len(rd_b)),
        ]
        doff = off
        for it in dynam:
            it["off"] = doff; it["data_off"] = doff + 30 + len(it["name"].encode())
            doff += 30 + len(it["name"].encode()) + it["size"]
        cd_off = doff
        cd_size = sum(46 + len(it["name"].encode()) for it in items + dynam)
        total = cd_off + cd_size + 22
        if total == est:
            allitems = items + dynam
            break
        est = total
    else:
        raise SystemExit("layout did not converge part %d" % part)
    assert total < 0xffffffff, total  # sideload file size is 32-bit (wraps at 4 GiB); orange fox rejects >4 GiB
    log("%s: total=%d (%.3f GiB) cd_off=%d items=%d" % (os.path.basename(OUTS[part - 1]), total,
        total / (1 << 30), cd_off, len(allitems)))
    out_path = OUTS[part - 1]
    with open(out_path, "wb") as f:
        for it in allitems:
            nb = it["name"].encode()
            if it["kind"] == "gz":
                f.write(struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, 0, 0, 0, 0x21,
                                    it["crc"], it["size"], it["size"], len(nb), 0) + nb)
                assert f.tell() == it["data_off"]
                with open(GZ, "rb") as src:
                    src.seek(it["goff"]); rem = it["size"]
                    while rem > 0:
                        b = src.read(min(8 << 20, rem))
                        if not b: raise RuntimeError("short copy")
                        f.write(b); rem -= len(b)
            else:
                d = it["data"]; crc = zlib.crc32(d) & 0xffffffff
                f.write(struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, 0, 0, 0, 0x21,
                                    crc, len(d), len(d), len(nb), 0) + nb + d)
        assert f.tell() == cd_off
        for it in allitems:
            nb = it["name"].encode()
            crc = it["crc"] if it["kind"] == "gz" else (zlib.crc32(it["data"]) & 0xffffffff)
            f.write(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014b50, 20, 20, 0, 0, 0, 0x21,
                                crc, it["size"], it["size"], len(nb), 0, 0, 0, 0, 0, it["off"]) + nb)
        f.write(struct.pack("<IHHHHIIH", 0x06054b50, 0, 0, len(allitems), len(allitems),
                            cd_size, cd_off, 0))
        f.truncate()
    assert os.path.getsize(out_path) == total
    return total, fixed_data_offs, allitems

def fixed_entries(part):
    s = SLICES[part - 1]
    if part == 1:
        return [
            ("root1.img.gz", ("gz", s["gz_off"], s["gz_size"], s["name"])),
            ("boot.img", open(BOOT34, "rb").read()),
            ("boot_v41.img", open(BOOT41, "rb").read()),
            ("on7tail.bin", open(TAIL, "rb").read()),
        ]
    return [("root%d.img.gz" % part, ("gz", s["gz_off"], s["gz_size"], s["name"]))]

def main():
    for p in OUTS:
        if os.path.exists(p):
            os.remove(p)
    results = {}
    for part in (1, 2, 3, 4):
        def make_dynamic(fixed_data_offs, est, part=part):
            if part == 1:
                ub = slice_ub(1, fixed_data_offs["root1.img.gz"], fixed_data_offs["boot.img"],
                              fixed_data_offs["boot_v41.img"], fixed_data_offs["on7tail.bin"])
                root_off = fixed_data_offs["root1.img.gz"]
            else:
                ub = slice_ub(part, fixed_data_offs["root%d.img.gz" % part], 0, 0, 0)
                root_off = fixed_data_offs["root%d.img.gz" % part]
            readme = make_readme(part, est, len(ub.encode("ascii")), root_off)
            return ub, readme
        t0 = time.time()
        total, offs, items = build_zip(part, fixed_entries(part), make_dynamic)
        log("part %d written in %.0fs" % (part, time.time() - t0))
        results[part] = dict(total=total, offs=offs, items=items)
    # combined desktop README with exact sizes
    lines = []
    lines.append("iOS on Samsung Galaxy J7 NXT/Neo (j7velte, SM-J701F) - OrangeFox/TWRP flashable installer")
    lines.append("========================================================================================")
    lines.append("")
    lines.append("Four zips, flash in order 1 -> 2 -> 3 -> 4 (each is < 4 GiB so both adb sideload and")
    lines.append("file-path install work on OrangeFox recovery):")
    lines.append("")
    for part in (1, 2, 3, 4):
        r = results[part]
        lines.append("  iOS-j7velte-flash-part%d.zip  %10d bytes  (%s)" % (part, r["total"], SIZE_LABELS[part]))
        if part == 1:
            desc = "BOOT (boot_v34; or v41 via /sdcard/Fox/USE_V41_BOOT) + GPU tail + root slice 1: bytes 0..2.5 GiB"
        else:
            desc = "root slice %d: bytes %s" % (part, ["", "", "2.5..5 GiB", "5..7.5 GiB", "7.5..20 GiB"][part])
        lines.append("      payload: %s" % desc)
    lines.append("")
    lines.append("WHY 4 PARTS: OrangeFox's zip reader rejects archives > 4 GiB, and its adb sideload")
    lines.append("service mishandles files >= 4 GiB (sideload size is truncated to 32 bits). The 20 GiB HFSX iOS root")
    lines.append("compresses to 5.8 GiB of gzip, so it is split on gzip-member boundaries into 4")
    lines.append("independently verified slices. Each part checks its slice by SHA-256 read-back")
    lines.append("and writes a marker in /tmp and /sdcard/Fox; parts 2-4 refuse to run until the")
    lines.append("earlier parts are installed/verified.")
    lines.append("")
    lines.append("HOW TO FLASH FROM A PC (adb sideload; no SD card needed)")
    lines.append("--------------------------------------------------------")
    lines.append("In OrangeFox main menu choose ADB Sideload and swipe, then on the PC run:")
    lines.append("  adb sideload iOS-j7velte-flash-part1.zip")
    lines.append("When it finishes and OrangeFox returns to the menu, repeat for part2, part3, part4")
    lines.append("(start ADB Sideload again before each command). Or from a PC shell with the phone")
    lines.append("in recovery (not sideload mode):")
    lines.append('  adb shell "/sbin/twrp set tw_signed_zip_verify 0"')
    for part in (1, 2, 3, 4):
        lines.append('  adb shell "( /sbin/twrp sideload >/tmp/sl.log 2>&1 & )"')
        lines.append("  adb sideload iOS-j7velte-flash-part%d.zip" % part)
    lines.append("")
    lines.append("Or copy all 4 zips to a microSD card / USB OTG drive and install them in order")
    lines.append("from OrangeFox (Install -> select zip). If OrangeFox reports \"Zip signature")
    lines.append("verification failed\", disable Zip signature verification in OrangeFox settings")
    lines.append('(or adb shell "/sbin/twrp set tw_signed_zip_verify 0"). The zips are unsigned.')
    lines.append("")
    lines.append("Boot notes: part1 installs boot_v34 (verified boots iOS home screen; touch does not")
    lines.append("work). boot_v41.img (experimental MMS-438 touch driver + LDO34 touch power patch)")
    lines.append("is included in part1 but not installed by default; create an empty file")
    lines.append("/sdcard/Fox/USE_V41_BOOT before flashing part1 to install it instead.")
    lines.append("WARNING: overwrites BOOT and J7WIN only (iOS root + GPU tail); EFS/modem/PERSISTENT untouched.")
    lines.append("You may reboot between parts; markers persist in /sdcard/Fox.")
    lines.append("")
    lines.append("Boot: reboot to system after part4. iOS root on J7WIN; boot args read")
    lines.append("emmcroot=J7WIN rootrw=1 (on7tail=1 installs GPU libs from the 20 GiB tail).")
    lines.append("")
    lines.append("Full 20 GiB root image SHA-256: %s" % ROOT_RAW_SHA)
    lines.append("Original pre-iOS J7WIN backup on PC: C:\\Users\\blaze\\work\\j7velte\\backup\\j7win.raw (22.5 GB, only copy - keep it)")
    open(README_DESK, "w", newline="\n").write("\n".join(lines) + "\n")
    with open(os.path.join(ZB, "parts4-final-info.txt"), "w") as f:
        for part in (1, 2, 3, 4):
            r = results[part]
            f.write("PART%d path=%s size=%d\n" % (part, OUTS[part - 1], r["total"]))
            for it in r["items"]:
                f.write("  %s off=%d data_off=%d size=%d\n" % (it["name"], it["off"], it["data_off"], it["size"]))
    log("ALL DONE")

if __name__ == "__main__":
    main()






