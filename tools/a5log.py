#!/usr/bin/env python3
"""Decode the A5XELTE persistent console ring (bsd/dev/a5xelte_emmc.c, 0047).

  a5log.py AREA.bin [OUT.txt]

AREA.bin is the first 8193 * 512 = 4,194,816 bytes of the log partition
(USERDATA on j7velte since 0212, SYSTEM on the older layout): sector 0 holds
the header (8-byte magic "A5XLOG1\\0" since 0200, "A5LOG1\\0" in the old
builds; u32 version, u32 ring size, u64 total bytes, u64 flush seq) and
sectors 1..8192 the ring.  Byte n of the console stream is at ring offset
n % size.  tools-pc/pull_a5log.ps1 reads it from recovery with
`dd if=/dev/block/by-name/USERDATA bs=512 count=8193`.
"""
import struct
import sys

MAGICS = (b'A5XLOG1', b'A5LOG1')

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], 'rb').read()
    if len(data) < 512:
        sys.exit('area is %d bytes, need at least the header' % len(data))
    magic = data[:8]
    if not any(magic.startswith(m) for m in MAGICS):
        sys.exit('no A5XLOG1/A5LOG1 header: magic %r (the kernel log was '
                 'never enabled on this partition)' % magic)
    version, size = struct.unpack_from('<II', data, 8)
    total, seq = struct.unpack_from('<QQ', data, 16)
    if version != 1 or size == 0 or size > len(data) - 512:
        sys.exit('header says version %d, ring %d bytes, area has %d'
                 % (version, size, len(data) - 512))
    ring = data[512:512 + size]
    if total <= size:
        text = ring[:total]
    else:
        start = total % size
        text = ring[start:] + ring[:start]
    out = text.decode('utf-8', 'replace').replace('\r', '')
    print('# magic %s, ring %d bytes, total %d, flush #%d%s'
          % (magic.rstrip(b'\0').decode('ascii', 'replace'), size, total, seq,
             ' (wrapped: oldest bytes lost)' if total > size else ''),
          file=sys.stderr)
    if len(sys.argv) > 2:
        open(sys.argv[2], 'w', encoding='utf-8').write(out)
        print('wrote %s (%d bytes)' % (sys.argv[2], len(out)), file=sys.stderr)
    else:
        sys.stdout.write(out)

if __name__ == '__main__':
    main()
