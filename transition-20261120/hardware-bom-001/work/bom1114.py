
# -*- coding: utf-8 -*-
import openpyxl, io
P = "C:\\AITOY_NEW\\Second_Generation\\hardware-review\\20261114-followup\\BOM_Board1_PCB1_2026-11-14.xlsx"
wb = openpyxl.load_workbook(P, data_only=True)
out = []
out.append("sheets: " + str(wb.sheetnames))
for ws in wb.worksheets:
    out.append("SHEET " + ws.title + " dims=" + str(ws.dimensions) + " rows=" + str(ws.max_row) + " cols=" + str(ws.max_column))
    for i, row in enumerate(ws.iter_rows(values_only=True), 1):
        vals = ["" if v is None else str(v).strip() for v in row]
        while vals and vals[-1] == "":
            vals.pop()
        if not vals:
            continue
        out.append("R%03d| %s" % (i, " | ".join(vals)))
        if i > 80:
            out.append("...TRUNC...")
            break
    break
wb.close()
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\bom1114.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("lines", len(out))
