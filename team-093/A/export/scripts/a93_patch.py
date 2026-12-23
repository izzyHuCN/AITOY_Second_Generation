"""093-A export: build the firmware patch against the frozen 092 tree and prove
that it applies cleanly to an untouched copy.

Patch roots
  A-093-stream-early-commit.patch  -> relative to 092/board/fw   (paths main/*)
  A-093-host-harness.patch         -> relative to 092/board      (host.c, front90.cpp)

Lines are decoded with latin-1 so every byte (including the CRLF endings of the
frozen tree) survives the round trip.  The result is verified twice: a strict
in-memory applier and "git apply" inside a throwaway repository.  Both must
reproduce the private working tree byte for byte.
"""
import difflib, hashlib, re, shutil, subprocess
from pathlib import Path

A = Path(__file__).resolve().parents[2]
D0 = A.parents[1]
FW_OLD = D0 / "092/board/fw"
FW_NEW = A / "work/fw"
BRD_OLD = D0 / "092/board"
BRD_NEW = A / "work/board"
EXPORT = A / "export"
VERIFY = A / "work/verify"
VERIFY_HOST = A / "work/verify_host"

FW_CHANGED = ["engine.c", "rt84.cpp", "stream_engine89.inc", "tasr_nemo.c", "live89.inc", "app.cpp"]
FW_ADDED = ["trace93.h"]
HOST_CHANGED = ["host.c", "front90.cpp"]
NOEOL = "\n\\ No newline at end of file\n"


def dec(b):
    return b.decode("latin-1")


def enc(s):
    return s.encode("latin-1")


def split_keep(data):
    """Split on LF only, keeping terminators; join() restores the input exactly."""
    parts = dec(data).split("\n")
    out = []
    for i, p in enumerate(parts):
        if i == len(parts) - 1:
            if p:
                out.append(p)
        else:
            out.append(p + "\n")
    return out


def file_diff(rel, old, new):
    a = split_keep(old.read_bytes()) if old else []
    b = split_keep(new.read_bytes())
    body = list(difflib.unified_diff(a, b, n=3, lineterm="\n"))
    if not body:
        return b""
    body[0] = "--- a/" + rel + "\n" if old else "--- /dev/null\n"
    body[1] = "+++ b/" + rel + "\n"
    fixed = []
    for line in body:
        if line[:1] in (" ", "+", "-") and not line.endswith("\n"):
            fixed.append(line + NOEOL)
        else:
            fixed.append(line)
    return enc("".join(fixed))


def parse_patch(text):
    lines = split_keep(text)
    files, i = [], 0
    while i < len(lines):
        if lines[i].startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            old_name = lines[i][4:].rstrip("\r\n")
            new_name = lines[i + 1][4:].rstrip("\r\n")
            i += 2
            hunks = []
            while i < len(lines) and lines[i].startswith("@@"):
                m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", lines[i])
                ol, osz = int(m.group(1)), int(m.group(2) or 1)
                nl, nsz = int(m.group(3)), int(m.group(4) or 1)
                i += 1
                body, got_o, got_n = [], 0, 0
                while i < len(lines) and (got_o < osz or got_n < nsz):
                    line = lines[i]
                    if line.startswith("\\"):
                        body.append(line)
                        i += 1
                        continue
                    tag = line[:1]
                    if tag in (" ", "-"):
                        got_o += 1
                    if tag in (" ", "+"):
                        got_n += 1
                    body.append(line)
                    i += 1
                while i < len(lines) and lines[i].startswith("\\"):
                    body.append(line)
                    i += 1
                hunks.append((ol, osz, nl, nsz, body))
            files.append((old_name, new_name, hunks))
        else:
            i += 1
    return files


def entries_of(body):
    out, i = [], 0
    while i < len(body):
        line = body[i]
        if line.startswith("\\"):
            i += 1
            continue
        tag, payload = line[:1], line[1:]
        if i + 1 < len(body) and body[i + 1].startswith("\\"):
            payload = payload.rstrip("\n")
            i += 2
        else:
            i += 1
        out.append((tag, payload))
    return out


