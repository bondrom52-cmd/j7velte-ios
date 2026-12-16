#!/usr/bin/env python3
"""Stage files for the kernel's on7tail installer (xnu 0209, boot-arg on7tail=1).

  on7tail-blob.py OUT.bin SPEC...

  SPEC = DEST=SRC,MODE
    DEST  absolute path in the iOS root (its directory must exist: the kernel makes none)
    SRC   local file whose bytes go there
    MODE  octal (0755)

The blob is written at the start of the unused tail of the J7WIN partition: the
HFS+ root volume is exactly the 20 GiB root image (2,147,483,6480 bytes = the
whole image), while the partition is ~1 GiB larger, so nothing there is ever
allocated by the file system.  flash_tail.ps1 does the `dd seek=`; the kernel
reads the manifest and the files through its eMMC driver (a5xelte_emmc.c) and
writes them into the mounted root before launchd.  Unlike the on7put payload
(0194) this costs no BOOT image space, so an 11 MB Mesa goes in as it is.

Layout, little endian, 4096-byte header at ON7TAIL_BASE (20 GiB):
   0  magic "ON7TAIL1" u64 | version u32 = 1 | count u32 | hdr_size u32 = 4096 |
      reserved u32 | data_off u64 (partition offset of the first file)
  32  entries, 144 bytes each: path[120] | mode u32 | len u32 | off u64 | fnv u64
FILES follow at 512-byte boundaries; `off` is relative to data_off.
"""
import os
import struct
import sys

BASE = 20 * 1024 ** 3          # end of the 20 GiB HFS+ volume = J7WIN tail start
HDR = 4096
ENTRY = 144
MAX = 16
MAGIC = int.from_bytes(b'ON7TAIL1', 'little')


def fnv(b):
    h = 0xcbf29ce484222325
    for c in b:
        h = ((h ^ c) * 0x100000001b3) & 0xffffffffffffffff
    return h


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out, specs = sys.argv[1], sys.argv[2:]
    if len(specs) > MAX:
        sys.exit(f'{len(specs)} files, the manifest holds {MAX}')

    files = []
    cursor = 0
    for spec in specs:
        dest, rest = spec.split('=', 1)
        src, mode = rest.rsplit(',', 1)
        if not dest.startswith('/') or len(dest.encode()) >= 120:
            sys.exit('bad DEST ' + dest)
        data = open(src, 'rb').read()
        pos = (cursor + 511) & ~511
        cursor = pos + len(data)
        files.append((dest, pos, data, int(mode, 8)))
        print('%s <- %s: %d bytes, mode %o, tail + 0x%x' %
              (dest, src, len(data), int(mode, 8), HDR + pos))

    data_size = 0
    for _d, pos, data, _m in files:
        data_size = pos + len(data)
    blob = bytearray(HDR + ((data_size + 511) & ~511))
    struct.pack_into('<QIIIIQ', blob, 0, MAGIC, 1, len(files), HDR, 0, BASE + HDR)
    for i, (dest, pos, data, mode) in enumerate(files):
        o = 32 + i * ENTRY
        struct.pack_into('<120sIIQQ', blob, o, dest.encode(), mode, len(data), pos, fnv(data))
        blob[HDR + pos:HDR + pos + len(data)] = data

    open(out, 'wb').write(blob)
    print('wrote %s: %d bytes (%d header, %d files), fnv of the blob %016x' %
          (out, len(blob), HDR, len(files), fnv(bytes(blob))))
    print('flash: adb push %s /sdcard/on7tail.bin; adb shell "dd if=/sdcard/on7tail.bin '
          'of=/dev/block/by-name/J7WIN bs=512 seek=%d conv=notrunc; sync"' %
          (os.path.basename(out), BASE // 512))


if __name__ == '__main__':
    main()
