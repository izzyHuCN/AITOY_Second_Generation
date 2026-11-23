"""Read-only checks for the 028 live session and the PC command matcher."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ENGLISH = ROOT / "english"
sys.path.insert(0, str(ENGLISH))

from bargein import BargeInMonitor, command_from_text
from holiday_audio import DeviceSink

SESSION = "57abe93f5f4e4db7829f872bd06127d7"


def live_events():
    with (ENGLISH / "output/holiday-live-events.jsonl").open(encoding="utf-8-sig") as handle:
        events = [json.loads(line) for line in handle if f'"{SESSION}"' in line]
    if not events:
        raise RuntimeError(f"Recorded live session not found: {SESSION}")
    story_generations = {
        event["generation"] for event in events
        if event["event"] == "decision" and event.get("action") == "story"
    }
    dispatches = Counter(
        event["command"] for event in events if event["event"] == "voice_command"
    )
    reply_monitors = []
    last_decision = None
    for event in events:
        if event["event"] == "decision":
            last_decision = event
        if event["event"] == "button_event":
            last_decision = None
        if event["event"] == "bargein_started" and last_decision:
            if last_decision.get("action") == "speak":
                reply_monitors.append({
                    "sequence": event["sequence"], "decision": last_decision.get("decision"),
                })
            last_decision = None
    return {
        "session_id": SESSION,
        "bargein_decodes": sum(event["event"] == "bargein_asr" for event in events),
        "dispatches": dict(dispatches),
        "voice_closes": sum(event["event"] == "voice_closed" for event in events),
        "story_pause_sequences": [
            event["sequence"] for event in events
            if event["event"] == "voice_command" and event.get("command") == "Stop"
            and event["generation"] in story_generations
        ],
        "non_story_reply_monitor_starts": reply_monitors,
    }


def command_cases():
    positives = {
        "stop": "Stop", "continue": "Continue", "bye bye": "Goodbye", "goodbye": "Goodbye",
    }
    negatives = (
        "I am listening.",
        "stock",
        "do not stop",
        "continue the song is the name of a chapter",
        "resume the music later",
        "resumed yesterday",
        "goodbye is only a word",
        "see you tomorrow in the story",
        "I said bye bye",
    )
    cases = positives | dict.fromkeys(negatives)
    return [
        {"text": text, "expected": expected, "actual": command_from_text(text)}
        for text, expected in cases.items()
    ]


def reference_probe():
    sink = DeviceSink()
    for block_index in range(1, 5):
        samples = np.full(480, block_index, dtype="<i2")
        sink.reference_blocks.append((block_index * 0.02, samples.tobytes()))
    monitor = BargeInMonitor(sink, None, None)
    received = []

    class EchoProbe:
        def cancel_echo(self, near, far):
            received.append({"near_marker": near[0], "far_marker": far[0]})
            return near

    monitor.aec = EchoProbe()
    for index in (1, 2):
        samples = np.full(320, 10 + index, dtype="<i2")
        timing = SimpleNamespace(inputBufferAdcTime=index * 0.02)
        monitor._input(samples.tobytes(), len(samples), timing, None)
    inputs = []
    while not monitor.queue.empty():
        payload = monitor.queue.get_nowait()
        inputs.append(type(payload).__name__)
        if isinstance(payload, bytes):
            monitor._cancel_echo(np.frombuffer(payload, dtype="<i2"))
    return {"queued_input_types": inputs, "paired_input_and_reference": received}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commands-only", action="store_true", help="Skip the audio-reference fixture.")
    args = parser.parse_args()
    cases = command_cases()
    print(json.dumps({
        "bargein_source_sha256": hashlib.sha256((ENGLISH / "bargein.py").read_bytes()).hexdigest(),
        "audio_devices_opened": False,
        "live_session": live_events(),
        "command_cases": cases,
        "command_case_failures": sum(case["expected"] != case["actual"] for case in cases),
        "reference_probe": None if args.commands_only else reference_probe(),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
