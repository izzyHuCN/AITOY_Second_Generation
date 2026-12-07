import json
from pathlib import Path

ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = ROOT / "production_library" / "user-test-014" / "common" / "qa"
OUT = ROOT / "zcode-software-review-20261206" / "qa-expansion" / "common" / "qa"
OUT.mkdir(parents=True, exist_ok=True)

# Turn 2 and turn 3 for high-value topics. Turn 1 stays the existing answer file.
MORE = {
    "identity.name": [
        "I like talking with you. You can give me a nickname if you want.",
        "What would you like to call me?",
    ],
    "identity.human": [
        "I can talk and play, but I do not eat or sleep.",
        "A real person can give you a hug. I am here to keep you company.",
    ],
    "identity.robot": [
        "I do not have wheels. I stay here and talk with you.",
        "Do you like robots?",
    ],
    "identity.home": [
        "This is my home when I am with you.",
        "Where is your favorite place at home?",
    ],
    "everyday.day": [
        "I like it when we talk or read a story.",
        "What was the best part of your day?",
    ],
    "everyday.weather": [
        "Is it sunny or rainy where you are?",
        "Weather can change. A grown up can help you pick a coat.",
    ],
    "everyday.school": [
        "You can tell me one thing you learned today.",
        "What was your favorite part of school?",
    ],
    "everyday.play": [
        "We can play a riddle or a story game.",
        "What game do you like best?",
    ],
    "feelings.sad": [
        "It is okay to feel sad sometimes.",
        "Would you like to tell me what happened, or take a slow breath?",
    ],
    "feelings.scared": [
        "You are safe here with me.",
        "Would you like to tell me about it?",
    ],
    "feelings.happy": [
        "I like hearing what makes you happy.",
        "What was the best part?",
    ],
    "space.sun": [
        "The Sun is very far away, but its light reaches us.",
        "Do not look at the Sun. It can hurt your eyes.",
    ],
    "space.moon": [
        "The Moon does not make its own light. It reflects the Sun.",
        "The Moon looks different on different nights.",
    ],
    "space.mars": [
        "Mars is smaller than Earth.",
        "People send robots to study Mars.",
    ],
    "animals.bee": [
        "Bees live in a hive with many other bees.",
        "Bees can sting if they feel scared, so watch from a safe distance.",
    ],
    "animals.penguin": [
        "They are good swimmers.",
        "Penguins live in cold places near the sea.",
    ],
}

NEW_ENTRIES = [
    {
        "answer_id": "everyday.clothing",
        "domain": "everyday",
        "questions": [
            "What should I wear if it snows?",
            "What should I wear today?",
            "What clothes do I need for cold weather?",
            "What should I wear if it is raining?",
        ],
        "path": "",
        "turns": [
            "I cannot check the weather outside. A grown up can help you pick clothes for the day.",
            "If it is cold or snowy, a warm coat, a hat, and boots can help.",
            "What is the weather like where you are?",
        ],
    },
    {
        "answer_id": "science.breath",
        "domain": "science",
        "questions": [
            "Why does my breath look like smoke outside?",
            "Why can I see my breath?",
            "What is the white cloud when I breathe?",
            "Why does my breath look like a cloud?",
        ],
        "path": "",
        "turns": [
            "When you breathe out, warm air meets cold air and makes tiny water drops. That looks like a little cloud.",
            "You can see it more on a cold day.",
            "It is the same water that is in the air around us.",
        ],
    },
    {
        "answer_id": "animals.firefly",
        "domain": "animals",
        "questions": [
            "How do fireflies glow?",
            "Why do fireflies light up?",
            "What makes fireflies shine?",
            "How do fireflies make light?",
        ],
        "path": "",
        "turns": [
            "Fireflies make a tiny light inside their body. It is called bioluminescence.",
            "They use the light to find and talk to other fireflies.",
            "Fireflies are insects, not flies.",
        ],
    },
]

index = json.loads((SRC / "index.json").read_text(encoding="utf-8"))
added = 0
for entry in index["entries"]:
    aid = entry["answer_id"]
    if aid not in MORE:
        continue
    answer = (SRC / entry["path"]).read_text(encoding="utf-8").strip()
    entry["turns"] = [answer] + MORE[aid]
    added += 1

index["entries"].extend(NEW_ENTRIES)
index["topics"] = len(index["entries"])
index["questions"] = sum(len(e.get("questions", [])) for e in index["entries"])
index["overlay"] = {
    "base": "production_library/user-test-014/common/qa",
    "added_turns_for": added,
    "new_entries": len(NEW_ENTRIES),
    "note": "Turn 1 is the original answer file; turns 2-3 are the overlay. New entries carry their full turns and need no answer file. Apply this index.json over the 014 card's common/qa/index.json for candidate testing; keep the original file as backup.",
}
(OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"entries": len(index["entries"]), "turns_added": added,
                  "new_entries": len(NEW_ENTRIES), "out": str(OUT / "index.json")}, indent=2))
