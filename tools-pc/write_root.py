#!/usr/bin/env python3
"""Stream the gzipped ios-root image from the PC into the phone's userdata.

The image is 20 GiB and the phone has nowhere to stage a 20 GiB file (the real
partition IS the target), so this never materialises it: the split gzip parts
are concatenated, decompressed and piped straight into `adb shell dd`.

  write_root.py PARTSDIR DEVICE [--dry-run]

DEVICE is the block node the image goes on, e.g. /dev/block/mmcblk0p25.
--dry-run decompresses the first megabytes only, checks the HFSX signature and
prints the stream size, without touching the phone.
"""
import argparse
import glob
import gzip
import hashlib
import os
import subprocess
import sys

BLOCK = 1 << 20          # adb's shell stdin is happiest with ~1 MiB writes
PROGRESS = 256 << 20


class PartsReader:
    """Sequential reader over concat(part000, part001, ...)."""

    def __init__(self, paths):
        self.paths = paths
        self.idx = 0
        self.fp = None

    def _open_next(self):
        if self.fp:
            self.fp.close()
        while self.idx < len(self.paths):
            p = self.paths[self.idx]
            self.idx += 1
            if os.path.getsize(p):
                self.fp = open(p, 'rb')
                return True
        self.fp = None
        return False

    def read(self, n=-1):
        out = bytearray()
        while n < 0 or len(out) < n:
            if self.fp is None and not self._open_next():
                break
            chunk = self.fp.read(-1 if n < 0 else n - len(out))
            if not chunk:
                self.fp.close()
                self.fp = None
                continue
            out += chunk
        return bytes(out)


def adb(*args, **kw):
    return subprocess.run(['adb', *args], **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('partsdir')
    ap.add_argument('device')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--expected-size', type=int, default=20 * (1 << 30))
    args = ap.parse_args()

    parts = sorted(glob.glob(os.path.join(args.partsdir, '*.part*')))
    if not parts:
        sys.exit('no .part files in ' + args.partsdir)
    print(f'{len(parts)} parts, {sum(os.path.getsize(p) for p in parts)/2**30:.2f} GiB compressed')

    src = PartsReader(parts)
    gz = gzip.GzipFile(fileobj=src, mode='rb')

    if args.dry_run:
        head = gz.read(1 << 20)
        magic = head[1024:1026]
        print(f'first MiB: {len(head)} bytes, signature at 1024 = {magic!r}')
        if magic not in (b'HX', b'H+'):
            sys.exit('not an HFS+ volume image')
        total = len(head)
        while True:
            chunk = gz.read(BLOCK)
            if not chunk:
                break
            total += len(chunk)
        print(f'stream size {total} bytes ({total/2**30:.2f} GiB)')
        if total != args.expected_size:
            print(f'warning: expected {args.expected_size}', file=sys.stderr)
        return

    state = adb('get-state', capture_output=True, text=True).stdout.strip()
    if state != 'recovery':
        sys.exit(f'adb state is {state!r}, need recovery')

    dd = subprocess.Popen(['adb', 'shell', 'dd', f'of={args.device}', f'bs={BLOCK}'],
                          stdin=subprocess.PIPE)
    h = hashlib.sha256()
    total = 0
    next_report = PROGRESS
    try:
        while True:
            chunk = gz.read(BLOCK)
            if not chunk:
                break
            dd.stdin.write(chunk)
            h.update(chunk)
            total += len(chunk)
            if total > args.expected_size:
                raise SystemExit(f'stream longer than {args.expected_size} bytes, aborting')
            if total >= next_report:
                print(f'  {total/2**30:.2f} GiB written', flush=True)
                next_report += PROGRESS
        dd.stdin.close()
    finally:
        rc = dd.wait()
    if rc != 0:
        sys.exit(f'dd exited {rc}')

    adb('shell', 'sync')
    print(f'wrote {total} bytes to {args.device}; stream sha256 {h.hexdigest()}')
    print('now read back the first 8 MiB and compare against the local stream')


if __name__ == '__main__':
    main()
