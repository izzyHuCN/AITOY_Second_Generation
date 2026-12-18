"""Indexed core intent matching and dialogue recovery for the host prototype."""
from collections import Counter, defaultdict
import csv
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import time

def read_core():
    with (HERE/"核心问答.tsv").open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))

HERE = Path(__file__).resolve().parent
YES = {"yes", "yes please", "that's right", "correct"}
NO = {"no", "no thanks", "that's not it"}
CANCEL = {"never mind", "forget it", "cancel that"}
GUARDS = {
    "not", "no", "don't", "doesn't", "isn't", "aren't", "won't", "never",
    "didn't", "can't", "cannot", "wouldn't", "shouldn't", "couldn't", "ain't", "said",
    "says", "told", "if", "pretend", "or", "play", "stop", "pause", "skip",
}
SCOPE_EXCLUSIONS = re.compile(
    r"^(?:when|what time)\b.*\b(?:concert|party|parade|movie|show)\b.*\b(?:start|begin|end)\b"
    r"|^where (?:did|can|could|should|do) (?:i|we) (?:put|buy|find|leave)\b"
)
WORD_FORMS = {"shining": "shine", "shines": "shine"}
DATE_CHOICE = {
    frozenset(("CH-01", "CH-02")): "CH-01",
    frozenset(("HW-01", "HW-02")): "HW-01",
}
TOPIC_QUESTIONS = {
    "christmas": "What would you like to know about Christmas?",
    "halloween": "What would you like to know about Halloween?",
    "moon": "What would you like to know about the moon?",
    "rain": "What would you like to know about rain?",
}
TOPIC_CHOICES = {
    "christmas": {"date": "CH-01", "day": "CH-01", "when": "CH-01", "gifts": "CH-05", "presents": "CH-05",
                  "tree": "CH-04", "songs": "CH-07", "santa": "CH-03"},
    "halloween": {"date": "HW-01", "day": "HW-01", "when": "HW-01", "costumes": "HW-03",
                  "candy": "HW-04", "pumpkins": "HW-05"},
}


def normalize(text):
    return " ".join(re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace("’", "'")))


def forms(row, primary):
    return {normalize(text) for text in [row[primary], *row["日常说法"].split("|")]}


def recognized_forms(text):
    variants = [text]
    for prefix in ("hey buddy ", "please ", "can you tell me ", "could you tell me "):
        if text.startswith(prefix):
            variants.append(text[len(prefix):])
    return tuple(dict.fromkeys(phrase.removesuffix(" please").strip() for phrase in variants))


def deletion_keys(word):
    return {word[:i] + word[i + 1:] for i in range(len(word))}


def trigrams(phrase):
    return {phrase[i:i + 3] for i in range(len(phrase) - 2)}


