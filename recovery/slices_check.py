import hashlib, os, sys, struct

RAW = r"C:\Users\blaze\work\j7velte\ios-root.raw"
GZ = r"C:\Users\blaze\work\j7velte\zipbuild\ios-root.img.gz"
MIB = 1 << 20
GIB = 1 << 30
S1_RAW = 7680 * MIB      # 8,053,063,680 (7.5 GiB)
S1_GZ = 1_583_943_713 + 1_472_015_731 + 1_377_691_866 + 660_313_091  # members 1-3 = 5,093,964,401? check
# Wait member order: part0 has raw 0..2.5GiB compressed 660313091; part1 1583943713; part2 1472015731; part3 1377691866
S1_GZ = 660_313_091 + 1_583_943_713 + 1_472_015_731  # members 0,1,2 = raw 0..7.5GiB
print("S1_GZ", S1_GZ)
TOT_RAW = 21474836480
TOT_GZ = 5812213990
S2_RAW = TOT_RAW - S1_RAW
S2_GZ = TOT_GZ - S1_GZ
print("S1_RAW", S1_RAW, "S2_RAW", S2_RAW, "S2_GZ", S2_GZ)
assert S1_GZ == 3_716_272_535, S1_GZ
assert S2_GZ == 2_095_941_455

def sha_range(path, off, size):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(off)
        rem = size
        while rem > 0:
            b = f.read(min(8 << 20, rem))
            if not b: raise RuntimeError("short read")
            h.update(b); rem -= len(b)
    return h.hexdigest()

# compute both raw slice hashes in one read of the file
h1 = hashlib.sha256(); h2 = hashlib.sha256()
with open(RAW, "rb") as f:
    rem = S1_RAW
    while rem > 0:
        b = f.read(min(8 << 20, rem)); h1.update(b); rem -= len(b)
    rem = S2_RAW
    while rem > 0:
        b = f.read(min(8 << 20, rem)); h2.update(b); rem -= len(b)
    assert f.read(1) == b""
sha1 = h1.hexdigest(); sha2 = h2.hexdigest()
print("SLICE1_RAW_SHA256=" + sha1)
print("SLICE2_RAW_SHA256=" + sha2)
# gz chunk hashes for zip entries
gz1 = sha_range(GZ, 0, S1_GZ)
gz2 = sha_range(GZ, S1_GZ, S2_GZ)
print("SLICE1_GZ_SHA256=" + gz1)
print("SLICE2_GZ_SHA256=" + gz2)
# verify gz1/gz2 decompress to raw shas using separate gzip streams
import gzip, io
class SF(io.RawIOBase):
    def __init__(self, path, off, size):
        self.f = open(path, "rb"); self.f.seek(off); self.rem = size
    def readable(self): return True
    def read(self, n=-1):
        if self.rem <= 0: return b""
        if n is None or n < 0 or n > self.rem: n = min(self.rem, 8 << 20)
        b = self.f.read(n); self.rem -= len(b); return b
    def close(self):
        try: self.f.close()
        finally: super().close()

def dec_sha(off, size):
    sf = SF(GZ, off, size)
    with gzip.GzipFile(fileobj=sf, mode="rb") as g:
        h = hashlib.sha256(); total = 0
        while True:
            b = g.read(4 << 20)
            if not b: break
            h.update(b); total += len(b)
    sf.close()
    return h.hexdigest(), total

d1, n1 = dec_sha(0, S1_GZ)
d2, n2 = dec_sha(S1_GZ, S2_GZ)
print("S1 gz decoded", n1, d1, "match", d1 == sha1 and n1 == S1_RAW)
print("S2 gz decoded", n2, d2, "match", d2 == sha2 and n2 == S2_RAW)
assert d1 == sha1 and n1 == S1_RAW and d2 == sha2 and n2 == S2_RAW
open(r"C:\Users\blaze\work\j7velte\zipbuild\slices-info.txt", "w").write(
    "S1_RAW_OFF=0\nS1_RAW_SIZE=%d\nS1_GZ_OFF=0\nS1_GZ_SIZE=%d\nS1_RAW_SHA256=%s\nS1_GZ_SHA256=%s\n"
    "S2_RAW_OFF=%d\nS2_RAW_SIZE=%d\nS2_GZ_OFF=%d\nS2_GZ_SIZE=%d\nS2_RAW_SHA256=%s\nS2_GZ_SHA256=%s\n" % (
        S1_RAW, S1_GZ, sha1, gz1, S1_RAW, S2_RAW, S1_GZ, S2_GZ, sha2, gz2))
print("SLICES VERIFIED")
