import csv
import hashlib
import json
import re
from pathlib import Path

AUDIT = Path(__file__).resolve().parent
SECOND_GENERATION = AUDIT.parents[1]
HARNESS = AUDIT.parent / "dialogue-content-next"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def check_package():
    manifest = json.loads((HARNESS / "manifest.json").read_text(encoding="utf-8-sig"))
    assert len(manifest["files"]) == 12
    for item in manifest["files"]:
        path = HARNESS / item["name"]
        assert path.stat().st_size == item["bytes"] and digest(path) == item["sha256"]
    assert len(manifest["catalog_baseline"]["files"]) == 3
    for item in manifest["catalog_baseline"]["files"]:
        assert digest(SECOND_GENERATION / item["path"]) == item["sha256"]
    with (HARNESS / "dialogue_cases.csv").open(encoding="utf-8-sig", newline="") as source:
        turns = list(csv.DictReader(source))
    assert len(turns) == 62 and len({row["case_id"] for row in turns}) == 12
    return turns


class ScienceProbe:
    """Host-only model of the proposed card retrieval and topic boundary."""

    def __init__(self, topics):
        self.topics = topics
        self.active = None

    def query(self, sentence):
        words = re.findall(r"[a-z]+", sentence.casefold())
        tokens = set(words)
        if not tokens:
            return None
        if tokens & {"play", "story", "music", "song", "lights", "stop", "goodbye"}:
            self.active = None
            return None
        if "not" in tokens or tokens & {"christmas", "halloween"}:
            self.active = None
            return None
        head = words[1:] if words[0] in {"and", "then"} else words
        if not head or (head[0] not in {"why", "what", "how", "is", "does", "do", "when"}
                        and head[:3] != ["tell", "me", "about"]):
            self.active = None
            return None
        options = list(self.topics)
        if self.active is not None:
            options.extend(self.active["followups"])
        matches = [
            entry for entry in options
            if any(set(cues) <= tokens for cues in entry["match_any"])
        ]
        if len(matches) != 1:
            self.active = None
            return None
        hit = matches[0]
        if "followups" in hit:
            self.active = hit
        return hit["id"]


def main():
    turns = check_package()
    overlay = AUDIT / "overlay/common/dialogue/science-v1.json"
    content = json.loads(overlay.read_text(encoding="utf-8"))
    topics = content["topics"]
    items = topics + [entry for topic in topics for entry in topic["followups"]]
    assert len(topics) == 3 and len(items) == 10 and len({i["id"] for i in items}) == 10
    assert all(i["sources"] and len(i["answer"]) < 350 and i["match_any"] for i in items)
    probe = ScienceProbe(topics)
    observed = [
        probe.query(row["child_utterance"])
        for row in turns if row["case_id"] == "P01"
    ]
    assert observed[:3] == ["SCI-01", "SCI-01.F1", "SCI-01.F2"], observed
    assert observed[3:] and not any(observed[3:]), observed
    assert probe.query("Why are summer days longer?") is None
    assert probe.query("Why is it dark at night?") == "SCI-02"
    assert probe.query("Why are summer days longer?") == "SCI-02.F2"
    assert probe.query("What are the phases of the Moon?") == "SCI-03"
    assert probe.query("How many days does that take?") == "SCI-03.F2"
    assert probe.query("Why do we see the same side?") == "SCI-03.F3"
    assert probe.query("Your face looks blue.") is None
    assert probe.query("The sky is blue.") is None
    assert probe.query("Why are the sky blue and day and night different?") is None
    assert probe.query("今天天气怎么样") is None
    assert probe.query("Why is the Moon blue in this story?") is None
    result = {"scope": "host prototype only", "topics": 3, "followups": 7,
              "p01": observed, "package_hashes_checked": 12,
              "baseline_hashes_checked": 3, "overlay_sha256": digest(overlay)}
    (AUDIT / "RECEIPT.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
