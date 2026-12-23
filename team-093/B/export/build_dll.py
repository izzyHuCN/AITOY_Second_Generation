"""093 B: build the host retrieval DLLs. Board build flags are the default ones."""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
VC = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
VARIANTS = {
    "7000": dict(bank="bank7000.h"),
    "5000p": dict(bank="bank5000.h"),
    "5000f": dict(bank="bank5000frozen.h"),
    # Same source, chunked sweep, used only to measure what chunking costs.
    "7000c": dict(bank="bank7000.h", chunk=5000),
}
for tag, cfg in VARIANTS.items():
    out = B / "build" / tag
    out.mkdir(parents=True, exist_ok=True)
    head = '#define RANK93_BANK "%s"\n' % cfg["bank"]
    if cfg.get("chunk"):
        head += "#define RANK93_CHUNK %d\n" % cfg["chunk"]
    (out / "rank93_variant.cpp").write_text(head + '#include "rank93.cpp"\n', encoding="ascii")
    def rel(p):
        return os.path.relpath(str(p), str(out)).replace("/", "\\")
    inc = " ".join('/I"%s"' % rel(p) for p in (D0 / "083/scores", D0 / "092/board/fw/main", HERE))
    lines = [
        "@echo off", "setlocal",
        'call "%s" >nul' % VC,
        "if errorlevel 1 exit /b 1",
        'set "TEMP=%CD%"', 'set "TMP=%CD%"',
        "cl /nologo /O2 /std:c++17 /EHsc /fp:strict %s /LD /Fe:rank93.dll rank93_variant.cpp \"%s\""
        % (inc, rel(HERE / "shim.c")),
    ]
    (out / "build.cmd").write_text("\n".join(lines) + "\n", encoding="ascii")
    r = subprocess.run(["cmd", "/c", "build.cmd"], cwd=str(out), capture_output=True)
    log = (r.stdout + r.stderr).decode("gbk", "replace").strip()[-400:]
    print(tag, "exit", r.returncode, log, flush=True)
    if r.returncode:
        sys.exit(1)
print("built", sorted(VARIANTS))