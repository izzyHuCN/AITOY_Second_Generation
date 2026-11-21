
# -*- coding: utf-8 -*-
import openpyxl, io, json
A = "C:\\Users\\26922\\Documents\\xwechat_files\\wxid_wjer1f9z7owy22_4184\\msg\\file\\2026-11\\BOM_Board1_PCB1_2026-11-20.xlsx"
wb = openpyxl.load_workbook(A, data_only=True)
ws = wb.worksheets[0]
rows = []
for r in ws.iter_rows(min_row=2, values_only=True):
    if r[0] is None:
        continue
    rows.append([("" if v is None else str(v).strip()) for v in r])
wb.close()

md = []
md.append("| # | 位号 | 规格(Name) | 封装 | LCSC | 数量 |")
md.append("|---|---|---|---|---|---|")
tot = 0
for r in rows:
    q = int(float(r[5]))
    tot += q
    md.append("| %s | %s | %s | %s | %s | %d |" % (r[0], r[1], r[2], r[3], r[4].split(",")[0], q))
md.append("| | **合计 48 料号** | | | **48 个唯一 LCSC** | **%d** |" % tot)
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\tableA.md", "w", encoding="utf-8") as f:
    f.write("\n".join(md))

# quantity table for external connectors
info = {
  "lines": len(rows),
  "qty_total": tot,
  "table_rows": len(md),
}
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\meta.json", "w", encoding="utf-8") as f:
    f.write(json.dumps(info, ensure_ascii=False))
print(json.dumps(info, ensure_ascii=False))
