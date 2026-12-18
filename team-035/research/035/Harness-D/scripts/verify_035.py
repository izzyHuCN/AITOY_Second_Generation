#!/usr/bin/env python3
"""Independent read-only verifier for 035/Harness-D. Only output written: out/VERIFY_035.json."""
import argparse, collections, datetime, hashlib, json, math, re, sys, wave
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
CHECKS = []
def ck(name, cond, detail=None):
    ok = bool(cond)
    CHECKS.append({"name": name, "pass": ok, "detail": None if ok else detail})
    if not ok:
        print("FAIL: " + name + ("" if detail is None else " :: " + str(detail)[:500]))
    return ok

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def jload(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))

def jsonl(rel):
    raw = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in raw if x.strip()]

def manifest(rel):
    text = (ROOT / rel).read_text(encoding="utf-8")
    out = {}
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        if len(line) < 68 or line[64:66] != "  " or any(c not in "0123456789abcdef" for c in line[:64]):
            bad.append(n); continue
        relpath = line[66:]
        if relpath in out: bad.append(n)
        out[relpath] = line[:64]
    return out, bad, text

def main():
    # fixed expected root-level inputs from the task receipt
    expected_hashes = {
        "locked/LOCK_MANIFEST.sha256": "5ae76a665c9efe1e3496d2001f44f5902d47b983539a2ff526eee39027e79d0c",
        "locked/DESIGN_035.json": "8b45281104ca84710a23dcb656fc3c4c50561e1ebf7c7408576ca44223c8d2ce",
        "locked/KEYWORD_RULES_035.json": "dd25d1157bef77b72925983febadc170c9ab5f4555a09b4d84a821936341fa71",
        "locked/AMENDMENT_001_SOURCE_LOCK.json": "7c5f724e6f5d0f2724be04c7f4c21d833012d33144ac62c10ed413bc74dbb41a",
        "data/review_bundle_035.json": "2e2667570d50477424a6df87a6c99548afb5c5426bf27617412c4b562b1bbf94",
        "web/data.js": "a9f70a06a502c703f0be4612863c703a678ebb59a76f20afaa0ae46497fadefa",
    }
    for rel, exp in expected_hashes.items():
        ck("frozen hash " + rel, (ROOT / rel).is_file() and sha(ROOT / rel) == exp, {"exists": (ROOT / rel).is_file()})

    expected_root = {"REPORT.md", "README.md", "REPRO_COMMANDS.md", "READY.json", "DONE.json", "SHA256SUMS", "START_035.cmd", "STOP_035.cmd", "data", "locked", "out", "scripts", "tests", "web"}
    ck("root has only expected files/directories", {p.name for p in ROOT.iterdir()} == expected_root, sorted(p.name for p in ROOT.iterdir()))
    ck("no __pycache__ or .pyc under ROOT", not list(ROOT.rglob("__pycache__")) and not list(ROOT.rglob("*.pyc")))
    ck("no temporary underscore scripts", not [p.name for p in (ROOT / "scripts").iterdir() if p.name.startswith("_")], [p.name for p in (ROOT/"scripts").iterdir() if p.name.startswith("_")])
    ck("no out temp ui dirs", not any(p.is_dir() and p.name.startswith("_ui") for p in OUT.iterdir()))
    ck("server state file absent (035 server stopped)", not (OUT / "PC_SERVER_035.json").exists())

    # lock manifest and input metadata
    lm, bad, lmtext = manifest("locked/LOCK_MANIFEST.sha256")
    ck("lock manifest format valid", not bad, bad[:5])
    ck("lock manifest has 32 payload records", len(lm) == 32, len(lm))
    locked_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "locked").rglob("*") if p.is_file() and p.name != "LOCK_MANIFEST.sha256"}
    ck("lock manifest covers exactly all locked payload files", set(lm) == locked_files, {"missing": sorted(set(lm)-locked_files)[:5], "extra": sorted(locked_files-set(lm))[:5]})
    ck("every locked payload matches manifest", all((ROOT / r).is_file() and sha(ROOT / r) == h for r, h in lm.items()), [r for r,h in lm.items() if not (ROOT/r).is_file() or sha(ROOT/r)!=h][:5])
    ck("locked manifest ends with LF", lmtext.endswith(chr(10)))
    iv = jload("locked/INPUT_VERSIONS.json")
    ck("input versions schema", iv.get("schema") == "aitoy.035.harness_d.input_versions.v1")
    ck("input versions source_q has 15 entries", len(iv["source_q"]) == 15, len(iv["source_q"]))
    ck("all recorded source_q copies exist inside ROOT with matching hashes", all(Path(x["path"]).is_file() and Path(x["path"]).resolve().is_relative_to(ROOT) and Path(x["path"]).resolve() == (ROOT / "locked/source_q" / x["rel"]).resolve() and sha(Path(x["path"])) == x["sha256"] for x in iv["source_q"]))
    task = next(x for x in iv["source_q"] if x["rel"] == "035_任务单.md")
    acc = next(x for x in iv["source_q"] if x["rel"] == "验收.md")
    ck("task and acceptance hashes", task["sha256"] == "41c9bcda5190353202b9681de9a74f7d55363e4717c3fa6017abdbce6f01dd9f" and acc["sha256"] == "104478a7e08f52945e21eba9cf9e147ab727a52f041229dc94d0f262152b29f7")
    oc = ROOT / iv["official_csv"]["path"]
    ck("official csv copy hash matches recorded and expected", oc.is_file() and oc.resolve().is_relative_to(ROOT) and sha(oc) == iv["official_csv"]["sha256"] == "a6baff2442944f04baf2ad65094deedf45f8d641d383bdb83214227641a05dbe")
    ck("items214 reference hash", sha(ROOT / "locked/reference/items214_REF.jsonl") == "e7890d5ed1545aebaba02c30940e0206912106097a2d15ea73d8dd49eef83abd")
    ck("whisper blind 800 reference hash", sha(ROOT / "locked/reference/whisper_blind_800.jsonl") == "c617ae2c07347a70f751970ab0ddfcb9f2e2e610853d8e64e15859db98b9f46a")
    ck("textprobe033 source hash and amendment exists", sha(ROOT / "locked/source_prev033/textprobe.py") == iv["textprobe_033"]["sha256"] == "d90a4a4512d063c6b34036239d0390fab71d96db8ba1c3ecc19feb2de2b9ba5a" and (ROOT / "locked/AMENDMENT_001_SOURCE_LOCK.json").is_file())

    # bundle and assets
    b = jload("data/review_bundle_035.json")
    ck("bundle schema and status flags", b.get("schema") == "aitoy.035.harness_d.review_bundle.v1" and b.get("signable") is False and b.get("acceptance_claimed") is False)
    ck("bundle counts questions/answers/samples", len(b["questions"]) == 1000 and len(b["answers"]) == 61 and len(b["samples"]) == 12)
    ck("bundle question IDs are exactly V0001..V1000", {q["qid"] for q in b["questions"]} == {"V%04d" % i for i in range(1, 1001)} and len({q["qid"] for q in b["questions"]}) == 1000)
    ck("bundle answer IDs are exactly A01..A61", {a["answer_id"] for a in b["answers"]} == {"A%02d" % i for i in range(1, 62)} and len({a["answer_id"] for a in b["answers"]}) == 61)
    ck("bundle answer occurrence_count sums to 1000", sum(a["occurrence_count"] for a in b["answers"]) == 1000, sum(a.get("occurrence_count",0) for a in b["answers"]))
    ck("bundle question answer_id references exist and are strings", all(q.get("answer_id") in {a["answer_id"] for a in b["answers"]} for q in b["questions"]))
    ans_bad=[]; ans_total=0
    for a in b["answers"]:
        p = ROOT / "web" / a["wav_rel"]
        try:
            raw = p.read_bytes(); ans_total += len(raw)
            with wave.open(str(p), "rb") as w:
                ch, sw, fr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if not (p.is_file() and len(raw)==a["wav_bytes"] and sha(p)==a["wav_sha256"] and ch==1 and sw==2 and fr==24000 and nf==a["frames"] and abs(nf/fr*1000-a["duration_ms"])<0.02):
                ans_bad.append(a["answer_id"])
        except Exception as e: ans_bad.append((a["answer_id"],str(e)))
    ck("all 61 official answer WAVs exist with bytes/sha/mono16/24k/frames matching", not ans_bad, ans_bad[:5])
    ck("official answer WAV total bytes is 13614530", ans_total == 13614530, ans_total)
    ck("keyword_rules count 40 and threshold/guard order frozen", len(b.get("keyword_rules",[])) == 40 and b["thresholds"]["max_normalized_edit_cost"] == 0.17 and b["guard_order"] == ["empty_input","tie_ambiguous","low_similarity","negation_mismatch","polarity_mismatch","question_type_mismatch","theme_conflict","confirm_candidate"])
    ck("phonetic records carry only normalized matching material", len(b["phonetic_records"]) == 985 and all(set(r) == {"normalized","text","char","sound"} for r in b["phonetic_records"]))
    ck("runtime bundle omits evaluation truth/hit fields", not any(k in b for k in ["expected_answer_group","eval_metrics","truth","hit"]) and all("hit" not in r for r in b["phonetic_records"]))
    sbad=[]; stotal=0
    for s in b["samples"]:
        p = ROOT / "web" / s["wav_rel"]
        try:
            raw=p.read_bytes(); stotal+=len(raw)
            with wave.open(str(p),"rb") as w:
                ch,sw,fr,nf=w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()
            if not (len(raw)==s["wav_bytes"] and sha(p)==s["wav_sha256"] and ch==1 and sw==2 and fr==16000 and nf==s["frames"] and "pregenerated" in s["transcript_source"]):
                sbad.append(s["sample_id"])
        except Exception as e: sbad.append((s["sample_id"],str(e)))
        if not s.get("transcript_precomputed"): sbad.append((s["sample_id"],"empty transcript"))
    ck("all 12 precomputed sample WAVs exist with bytes/sha/mono16/16k/frames and transcript", not sbad, sbad[:5])
    ck("sample WAV total bytes is 1164048", stotal == 1164048, stotal)
    prov=b["provenance"]
    for field, exp in [("official_csv_sha256",sha(oc)),("phonetic_whisper_sha256",sha(ROOT/"locked/source_q/phonetic_whisper.csv")),("gate_py_sha256",sha(ROOT/"locked/source_q/gate.py")),("paired_csv_sha256",sha(ROOT/"locked/source_q/paired.csv")),("replay20_csv_sha256",sha(ROOT/"locked/source_q/replay20.csv")),("keyword_rules_sha256",sha(ROOT/"locked/KEYWORD_RULES_035.json")),("design_sha256",sha(ROOT/"locked/DESIGN_035.json")),("textprobe_py_source_sha256",sha(ROOT/"locked/source_prev033/textprobe.py")),("lock_amendment_sha256",sha(ROOT/"locked/AMENDMENT_001_SOURCE_LOCK.json")),("lock_manifest_sha256",sha(ROOT/"locked/LOCK_MANIFEST.sha256"))]:
        ck("bundle provenance "+field, prov.get(field)==exp, prov.get(field))

    # deterministic eval rows: recompute aggregate counts from rows
    rows=jsonl("out/EVAL_035_ROWS.jsonl")
    ev=jload("out/EVAL_035.json")
    ck("eval schema/status/row count", ev.get("schema")=="aitoy.035.harness_d.eval.v1" and ev.get("status")=="pass" and ev.get("row_count")==1014 and len(rows)==1014)
    expected_groups={"target":800,"user_orig":23,"user_para":41,"public100":100,"oos50":50}
    ck("eval group distribution matches 800 + 214", dict(collections.Counter(r["group"] for r in rows))==expected_groups)
    ck("eval PCM rows unique and text present", len({r["pcm"] for r in rows})==1014 and all(isinstance(r.get("text"),str) and r["text"].strip() for r in rows))
    ck("eval metrics method names", ev.get("methods")==["raw_Q_gate","char_guarded","phonetic_guarded","keyword_recall"] and list(ev["eval_metrics"].keys())==["raw_Q_gate","char_guarded","phonetic_guarded","keyword_recall"])
    method_keys={"raw_Q_gate":("raw_gate_proposed","raw_gate_correct"),"char_guarded":("char_proposed","correct_char"),"phonetic_guarded":("phonetic_proposed","correct_phonetic"),"keyword_recall":("recall_qid","recall_correct")}
    for method,(pk,ckey) in method_keys.items():
        errs=[]
        for g in list(expected_groups)+["all"]:
            rr=rows if g=="all" else [r for r in rows if r["group"]==g]
            proposed=[r for r in rr if r.get(pk) not in (None,"")]
            if method=="keyword_recall":
                # recall's candidate is defined by status; qid should accompany every candidate
                proposed=[r for r in rr if r.get("recall_status")=="candidate"]
                if any(not r.get(pk) for r in proposed): errs.append((g,"candidate_missing_qid"))
            corr=[r for r in proposed if r.get(ckey) is True]
            calc={"total":len(rr),"proposed":len(proposed),"correct_proposals":len(corr),"wrong_proposals":len(proposed)-len(corr),"abstain":len(rr)-len(proposed)}
            m=ev["eval_metrics"][method][g]
            for k,v in calc.items():
                if m.get(k)!=v: errs.append((g,k,m.get(k),v))
        ck("eval metrics independently recomputed from 1014 rows: "+method, not errs, errs[:8])
    raw=ev["eval_metrics"]["raw_Q_gate"]["all"]; ch=ev["eval_metrics"]["char_guarded"]["all"]; ph=ev["eval_metrics"]["phonetic_guarded"]["all"]; rc=ev["eval_metrics"]["keyword_recall"]["all"]
    ck("headline raw gate all = 634/0/380", (raw["proposed"],raw["correct_proposals"],raw["wrong_proposals"],raw["abstain"])==(634,634,0,380))
    ck("headline char guarded all = 569/0/445", (ch["proposed"],ch["wrong_proposals"],ch["abstain"])==(569,0,445))
    ck("headline phonetic guarded all = 617/0/397", (ph["proposed"],ph["wrong_proposals"],ph["abstain"])==(617,0,397))
    ck("keyword recall clearly has 19 wrong proposals (not auto-routed)", rc["wrong_proposals"]==19 and rc["correct_proposals"]==239 and rc["abstain"]==756)
    ck("guard-blocked raw Q gate proposal count is 17 and official exact is 998/2", ev.get("guard_blocked_raw_q_gate_proposals")==17 and ev.get("official_exact_1000_char")=={"confirm_candidate":998,"tie_ambiguous":2})
    ck("implementation cross-check mismatches are all zero", all(v==0 for v in ev.get("implementation_checks",{}).values()) and len(ev.get("implementation_checks",{}))>=3, ev.get("implementation_checks"))
    ex=jsonl("out/EVAL_035_EXACT1000.jsonl")
    ck("official exact 1000 rows have unique V0001..V1000", len(ex)==1000 and {r["qid"] for r in ex}=={"V%04d" % i for i in range(1,1001)} and len({r["qid"] for r in ex})==1000)
    ck("official exact decision counts 998 confirm / 2 tie", dict(collections.Counter(r["decision"] for r in ex))=={"confirm_candidate":998,"tie_ambiguous":2})
    ck("every confirmed official exact row proposes its qid and ties do not", all(r["proposed"]==r["qid"] for r in ex if r["decision"]=="confirm_candidate") and all(not r["proposed"] for r in ex if r["decision"]=="tie_ambiguous"))
    eh=ev["hashes"]
    ck("eval hashes pin current bundle/core/gate/phonetic", eh["bundle_sha256"]==sha(ROOT/"data/review_bundle_035.json") and eh["core_sha256"]==sha(ROOT/"web/core.js") and eh["gate_csv_sha256"]==sha(ROOT/"locked/source_q/gate.csv") and eh["phonetic_whisper_sha256"]==sha(ROOT/"locked/source_q/phonetic_whisper.csv"))

    # tests and smokes
    tr=jload("out/TEST_RESULTS_035.json"); tap=(ROOT/"out/CORE_TESTS_035.tap").read_text(encoding="utf-8").splitlines()
    def tapnum(name):
        for l in tap:
            if l.startswith("ℹ "+name+" "): return float(l.split()[-1])
        return None
    ck("unit report pass and hashes pinned", tr.get("status")=="pass" and tr.get("tests")==17 and tr.get("passed")==17 and tr.get("failed")==0 and tr.get("test_file_sha256")==sha(ROOT/"tests/core.test.mjs") and tr.get("tap_sha256")==sha(ROOT/"out/CORE_TESTS_035.tap"))
    ck("TAP independently shows 17 tests/17 pass/0 fail", tapnum("tests")==17 and tapnum("pass")==17 and tapnum("fail")==0 and tapnum("duration_ms")==tr.get("duration_ms"))

    srv=jload("out/SERVER_SMOKE_035.json")
    ck("server smoke status 59/59 and all raw checks pass", srv.get("status")=="pass" and srv.get("checks_total")==59 and srv.get("checks_passed")==59 and srv.get("checks_failed")==0 and len(srv.get("checks",[]))==59 and all(x.get("pass") is True for x in srv["checks"]))
    ck("server 12 real local Whisper replays all equal precomputed text", srv.get("replay_count")==12 and srv.get("replay_transcript_matches_precomputed")==12 and len(srv.get("whisper_replays",[]))==12 and all(x.get("transcript_equals_precomputed_033") is True and x.get("http_status")==200 and x.get("ok") is True for x in srv["whisper_replays"]))
    ck("server has 10 malformed-input negative cases", len(srv.get("negative_cases",[]))==10 and all(x.get("ok") is False for x in srv.get("negative_cases",[]) if "ok" in x))

    ui=jload("out/UI_SMOKE_035.json")
    ck("UI smoke pass 107/107 with exact checks", ui.get("status")=="pass" and ui.get("checks_total")==107 and ui.get("checks_passed")==107 and ui.get("checks_failed")==0 and len(ui.get("checks",[]))==107)
    ck("UI runtime/response/unexpected console are zero", ui.get("runtime_exception_count")==0 and ui.get("unexpected_console_error_count")==0 and ui.get("response_errors")==[] and ui.get("console_error_count")==1 and ui.get("expected_fault_console_error_count")==1)
    ck("UI real microphone not opened; explicit stub click only", ui.get("real_microphone_opened") is False and ui.get("mic_explicit_click",{}).get("real_hardware_opened") is False and ui.get("mic_explicit_click",{}).get("calls")==1 and ui.get("mic_explicit_click",{}).get("state_seq_unchanged") is True)
    ck("UI local Whisper transcript equals precomputed 033", ui.get("local_whisper",{}).get("transcript_equals_precomputed_033") is True and ui["local_whisper"]["transcript"]=="I feel so glad.")
    dl=ui.get("download",{}); dp=OUT/"UI_SMOKE_035_downloaded_events.jsonl"
    ck("UI downloaded event fixture exists, 40 lines, sha/bytes match report", dp.is_file() and len(dp.read_text(encoding="utf-8").splitlines())==40 and sha(dp)==dl.get("sha256")=="ed3b318ffb2a8635ebf005ba6d7c872d71bff0102d3561ec85fdca941e56e761" and dp.stat().st_size==dl.get("bytes")==141133)
    ck("UI has 11 screenshots and all saved PNG hashes match report", len(ui.get("screenshots",{}))==11 and all((OUT / Path(s["path"]).name).is_file() and sha(OUT / Path(s["path"]).name)==s["sha256"] and (OUT / Path(s["path"]).name).stat().st_size==s["bytes"] for s in ui["screenshots"].values()))
    ck("UI observed network is loopback/blob only", bool(ui.get("network_urls")) and all(u.startswith("http://127.0.0.1") or u.startswith("blob:http://127.0.0.1") for u in ui["network_urls"]))

    lc=jload("out/LIFECYCLE_035.json"); rawlc=jload("out/LIFECYCLE_RAW_035.json"); wc=jload("out/LIFECYCLE_WRAPPER_035.json")
    ck("lifecycle schema/status and raw output hash pinned", lc.get("schema")=="aitoy.035.harness_d.lifecycle.v1" and lc.get("status")=="pass" and lc.get("raw_output_sha256")==sha(OUT/"LIFECYCLE_RAW_035.json"))
    outs=[x.get("text","") for x in rawlc.get("events",[])]; exs=[x.get("exit") for x in rawlc.get("events",[])]
    ck("lifecycle observed READY, ALREADY_RUNNING, STOPPED, NOT_RUNNING exits 0", len(outs)==4 and exs==[0,0,0,0] and outs[0].startswith("AITOY035_LOCAL_UI_READY ") and outs[1].startswith("AITOY035_LOCAL_UI_ALREADY_RUNNING ") and outs[2].startswith("AITOY035_LOCAL_UI_STOPPED ") and outs[3].startswith("AITOY035_LOCAL_UI_NOT_RUNNING"))
    ck("CMD wrappers exercised with --no-open and all pass", wc.get("checks",{}).get("start_and_stop_exit_zero") is True and wc.get("checks",{}).get("state_file_absent_after_stop") is True and "AITOY035_LOCAL_UI_READY" in wc.get("stdout","") and "AITOY035_LOCAL_UI_STOPPED" in wc.get("stdout","") and lc.get("wrapper_evidence",{}).get("sha256")==sha(OUT/"LIFECYCLE_WRAPPER_035.json"))
    ck("state/log boundary: no PC_SERVER state, log exists and has no token text", not (OUT/"PC_SERVER_035.json").exists() and (OUT/"pc_server_035.log").is_file() and "token" not in (OUT/"pc_server_035.log").read_text(encoding="utf-8").lower())

    # documents and DONE / terminal checksum closure
    rep=(ROOT/"REPORT.md").read_text(encoding="utf-8"); rd=(ROOT/"README.md").read_text(encoding="utf-8"); rp=(ROOT/"REPRO_COMMANDS.md").read_text(encoding="utf-8")
    ck("REPORT substantive and declares review-only/PC boundary", len(rep)>5000 and "completed_pending_review" in rep and "signable=false" in rep and "不是 S3" in rep and "1014" in rep and "19" in rep)
    ck("README has one-click start/stop and boundary", "START_035.cmd" in rd and "STOP_035.cmd" in rd and "signable=false" in rd and len(rd)>1000)
    ck("REPRO names independent verifier and commands", "scripts/verify_035.py --require-sums" in rp and "node --test tests/core.test.mjs" in rp and "START_035.cmd" in rp)
    for cmd in ["START_035.cmd","STOP_035.cmd"]:
        ck("cmd wrapper exists nonempty: "+cmd, (ROOT/cmd).is_file() and (ROOT/cmd).stat().st_size>100)
    done=jload("DONE.json")
    ck("DONE owner/status/flags not accepted or signable", done.get("owner")=="Harness-D" and done.get("task_id")=="035" and done.get("status")=="completed_pending_review" and done.get("signable") is False and done.get("accepted") is False and done.get("ready_for_review") is True)
    ck("DONE has seven unresolved ids with reasons", len(done.get("unresolved_ids",[]))==7 and len(set(done["unresolved_ids"]))==7 and len(done.get("unresolved",[]))==7 and all(x.get("reason_zh") for x in done["unresolved"]))
    ck("DONE counts match observed evidence", done.get("counts",{}).get("unit_tests")==17 and done["counts"]["unit_tests_passed"]==17 and done["counts"]["ui_checks"]==107 and done["counts"]["ui_checks_passed"]==107 and done["counts"]["server_checks"]==59 and done["counts"]["server_checks_passed"]==59 and done["counts"]["eval_rows"]==1014 and done["counts"]["cache_wav_files"]==61 and done["counts"]["sample_wav_files"]==12)
    badash=[r for r,h in done.get("artifact_sha256",{}).items() if not (ROOT/r).is_file() or sha(ROOT/r)!=h]
    ck("DONE artifact hashes match current files", not badash, badash[:5])
    ck("DONE boundaries confirm this batch's scope", done.get("boundaries",{}).get("new_training_or_tuning") is False and done.get("boundaries",{}).get("cloud_upload") is False and done["boundaries"]["board_or_serial"] is False and done["boundaries"]["real_microphone_opened"] is False and done["boundaries"]["new_human_data_collected"] is False and done["boundaries"].get("s05_read") is False and done["boundaries"].get("old_sealed_test_read") is False and done.get("boundaries",{}).get("034_page_touched") is False)

    sums, sbadfmt, sumstxt=manifest("SHA256SUMS")
    ck("SHA256SUMS format valid and LF terminated", not sbadfmt and sumstxt.endswith(chr(10)), sbadfmt[:5])
    actual_files={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and p.relative_to(ROOT).as_posix() not in {"SHA256SUMS","out/VERIFY_035.json"}}
    ck("SHA256SUMS covers exactly all terminal files except itself and dynamic VERIFY", set(sums)==actual_files and len(sums)==len(actual_files), {"missing":sorted(actual_files-set(sums))[:8],"extra":sorted(set(sums)-actual_files)[:8]})
    badsums=[r for r,h in sums.items() if sha(ROOT/r)!=h]
    ck("every SHA256SUMS file hash matches on disk", not badsums, badsums[:8])
    ck("SHA256SUMS lists via relative POSIX paths only", all(not p.startswith("/") and ":" not in p and chr(92) not in p and ".." not in p.split("/") for p in sums))
    ck("SHA256SUMS order is sorted and DONE is included", list(sums)==sorted(sums) and "DONE.json" in sums and "scripts/verify_035.py" in sums and "out/VERIFY_035.json" not in sums)
    ck("DONE checksum_file_count agrees with SHA256SUMS", done.get("checksum",{}).get("covers_checksum_files")==len(sums) and done.get("counts",{}).get("checksum_files")==len(sums))
    ck("SHA256SUMS excludes itself and dynamic verify output explicitly", done.get("checksum",{}).get("excludes")==["SHA256SUMS","out/VERIFY_035.json"])

