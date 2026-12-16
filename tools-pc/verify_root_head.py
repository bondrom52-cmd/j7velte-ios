#!/usr/bin/env python3
"""Compare the first MiB-range of the written iOS root against the local stream.

  verify_root_head.py PARTSDIR DUMP [MB]

DUMP is a dump pulled from the phone's root area (raw, from the start). The
local side is the same concatenated-gzip stream write_root.py sends.
"""
import gzip
import glob
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from write_root import PartsReader  # noqa: E402


def main():
    partsdir, dump = sys.argv[1], sys.argv[2]
    span = int(sys.argv[3]) * (1 << 20) if len(sys.argv) > 3 else 8 << 20
    parts = sorted(glob.glob(os.path.join(partsdir, '*.part*')))
    if not parts:
        sys.exit('no .part files in ' + partsdir)
    gz = gzip.GzipFile(fileobj=PartsReader(parts), mode='rb')
    local = gz.read(span)
    remote = open(dump, 'rb').read(span)
    a, b = hashlib.sha256(local).hexdigest(), hashlib.sha256(remote).hexdigest()
    print(f'local  {a}')
    print(f'phone  {b}')
    print(f'{span >> 20} MiB: ' + ('MATCH' if a == b else 'MISMATCH'))
    return 0 if a == b else 1


if __name__ == '__main__':
    sys.exit(main())