class CoreMatcher:
    def __init__(self, *, phrase_threshold=.86, phrase_margin=.10, expanded_index=False):
        self.core = read_core()
        self.phrase_threshold = phrase_threshold
        self.phrase_margin = phrase_margin
        self.by_id = {row["id"]: row for row in self.core}
        with (HERE / "追问.tsv").open(encoding="utf-8", newline="") as handle:
            self.followups = list(csv.DictReader(handle, delimiter="\t"))
        self.exact = defaultdict(set)
        self.contextual = {}
        self.rules = []
        self.postings = defaultdict(set)
        for row in self.core:
            for phrase in forms(row, "英文主句"):
                self.exact[phrase].add(row["id"])
            for rule in row["词组"].split(";"):
                groups = tuple(frozenset(normalize(x) for x in group.split("/")) for group in rule.split("&"))
                index = len(self.rules)
                self.rules.append((row["id"], groups))
                for phrase in set().union(*groups):
                    self.postings[phrase].add(index)
        self.max_phrase_words = max(len(phrase.split()) for phrase in self.postings)
        self.spelling = defaultdict(set)
        for phrase in self.postings:
            if len(phrase) >= 5 and phrase.isalpha():
                for key in {phrase, *deletion_keys(phrase)}:
                    self.spelling[key].add(phrase)
        for row in self.followups:
            for phrase in forms(row, "英文追问"):
                key = (row["parent_id"], phrase)
                if key in self.contextual:
                    raise ValueError(f"重复的同主题追问: {key}")
                self.contextual[key] = row["英文回答"]
        self.phrase_index = defaultdict(set)
        self.near_ids = {phrase: ids.copy() for phrase, ids in self.exact.items()}
        if expanded_index:
            with (HERE / "新版1000句审阅稿.csv").open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    if not row["上文意图"] and row["意图"] in self.by_id:
                        self.near_ids.setdefault(normalize(row["英文说法"]), set()).add(row["意图"])
        for phrase in self.near_ids:
            for gram in trigrams(phrase):
                self.phrase_index[gram].add(phrase)

    def answer(self, ident, evidence):
        return {"action": "answer", "id": ident, "text": self.by_id[ident]["英文回答"], "evidence": evidence}

    def confirm(self, ident, evidence, **details):
        primary = self.by_id[ident]["英文主句"].rstrip(".?")
        prompt = (f'Did you mean “{primary}”?' if ident != "CH-03" else
                  "Do you mean the person who brings gifts in Christmas stories?")
        return {"action": "confirm", "id": ident,
                "text": prompt, "evidence": evidence, **details}

    def keyword_candidates(self, words, repair=False):
        words = [WORD_FORMS.get(word, word) for word in words]
        observed = {" ".join(words[start:start + count])
                    for start in range(len(words))
                    for count in range(1, min(self.max_phrase_words, len(words) - start) + 1)}
        near = set()
        if repair:
            for word in words:
                if len(word) >= 4 and word not in self.postings:
                    near.update(phrase for key in {word, *deletion_keys(word)}
                                for phrase in self.spelling.get(key, ()))
        # A spelling repair may complete one group, with independent literal evidence.
        indices = {index for phrase in observed for index in self.postings.get(phrase, ())}
        matches = {}
        for index in indices:
            ident, groups = self.rules[index]
            evidence = [sorted(group & observed, key=lambda phrase: (-len(phrase.split()), phrase))
                        for group in groups]
            missing = [i for i, hits in enumerate(evidence) if not hits]
            if repair and len(groups) > 1 and len(missing) == 1:
                i = missing[0]
                evidence[i] = sorted(groups[i] & near)
            if all(evidence):
                hits = sorted({group[0] for group in evidence})
                if len(hits) > len(matches.get(ident, [])):
                    matches[ident] = hits
        return matches

    def near_phrase(self, phrase, threshold, margin):
        if len(phrase) < 8:
            return None
        grams = trigrams(phrase)
        counts = Counter(candidate for gram in grams for candidate in self.phrase_index.get(gram, ()))
        short_list = sorted(counts, key=lambda candidate: (-counts[candidate], candidate))[:32]
        scores = {}
        for candidate in short_list:
            if counts[candidate] < 2 or min(len(candidate), len(phrase)) / max(len(candidate), len(phrase)) < .7:
                continue
            confidence = SequenceMatcher(None, phrase, candidate, autojunk=False).ratio()
            for ident in self.near_ids[candidate]:
                scores[ident] = max(confidence, scores.get(ident, 0))
        top = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:2]
        if top and top[0][1] >= threshold and (len(top) == 1 or top[0][1] - top[1][1] >= margin):
            return top[0][0], top[0][1]
        return None

    def route(self, text, parent=None, pending=None, *, fuzzy=True):
        text = normalize(text)
        if not text:
            return {"action": "listen"}
        if pending in self.by_id and text in YES:
            return self.answer(pending, "confirmed")
        if pending and text in NO | CANCEL:
            return {"action": "clarify", "text": "Okay. What did you want to talk about?"}
        variants = recognized_forms(text)
        for phrase in variants:
            if (parent, phrase) in self.contextual:
                return {"action": "answer", "id": parent, "text": self.contextual[parent, phrase],
                        "evidence": "followup"}
        exact = set().union(*(self.exact.get(phrase, set()) for phrase in variants))
        if len(exact) == 1:
            return self.answer(next(iter(exact)), "full_phrase")
        wording = variants[-1]
        if SCOPE_EXCLUSIONS.search(wording):
            return {"action": "clarify", "evidence": "outside_request"}
        wording = re.sub(r"^i (?:still|really|just) feel ", "i feel ", wording)
        words = wording.split()
        guard_words = set(words)
        if "trick or treat" in wording and words.count("or") == 1:
            guard_words.discard("or")
        conditional = wording.startswith("what if ") and words.count("if") == 1
        if conditional:
            if guard_words.difference({"if"}).isdisjoint(GUARDS) and "HW-06" in self.by_id:
                cues = self.keyword_candidates(words).get("HW-06")
                if cues and ("too" in guard_words or "scares" in guard_words):
                    return self.confirm("HW-06", "keywords", cues=cues)
        if not GUARDS.intersection(guard_words) and len(words) <= 12:
            candidates = self.keyword_candidates(words)
            kind = "keywords"
            if not candidates:
                candidates = self.keyword_candidates(words, repair=True)
                kind = "near_keyword"
            if len(candidates) == 1:
                ident, cues = next(iter(candidates.items()))
                return self.confirm(ident, kind, cues=cues)
            if len(candidates) > 1:
                date = DATE_CHOICE.get(frozenset(candidates))
                if date and ("date" in guard_words or wording.startswith("what day ")):
                    return self.confirm(date, kind, cues=candidates[date])
                return {"action": "clarify", "ids": sorted(candidates), "evidence": "ambiguous",
                        "text": "Which part did you want to talk about?"}
            if fuzzy:
                result = self.near_phrase(variants[-1], self.phrase_threshold, self.phrase_margin)
                if result:
                    ident, score = result
                    return self.confirm(ident, "near_phrase", similarity=round(score, 4))
            topics = set(words) & TOPIC_QUESTIONS.keys()
            if len(topics) == 1 and len(words) <= 4:
                topic = next(iter(topics))
                return {"action": "clarify", "text": TOPIC_QUESTIONS[topic], "topic": topic, "evidence": "topic"}
        return {"action": "clarify", "text": "I'm listening. Can you tell me a little more?",
                "evidence": "no_match"}


