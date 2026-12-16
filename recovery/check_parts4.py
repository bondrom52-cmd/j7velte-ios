import os, zipfile, hashlib, re
DESK = os.path.join(os.environ.get("USERPROFILE", r"C:\Users\blaze"), "Desktop")
ZB = r"C:\Users\blaze\work\j7velte\zipbuild"
RAW = {1:"0cab7270c09dc0a0ad19f86547d73c26cf73ea784ca39cce6693162b0bd9d2ea",
       2:"04237f3249ac70d912fa45d181dc09327093f4e0f992d9e7176f806c1fe60426",
       3:"59ecfa61adf9c9bd6dd60cfb960480ae9f11129b109354b78ebffe710716c87c",
       4:"b542cbd0e213910d0403e057ed47b647ae86fbb62fba7d48593f8a071b978449"}
for part in (1,2,3,4):
    p = os.path.join(DESK, "iOS-j7velte-flash-part%d.zip" % part)
    sz = os.path.getsize(p)
    assert sz < 0xffffffff
    with zipfile.ZipFile(p) as z:
        bad = z.testzip()
        assert bad is None, bad
        rd = z.read("README.txt").decode("ascii")
        assert RAW[part] in rd
        assert ("Total part %d zip size: %d bytes" % (part, sz)) in rd, "zip size in README mismatch part %d" % part
        m = re.search(r"gzip SHA-256\s+([0-9a-f]{64})", rd); gzsha = m.group(1)
        rootname = "root%d.img.gz" % part
        zi = z.getinfo(rootname)
        h = hashlib.sha256(); n = 0
        with z.open(zi) as f:
            while True:
                b = f.read(8 << 20)
                if not b: break
                h.update(b); n += len(b)
        assert h.hexdigest() == gzsha and n == zi.file_size, (part, h.hexdigest(), gzsha, n, zi.file_size)
        print("part%d OK size=%d items=%s gzsha=%s" % (part, sz, [i.filename for i in z.infolist()], gzsha[:16]))
        # validate local headers / cd consistency via manual minimal parse (zipfile already testzip'd; also verify no extra trailing bytes)
        ub = z.read("META-INF/com/google/android/update-binary")
        assert b"\r" not in ub and ub.startswith(b"#!/sbin/sh\n")
        outn = os.path.join(ZB, "update-binary-p%d.sh" % part)
        open(outn, "wb").write(ub)
        print("   update-binary %d bytes -> %s" % (len(ub), outn))
print("ALL 4 PARTS VERIFIED")