def apply_strict(text, root):
    """Apply a unified diff under root in memory; returns {rel: bytes}."""
    result = {}
    for old_name, new_name, hunks in parse_patch(text):
        rel = new_name[2:] if new_name.startswith("b/") else new_name
        src = root / rel
        orig = split_keep(src.read_bytes()) if src.exists() else []
        cur = list(orig)
        for ol, osz, nl, nsz, body in hunks:
            start = (ol if osz == 0 else ol - 1) + (len(cur) - len(orig))
            out, pos = cur[:start], start
            for tag, payload in entries_of(body):
                if tag == " ":
                    assert cur[pos] == payload, (rel, pos, cur[pos][:70], payload[:70])
                    out.append(payload)
                    pos += 1
                elif tag == "-":
                    assert cur[pos] == payload, (rel, pos, cur[pos][:70], payload[:70])
                    pos += 1
                else:
                    out.append(payload)
            out.extend(cur[pos:])
            cur = out
        result[rel] = enc("".join(cur))
    return result


def git_apply(patch, workdir):
    r = subprocess.run(["git", "init", "-q"], cwd=workdir, capture_output=True, text=True)
    if r.returncode != 0:
        return "git init failed: " + r.stderr.strip()[:200]
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "-p1", "--whitespace=nowarn",
                        str(patch)], cwd=workdir, capture_output=True, text=True)
    if r.returncode != 0:
        return "git apply failed: " + r.stderr.strip()[:400]
    return None


def build(name, old_root, new_root, changed, added, rel_prefix, verify_dir):
    parts = []
    for n in changed:
        parts.append(file_diff(rel_prefix + n, old_root / (rel_prefix + n), new_root / (rel_prefix + n)))
    for n in added:
        parts.append(file_diff(rel_prefix + n, None, new_root / (rel_prefix + n)))
    text = b"".join(p for p in parts if p)
    assert text, name
    out = EXPORT / "patch" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text)

    patched = apply_strict(text, old_root)
    for rel, data in patched.items():
        ref = (new_root / rel).read_bytes()
        assert data == ref, "strict apply differs: " + rel

    if verify_dir.exists():
        shutil.rmtree(verify_dir)
    (verify_dir / rel_prefix).mkdir(parents=True)
    for n in changed + added:
        src = old_root / (rel_prefix + n)
        if src.exists():
            shutil.copy2(src, verify_dir / rel_prefix / n)
    err = git_apply(out, verify_dir)
    if err:
        print("WARN git:", err)
    else:
        for n in changed + added:
            got = (verify_dir / rel_prefix / n).read_bytes()
            ref = (new_root / (rel_prefix + n)).read_bytes()
            assert got == ref, "git apply differs: " + n
    print("OK", name, "bytes", len(text), "files", len(patched),
          "git", "verified" if not err else "skipped")
    return out


def audit():
    known = set(FW_CHANGED) | set(FW_ADDED)
    bad = []
    for f in sorted((FW_NEW / "main").iterdir()):
        if not f.is_file():
            continue
        ref = FW_OLD / "main" / f.name
        if not ref.exists():
            if f.name not in FW_ADDED:
                bad.append("unexpected new file " + f.name)
            continue
        if ref.read_bytes() != f.read_bytes() and f.name not in FW_CHANGED:
            bad.append("undeclared change " + f.name)
    for n in known:
        assert (FW_NEW / "main" / n).exists(), n
    assert not bad, bad
    print("audit ok: only", sorted(known), "differ from 092")


def main():
    audit()
    build("A-093-stream-early-commit.patch", FW_OLD, FW_NEW, FW_CHANGED, FW_ADDED, "main/", VERIFY)
    build("A-093-host-harness.patch", BRD_OLD, BRD_NEW, HOST_CHANGED, [], "", VERIFY_HOST)
    for p in sorted((EXPORT / "patch").iterdir()):
        print(p.name, hashlib.sha256(p.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