def load_matcher(*, expanded_index=False):
    tuning = HERE / "phrase-routing-calibration.json"
    config = json.loads(tuning.read_text(encoding="utf-8"))["selected"] if tuning.is_file() else {}
    return CoreMatcher(**config, expanded_index=expanded_index)


class CoreSession:
    def __init__(self, matcher, *, confirm_timeout=8.0, context_timeout=25.0, retry_pause=10.0):
        self.matcher = matcher
        self.confirm_timeout = confirm_timeout
        self.context_timeout = context_timeout
        self.retry_pause = retry_pause
        self.fallback = json.loads((HERE / "fallback-draft.json").read_text(encoding="utf-8"))
        self.reset()

    def reset(self):
        self.pending = None
        self.parent = None
        self.topic = None
        self.failures = 0
        self.retry_at = None

    def handle(self, text, *, heard_voice=True, now=None, acoustic_candidate=None):
        now = time.monotonic() if now is None else now
        if self.pending and now >= self.pending[1]:
            self.pending = None
        if self.parent and now >= self.parent[1]:
            self.parent = None
        if self.topic and now >= self.topic[1]:
            self.topic = None
        if self.retry_at is not None and now >= self.retry_at:
            self.failures = 0
            self.retry_at = None
        if not heard_voice:
            return {"action": "listen"}

        phrase = normalize(text)
        if phrase in CANCEL:
            self.reset()
            return {"action": "cancel", "text": "Okay."}
        pending = self.pending[0] if self.pending else None
        parent = self.parent[0] if self.parent else None
        topic = self.topic[0] if self.topic else None
        # The next voiced turn consumes the confirmation, even if that turn is unclear.
        self.pending = None
        self.topic = None
        if pending and phrase in NO:
            self.failures = 0
            self.retry_at = None
            self.parent = None
            return {"action": "recover", "text": "Okay. What did you want to talk about?",
                    "reason": "rejected"}
        result = self.matcher.route(phrase, parent=parent, pending=pending)
        if topic and result.get("evidence") == "no_match":
            choice = phrase.removeprefix("the ").removesuffix(" please")
            ident = TOPIC_CHOICES.get(topic, {}).get(choice)
            if ident in self.matcher.by_id:
                result = self.matcher.answer(ident, "topic_followup")
        if (not pending and not topic and acoustic_candidate in self.matcher.by_id
                and result.get("evidence") == "no_match" and not GUARDS.intersection(phrase.split())
                and phrase not in YES | NO and len(phrase.split()) <= 12):
            result = self.matcher.confirm(acoustic_candidate, "acoustic_intent")
        if result["action"] == "answer":
            self.parent = (result["id"], now + self.context_timeout)
            self.failures = 0
            self.retry_at = None
            return result
        if result["action"] == "confirm":
            self.pending = (result["id"], now + self.confirm_timeout)
            self.parent = None
            self.failures = 0
            self.retry_at = None
            return result

        self.failures = min(self.failures + 1, 3)
        if phrase or self.failures >= 2:
            self.parent = None
        if self.failures == 3:
            if self.retry_at is None:
                self.retry_at = now + self.retry_pause
            return {"action": "listen", "reason": "backoff"}
        if self.failures == 2:
            return {"action": "recover", "text": self.fallback["repeat_unclear"], "reason": "repeat"}
        if result.get("evidence") in {"topic", "ambiguous"}:
            if result.get("topic") in TOPIC_CHOICES:
                self.topic = (result["topic"], now + self.confirm_timeout)
            return result
        if not phrase:
            return {"action": "recover", "text": self.fallback["unclear"], "reason": "no_transcript"}
        return {"action": "recover", "text": self.fallback["out_of_scope"], "reason": "no_match"}
