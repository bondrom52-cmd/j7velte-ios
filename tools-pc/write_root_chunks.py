#!/usr/bin/env python3
"""Put the 20 GiB iOS root image on the phone, chunk by chunk.

`adb shell dd` via stdin moves ~1 MB/s on this setup, but `adb push`/`adb pull`
do 22/27 MB/s. So: decompress the split gzip to a local raw image once, then
for each 1280 MiB chunk push it to /sdcard (1.9 GiB free), `dd ... seek=` it
into the target, and read every chunk back to compare.

  write_root_chunks.py PARTSDIR [--device /dev/block/by-name/J7WIN]
                       [--raw ios-root.raw] [--chunk-mib 1280]
                       [--expected-size 21474836480] [--no-verify]
"""
import argparse
import glob
import gzip
import hashlib
import os
import subprocess
import sys
import time

REMOTE = '/sdcard/a5wchunk.bin'
REMOTE_RD = '/sdcard/a5rchunk.bin'


def adb(*args, check=True, **kw):
    return subprocess.run(['adb', *args], check=check, **kw)


def sh(cmd):
    return adb('shell', cmd, capture_output=True, text=True).stdout


def md5_file(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def adb_state():
    return subprocess.run(['adb', 'get-state'], capture_output=True, text=True).stdout.strip()


def need_recovery():
    state = adb_state()
    if state != 'recovery':
        sys.exit(f'adb state is {state!r}, need recovery')


def make_raw(partsdir, raw, expected):
    parts = sorted(glob.glob(os.path.join(partsdir, '*.part*')))
    if not parts:
        sys.exit('no .part files in ' + partsdir)
    if os.path.exists(raw) and os.path.getsize(raw) == expected:
        print('raw image already decompressed:', raw)
        return raw

    print(f'decompressing {len(parts)} parts '
          f'({sum(os.path.getsize(p) for p in parts) / 2**30:.2f} GiB gz) -> {raw}')

    class Parts:
        """The parts are one continuous gzip stream."""

        def __init__(self, paths):
            self.paths, self.idx, self.fp = paths, 0, None

        def read(self, n=-1):
            while True:
                if self.fp is None:
                    if self.idx >= len(self.paths):
                        return b''
                    self.fp = open(self.paths[self.idx], 'rb')
                    self.idx += 1
                b = self.fp.read(-1 if n < 0 else n)
                if b:
                    return b
                self.fp.close()
                self.fp = None

    total = 0
    h = hashlib.sha256()
    t0 = time.time()
    last = 0
    with gzip.GzipFile(fileobj=Parts(parts), mode='rb') as gz, open(raw, 'wb') as out:
        while True:
            b = gz.read(1 << 20)
            if not b:
                break
            out.write(b)
            h.update(b)
            total += len(b)
            if total - last >= (1 << 30):
                last = total
                print(f'  {total / 2**30:5.2f} GiB', flush=True)
    print(f'decompressed {total} bytes in {time.time() - t0:.0f} s, sha256 {h.hexdigest()}')
    if total != expected:
        sys.exit(f'stream size {total} != expected {expected}')
    sums = os.path.join(partsdir, 'SHA256SUMS')
    if os.path.exists(sums):
        for line in open(sums):
            parts_line = line.split()
            if len(parts_line) == 2 and parts_line[1].endswith('ios-root.img'):
                if parts_line[0] != h.hexdigest():
                    sys.exit(f'raw image sha256 {h.hexdigest()} != {parts_line[0]}')
                print('raw image matches SHA256SUMS ios-root.img')
    with open(raw, 'rb') as f:
        f.seek(1024)
        magic = f.read(2)
    print(f'HFS+ volume signature at 1024: {magic!r}')
    if magic not in (b'HX', b'H+'):
        sys.exit('not an HFS+ volume image')
    return raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('partsdir', nargs='?')
    ap.add_argument('--device', default='/dev/block/by-name/J7WIN')
    ap.add_argument('--raw', default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  'ios-root.raw'))
    ap.add_argument('--chunk-mib', type=int, default=1280)
    ap.add_argument('--expected-size', type=int, default=21474836480)
    ap.add_argument('--no-verify', action='store_true')
    ap.add_argument('--skip-write', action='store_true', help='only verify what is there')
    ap.add_argument('--prepare-only', action='store_true',
                    help='just decompress/check the raw image, do not talk to the phone')
    ap.add_argument('--use-raw', action='store_true',
                    help='write --raw as-is (e.g. restore backup/j7win.raw)')
    args = ap.parse_args()

    # Decompress first: it needs no phone, so the 20 GiB raw image can be
    # prepared while recovery is still being plugged in.
    if args.use_raw:
        if not os.path.exists(args.raw) or os.path.getsize(args.raw) != args.expected_size:
            sys.exit(f'{args.raw} missing or not {args.expected_size} bytes')
        raw = args.raw
        print('writing', raw, 'as-is')
    else:
        raw = make_raw(args.partsdir, args.raw, args.expected_size)

    if args.prepare_only:
        print('prepare-only: raw image ready, not touching the phone')
        return 0
    need_recovery()
    size = os.path.getsize(raw)
    chunk = args.chunk_mib << 20
    if size % chunk:
        sys.exit(f'image size {size} is not a multiple of the chunk size; '
                 'pick --chunk-mib so dd skip/count stay MiB aligned')
    nchunks = size // chunk
    print(f'{size / 2**30:.2f} GiB, {nchunks} chunks of {args.chunk_mib} MiB')

    tmp = os.path.join(os.path.dirname(raw), 'chunk.tmp')
    t0 = time.time()

    if not args.skip_write:
        off = 0
        for i in range(nchunks):
            want = min(chunk, size - off)
            with open(raw, 'rb') as f:
                f.seek(off)
                with open(tmp, 'wb') as o:
                    o.write(f.read(want))
            md5 = md5_file(tmp)
            adb('push', tmp, REMOTE, capture_output=True, check=True)
            remote_md5 = sh(f'md5sum {REMOTE} 2>/dev/null').split()[0].strip()
            if remote_md5 != md5:
                sys.exit(f'chunk {i}: push md5 mismatch {remote_md5} != {md5}')
            mib = (want + (1 << 20) - 1) >> 20
            sh(f'dd if={REMOTE} of={args.device} bs=1M seek={off >> 20} '
               f'count={mib} conv=notrunc 2>/dev/null')
            sh(f'rm -f {REMOTE}')
            off += want
            rate = off / (time.time() - t0) / 2 ** 20
            print(f'  wrote {off / 2**30:5.2f} / {size / 2**30:.2f} GiB '
                  f'({rate:.1f} MiB/s)', flush=True)
        sh('sync')
        print(f'write done in {(time.time() - t0) / 60:.1f} min')

    if args.no_verify:
        return 0

    print('verifying every chunk (read back from the phone)')
    bad = 0
    off = 0
    t1 = time.time()
    for i in range(nchunks):
        want = min(chunk, size - off)
        mib = (want + (1 << 20) - 1) >> 20
        sh(f'dd if={args.device} of={REMOTE_RD} bs=1M skip={off >> 20} '
           f'count={mib} 2>/dev/null')
        remote_md5 = sh(f'md5sum {REMOTE_RD} 2>/dev/null').split()[0].strip()
        with open(raw, 'rb') as f:
            f.seek(off)
            with open(tmp, 'wb') as o:
                o.write(f.read(want))
        local_md5 = md5_file(tmp)
        sh(f'rm -f {REMOTE_RD}')
        ok = remote_md5 == local_md5
        bad += 0 if ok else 1
        print(f'  chunk {i:2d} @ {off / 2**30:5.2f} GiB  '
              f'{"OK" if ok else "MISMATCH " + remote_md5 + " != " + local_md5}', flush=True)
        off += want
    os.remove(tmp)
    print(f'verify done in {(time.time() - t1) / 60:.1f} min, {bad} mismatched chunks')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
