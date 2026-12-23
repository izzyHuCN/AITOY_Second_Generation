"""093-A export assembly: copy the verified results and the runnable scripts into
A/export and check every copy byte for byte."""
import hashlib, shutil
from pathlib import Path

A = Path(__file__).resolve().parents[2]
BUILD = A / "work/build"
SCRIPTS = A / "work/scripts"
EXPORT = A / "export"

DATA = ["trace.csv", "tests.json", "bounds_real.json", "base_check.json", "trace_check.json",
        "board_timeline.csv", "board_timeline.json", "board_projection.csv", "board_projection.json"]
CODE = ["a93.py", "a93_tests.py", "a93_bounds.py", "a93_board.py", "a93_final.py",
        "a93_check_trace.py", "a93_patch.py", "a93_export.py", "build93.cmd"]
PATCHES = ["A-093-stream-early-commit.patch", "A-093-host-harness.patch"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    (EXPORT / "scripts").mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name in DATA:
        s, d = BUILD / name, EXPORT / name
        shutil.copy2(s, d)
        assert sha(s) == sha(d), name
        manifest[d.relative_to(A).as_posix()] = (d.stat().st_size, sha(d))
    for name in CODE:
        s, d = SCRIPTS / name, EXPORT / "scripts" / name
        shutil.copy2(s, d)
        assert sha(s) == sha(d), name
        manifest[d.relative_to(A).as_posix()] = (d.stat().st_size, sha(d))
    for name in PATCHES:
        p = EXPORT / "patch" / name
        assert p.is_file() and p.stat().st_size > 0, name
        manifest[p.relative_to(A).as_posix()] = (p.stat().st_size, sha(p))
    for extra in sorted(EXPORT.iterdir()):
        if extra.is_file() and extra.suffix == ".md":
            manifest[extra.relative_to(A).as_posix()] = (extra.stat().st_size, sha(extra))
    for rel, (size, digest) in sorted(manifest.items()):
        print("%-46s %8d %s" % (rel, size, digest[:16]))
    print("export files:", len(manifest))


if __name__ == "__main__":
    main()
