
# -*- coding: utf-8 -*-
import csv, io
from collections import Counter
IB = "C:\\AITOY_NEW\\Second_Generation\\transition-20261119\\hardware-3.1-review\\analysis\\ibom-designators.tsv"
rows = []
with open(IB, encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t"):
        rows.append(r)
out = []
out.append("%-7s %-6s %-22s %-10s %-28s %s" % ("Des","Side","Value","LCSC","MfrPart","LC_Model"))
for r in rows:
    out.append("%-7s %-6s %-22s %-10s %-28s %s" % (r["Des"], r["Side"], r["Value"], r["LCSC"], r["MfrPart"], r["LC_Model"][:60]))
out.append("")
lc = Counter(r["LCSC"] for r in rows)
out.append("LCSC codes with >1 designator: " + str({k:v for k,v in lc.items() if v>1}))
out.append("unique LCSC: " + str(len(lc)))
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\ibom_full.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("rows", len(rows))
