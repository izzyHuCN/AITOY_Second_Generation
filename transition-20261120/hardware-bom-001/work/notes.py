
# -*- coding: utf-8 -*-
import openpyxl, io
B = "C:\\Users\\26922\\Documents\\xwechat_files\\wxid_wjer1f9z7owy22_4184\\msg\\file\\2026-11\\BOM_Board1_PCB1_2026-11-20(1).xlsx"
A = "C:\\Users\\26922\\Documents\\xwechat_files\\wxid_wjer1f9z7owy22_4184\\msg\\file\\2026-11\\BOM_Board1_PCB1_2026-11-20.xlsx"
out = []
for tag, p in (("A", A), ("B", B)):
    wb = openpyxl.load_workbook(p)
    ws = wb.worksheets[0]
    out.append("### FILE " + tag + " sheet=" + ws.title + " dims=" + str(ws.dimensions))
    out.append("merged: " + str(ws.merged_cells.ranges))
    # hidden rows/cols
    hr = [k for k, v in ws.row_dimensions.items() if v.hidden]
    hc = [k for k, v in ws.column_dimensions.items() if v.hidden]
    out.append("hidden rows: " + str(hr) + " hidden cols: " + str(hc))
    out.append("freeze: " + str(ws.freeze_panes) + " autofilter: " + str(ws.auto_filter.ref if ws.auto_filter else None))
    if tag == "B":
        for row in ws.iter_rows(min_row=2):
            note = row[3].value
            if note:
                out.append("NOTE  ID=" + str(row[0].value) + "  DES=" + str(row[1].value) + "  NAME=" + str(row[2].value) + "  =>  " + str(note))
    wb.close()
with io.open(r"C:\AITOY_NEW\Second_Generation\transition-20261120\hardware-bom-001\work\notes_b.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("written", len(out), "lines")
