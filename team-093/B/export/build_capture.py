"""093 B: build a host DLL that runs the real 092 encoder and exposes the raw logits.

Only a copy of 092 engine.c is patched, inside 093/B. The 092 tree is read-only.
"""
import os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
ROOT = D0.parents[3]
FW = D0 / "092/board/fw/main"
BOARD = D0 / "092/board"
VC = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
OUT = B / "build/capture"
OUT.mkdir(parents=True, exist_ok=True)

src = (FW / "engine.c").read_text(encoding="utf-8")
assert src.count("out->frames=nf;") == 1
assert src.count("int infer83(") == 1
hook = "static float saved93[152*1025];\nstatic int saved93_frames;\n"
hook += "__declspec(dllexport) float *last93(void){return saved93;}\n"
hook += "__declspec(dllexport) int last93frames(void){return saved93_frames;}\n"
src = src.replace("int greedy83(const tasr_nemo_t*,const float*,int,char*,int);",
                  "int greedy83(const tasr_nemo_t*,const float*,int,char*,int);\n" + hook)
src = src.replace("out->frames=nf;",
                  "out->frames=nf;\n    if(nf>152)return -6;\n"
                  "    memcpy(saved93,logits,nf*1025*sizeof(float));saved93_frames=nf;")
(HERE / "engine_capture.c").write_text(src, encoding="utf-8")

units = ["engine_capture.c", "host.c", "tinyasr.c", "kernels.c", "tinyasr_lm.c",
         "tasr_nemo.c", "tasr_seg.c", "front_port.c"]
names = []
for u in units:
    w = OUT / ("wrap_" + u)
    w.write_text('#include "win_host_compat.h"\n#include "%s"\n' % u, encoding="ascii")
    names.append(w.name)
cxx = [FW / "rt84.cpp", FW / "rank92.cpp"]

def rel(p):
    return os.path.relpath(str(p), str(OUT)).replace("/", "\\")
inc = " ".join('/I"%s"' % rel(p) for p in (D0 / "083/scores", FW, BOARD, HERE, ROOT / "source-led"))
cfiles = " ".join('"%s"' % n for n in names)
cxxfiles = " ".join('"%s"' % rel(p) for p in cxx)
lines = [
    "@echo off", "setlocal",
    'call "%s" >nul' % VC,
    "if errorlevel 1 exit /b 1",
    'set "TEMP=%CD%"', 'set "TMP=%CD%"',
    "cl /nologo /O2 /c /std:c11 /fp:strict /Drestrict=__restrict /D_CRT_SECURE_NO_WARNINGS %s %s"
    % (inc, cfiles),
    "if errorlevel 1 exit /b 1",
    "cl /nologo /O2 /c /std:c++17 /EHsc /fp:strict %s %s" % (inc, cxxfiles),
    "if errorlevel 1 exit /b 1",
    "cl /nologo /O2 /fp:strict /LD /Fe:capture.dll %s %s *.obj" % (inc, cfiles),
]
(OUT / "build.cmd").write_text("\n".join(lines) + "\n", encoding="ascii")
r = subprocess.run(["cmd", "/c", "build.cmd"], cwd=str(OUT), capture_output=True)
print("exit", r.returncode)
print((r.stdout + r.stderr).decode("gbk", "replace").strip()[-1500:])
sys.exit(r.returncode)