
import openpyxl, sys, json, os
files = {
 "A": r"C:\Users\26922\Documents\xwechat_files\wxid_wjer1f9z7owy22_4184\msg\file\2026-11\BOM_Board1_PCB1_2026-11-20.xlsx",
 "B": r"C:\Users\26922\Documents\xwechat_files\wxid_wjer1f9z7owy22_4184\msg\file\2026-11\BOM_Board1_PCB1_2026-11-20(1).xlsx",
}
for tag, p in files.items():
    wb = openpyxl.load_workbook(p, data_only=True)
    print("="*100)
    print("FILE", tag, os.path.basename(p), "sheets=", wb.sheetnames)
    for ws in wb.worksheets:
        print("-"*90)
        print("SHEET", repr(ws.title), "dims", ws.dimensions, "max_row", ws.max_row, "max_col", ws.max_column)
        n = 0
        for row in ws.iter_rows(values_only=True):
            n += 1
            vals = ["" if v is None else str(v).strip() for v in row]
            while vals and vals[-1] == "":
                vals.pop()
            if not vals:
                continue
            print("R%03d|" % n + " | ".join(vals))
            if n > 400:
                print("...TRUNC...")
                break
    wb.close()
