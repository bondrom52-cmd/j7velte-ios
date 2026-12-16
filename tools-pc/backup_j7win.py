#!/usr/bin/env python3
"""Byte-for-byte backup of the 21 GiB J7WIN area to the PC, in chunks.

`adb exec-out dd` on this phone/adb combination runs at ~1 MB/s, while
`adb pull` does 27 MB/s, so each chunk is dd'ed to /sdcard (1.9 GiB free),
pulled, checked against the phone's own md5sum, and appended locally.

  backup_j7win.py [--device /dev/block/by-name/J7WIN] [--out backup/j7win.raw]
                  [--chunk-mib 1280] [--size 22523395072]
"""
import argparse
import hashlib
import os
import subprocess
import sys
import time

REMOTE = '/sdcard/a5chunk.bin'


def adb(*args, check=True, **kw):
    return subprocess.run(['adb', *args], check=check, **kw)


def sh(cmd):
    return adb('shell', cmd, capture_output=True, text=True).stdout


def md5_local(path, limit=None):
    h = hashlib.md5()
    left = limit
    with open(path, 'rb') as f:
        while True:
            n = 1 << 20 if left is None else min(1 << 20, left)
            b = f.read(n)
            if not b:
                break
            h.update(b)
            if left is not None:
                left -= len(b)
                if left <= 0:
                    break
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--device', default='/dev/block/by-name/J7WIN')
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  'backup', 'j7win.raw'))
    ap.add_argument('--chunk-mib', type=int, default=1280)
    ap.add_argument('--size', type=int, default=22523395072)
    args = ap.parse_args()

    size = args.size
    chunk = args.chunk_mib << 20
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    if os.path.exists(args.out) and os.path.getsize(args.out) == size:
        print('already complete:', args.out, size)
        return 0

    df = sh('df -k /sdcard').strip()
    if df:
        print('phone /sdcard:', df.splitlines()[-1].strip())

    have = 0
    t0 = time.time()
    with open(args.out, 'wb') as out:
        skip = 0
        while have < size:
            # the last chunk may be a partial MiB block: dd returns short at EOF
            want = min(chunk, size - have)
            mib = (want + (1 << 20) - 1) >> 20
            t = time.time()
            sh(f'dd if={args.device} of={REMOTE} bs=1M skip={skip} count={mib} 2>/dev/null')
            remote_md5 = sh(f'md5sum {REMOTE} 2>/dev/null').split()[0].strip()
            adb('pull', REMOTE, args.out + '.part', capture_output=True, check=True)
            sh(f'rm -f {REMOTE}')
            local_md5 = md5_local(args.out + '.part')
            if local_md5 != remote_md5:
                print(f'chunk {skip} MiB: md5 mismatch phone {remote_md5} pc {local_md5}')
                return 1
            got = os.path.getsize(args.out + '.part')
            # The block device exposes a few bytes more than the GPT area
            # declares (dd then returns +512), so accept a longer last chunk and
            # keep only the bytes that belong to the partition.
            if got < want or (got > want and have + want != size):
                print(f'chunk {skip} MiB: size {got} != {want}')
                return 1
            with open(args.out + '.part', 'rb') as part:
                out.write(part.read(want))
            os.remove(args.out + '.part')
            have += want
            skip += mib
            rate = have / (time.time() - t0) / 2 ** 20
            print(f'  {have / 2**30:5.2f} / {size / 2**30:.2f} GiB  '
                  f'({rate:.1f} MiB/s, chunk {time.time() - t:.0f}s)', flush=True)

    h = hashlib.sha256()
    with open(args.out, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    with open(args.out + '.sha256', 'w', encoding='ascii', newline='\n') as f:
        f.write(f'{h.hexdigest()}  j7win.raw\n')
    print('backup OK', args.out, os.path.getsize(args.out), 'bytes')
    print('sha256', h.hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main())