def write_report():
    passed=sum(1 for x in CHECKS if x["pass"]); failed=len(CHECKS)-passed
    out={"schema":"aitoy.035.harness_d.verify.v1","generated_local_utc":datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"),"status":"pass" if failed==0 and passed>0 else "fail","checks_total":len(CHECKS),"checks_passed":passed,"checks_failed":failed,"failed_checks":[x for x in CHECKS if not x["pass"]],"verifier_sha256":sha(Path(__file__)),"checks":CHECKS,"scope_note_zh":"只读离线检查脚本/数据/证据/哈希一致性；不启动模型、不打开网络、不调用麦克风、不写ROOT以外文件。仅写本报告；不是用户签字或板端验收。"}
    outpath=OUT/"VERIFY_035.json"; outpath.write_text(json.dumps(out,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
    print(json.dumps({"status":out["status"],"checks_total":len(CHECKS),"checks_passed":passed,"checks_failed":failed,"verifier_sha256":out["verifier_sha256"],"report_sha256":sha(outpath),"report":"out/VERIFY_035.json"},ensure_ascii=False))
    return 0 if out["status"]=="pass" else 1

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--require-sums",action="store_true"); ap.add_argument("--show-fail",action="store_true"); a=ap.parse_args()
    try:
        main()
    except Exception as e:
        ck("verifier completed without exception", False, type(e).__name__+": "+str(e))
        import traceback; traceback.print_exc()
    sys.exit(write_report())
