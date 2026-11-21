
# -*- coding: utf-8 -*-
import csv, io
from collections import Counter
IB = "C:\\AITOY_NEW\\Second_Generation\\transition-20261119\\hardware-3.1-review\\analysis\\ibom-designators.tsv"
rows = []
with open(IB, encoding="utf-8") as f:
    rd = csv.DictReader(f, delimiter="\t")
    for r in rd:
        rows.append(r)
out = []
out.append("cols: " + str(list(rows[0].keys())))
out.append("class dist: " + str(Counter(r["Class"] for r in rows)))
out.append("side dist: " + str(Counter(r["Side"] for r in rows)))
out.append("")
want = ["U1","U2","U3","U4","U5","U6","U8","U9","U10","U11","U12","U15","U16","H2","MIC1","CARD1","LED1","LED2","LED3","USB1","SW1","SW3","Q3","D5","NTC1"]
for w in want:
    for r in rows:
        if r["Des"] == w:
            out.append("%-6s side=%-6s value=%-22s lcsc=%-11s mfr=%-26s pins=%-3s fp=%s" % (
                r["Des"], r["Side"], r["Value"], r["LCSC"], r["MfrPart"], r["Pins"], r["Footprint"]))
            break
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\ibom_key.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print(len(out))
