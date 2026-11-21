
# -*- coding: utf-8 -*-
import openpyxl, csv
from collections import Counter

A = "C:\\Users\\26922\\Documents\\xwechat_files\\wxid_wjer1f9z7owy22_4184\\msg\\file\\2026-11\\BOM_Board1_PCB1_2026-11-20.xlsx"
B = "C:\\Users\\26922\\Documents\\xwechat_files\\wxid_wjer1f9z7owy22_4184\\msg\\file\\2026-11\\BOM_Board1_PCB1_2026-11-20(1).xlsx"
IB = "C:\\AITOY_NEW\\Second_Generation\\transition-20261119\\hardware-3.1-review\\analysis\\ibom-designators.tsv"

def rows(p):
    wb = openpyxl.load_workbook(p, data_only=True)
    ws = wb.worksheets[0]
    out = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] is None:
            continue
        out.append([("" if v is None else str(v).strip()) for v in r])
    wb.close()
    return out

ra, rb = rows(A), rows(B)
print("A rows:", len(ra), "B rows:", len(rb))

print()
print("== per-row component-field diff (A cols1-3,4,5,6 vs B cols1-3,5,6,7) ==")
diffs = 0
for i in range(max(len(ra), len(rb))):
    if i >= len(ra) or i >= len(rb):
        print("ROW COUNT MISMATCH at data row", i)
        diffs += 1
        continue
    a, b = ra[i], rb[i]
    a_norm = [a[0], a[1], a[2], a[3], a[4], a[5]]
    b_norm = [b[0], b[1], b[2], b[4], b[5], b[6]]
    if a_norm != b_norm:
        print("DIFF sheet-row", i + 2)
        print("   A:", a_norm)
        print("   B:", b_norm)
        diffs += 1
    note = b[3] if len(b) > 3 else ""
    if note:
        print("NOTE sheet-row", i + 2, "| ID", b[0], "|", b[1], "|", b[2], "| NOTE:", note)
print("component-field diffs:", diffs)

des_a = []
for r in ra:
    for d in r[1].split(","):
        d = d.strip()
        if d:
            des_a.append(d)
print()
print("A designator count:", len(des_a), "unique:", len(set(des_a)))
print("A quantity sum:", sum(int(float(r[5])) for r in ra if r[5]))

ib = []
with open(IB, encoding="utf-8") as f:
    rd = csv.reader(f, delimiter="\t")
    next(rd)
    for row in rd:
        if row:
            ib.append(row[0])
print("IB designator count:", len(ib), "unique:", len(set(ib)))
print("In BOM not in IB:", sorted(set(des_a) - set(ib)))
print("In IB not in BOM:", sorted(set(ib) - set(des_a)))
print("dup in BOM:", [d for d in set(des_a) if des_a.count(d) > 1])
print("BOM by prefix:", dict(Counter("".join(c for c in d if c.isalpha()) for d in des_a)))

print()
for probe in ["R37","R11","R10","C14","U6","U15","CARD1","D1","LED3","R12","SW1","SW3","SW4","SW2","U8","U9","U10","U11","MIC1","H2","U1"]:
    print(("HAS     " if probe in des_a else "ABSENT  ") + probe, "| in iBOM:", ("yes" if probe in ib else "no"))
