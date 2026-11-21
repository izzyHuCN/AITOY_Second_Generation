
# -*- coding: utf-8 -*-
import zipfile, io
P = "C:\\Users\\26922\\Desktop\\AI机芯_3.1.epro2"
out = []
try:
    z = zipfile.ZipFile(P)
    for n in z.namelist():
        i = z.getinfo(n)
        out.append("%10d  %s" % (i.file_size, n))
    z.close()
except Exception as e:
    out.append("ERR " + repr(e))
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\epro2_zip.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print(len(out), "entries")
