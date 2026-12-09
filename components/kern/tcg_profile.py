"""Opt-in emulator experiment. Compact model source is lowered to the existing SIS."""

import json
import os
from pathlib import Path
import stat
import sys
import time

from formula import lower

TOTAL_SECONDS = 1200
FIRST_PROGRESS_SECONDS = 300
STALL_SECONDS = 150
EVALUATION_PROFILES = {"tcg-evaluation", "tcg-standard-evaluation"}
SYSTEM = """Make a working worksheet as [title,inputs,results]. Each input is [label,default]; variables a,b,c,... name them in order. Each result is [label,formula]; refer to earlier results as r1,r2. Preserve requested labels and defaults. Use + - * / == min max concat select. Example: ["Shift pay",[["Hours",4],["Rate",7]],[["Pay","a*b"]]]. Return null if impossible."""
LIST_INSTRUCTIONS = (" A numeric-list input uses [label,[numbers]], up to 32 numbers. "
                     "Use sum(a), mean(a), count(a), scale(a,b), filter_at_least(a,b). "
                     "mean needs a nonempty list.")
PREFIX = r'''
root ::= sheet | "null"
sheet ::= "[" ws label comma "[" ws field (comma field){0,15} ws "]" comma "[" ws result (comma result){0,15} ws "]" ws "]"
field ::= "[" ws label comma (number | string | "true" | "false") ws "]"
result ::= "[" ws label comma "\"" calc "\"" ws "]"
'''


def packaged(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
    except FileNotFoundError:
        return "standard"
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_size > 16384 or info.st_mode & 0o022
                or (Path(path).parent == Path("/usr/share/neinos-kern") and info.st_uid != 0)):
            raise ValueError("unsafe synthesis profile metadata")
        record = json.loads(os.read(fd, 16385))
        if not isinstance(record, dict):
            raise ValueError("invalid synthesis profile metadata")
        value = record.get("synthesis_profile", "standard")
        if value not in ("standard", "compact") and value not in EVALUATION_PROFILES:
            raise ValueError("unknown packaged synthesis profile")
        return value
    finally:
        os.close(fd)


def grammar(whole, *, collections=False):
    # Reuse the production lexical and arithmetic rules; positional identifiers cost fewer tokens.
    rules = whole[whole.index("calc ::="):whole.index("input-id ::=")]
    rules = rules[:rules.index("ref ::=")] + 'ref ::= [a-p] | "r" [1-9] [0-9]?\n'
    prefix = PREFIX.replace("(number | string", "(number-list | number | string") if collections else PREFIX
    return prefix + rules + whole[whole.index("label ::="):]


def compile_sheet(data, *, collections=False):
    if (type(data) is not list or len(data) != 3 or type(data[1]) is not list or type(data[2]) is not list
            or not 1 <= len(data[1]) <= 16 or not 1 <= len(data[2]) <= 16):
        raise ValueError("expected a title, input list and result list")
    title, inputs, results = data
    fields, outputs = [], []
    kinds = {int: "number", float: "number", str: "text", bool: "boolean"}
    if collections:
        kinds[list] = "number_list"
    for index, pair in enumerate(inputs):
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("an input needs a label and default")
        label, value = pair
        if type(value) not in kinds:
            raise ValueError("unsupported input value")
        fields.append({"id": chr(ord("a") + index), "label": label, "kind": kinds[type(value)], "default": value})
    for index, pair in enumerate(results, 1):
        if type(pair) is not list or len(pair) != 2:
            raise ValueError("a result needs a label and formula")
        outputs.append({"id": f"r{index}", "label": pair[0], "formula": pair[1]})
    return lower({"version": 1, "title": title, "fields": fields, "outputs": outputs}, collections=collections)


class Progress:
    """Only increased server counts or newly emitted content extend the idle watchdog."""
    def __init__(self, stats):
        self.started = self.last = self.reported = time.monotonic()
        self.moved = False
        self.prompt = self.predicted = self.chunks = 0
        self.stats = stats
        self.stats.setdefault("tcg_progress", [])
        self.record("submitted")

    def record(self, phase):
        now = time.monotonic()
        row = {"phase": phase, "seconds": round(now - self.started, 2), "prompt_processed": self.prompt,
               "predicted_tokens": self.predicted, "content_chunks": self.chunks}
        self.stats["tcg_progress"].append(row)
        print("KERN " + self.stats.get("profile", "tcg-evaluation") + " " + json.dumps(row, separators=(",", ":")), file=sys.stderr, flush=True)
        self.reported = now

    def observe(self, packet, content):
        progress = packet.get("prompt_progress") or {}
        timings = packet.get("timings") or {}
        if type(progress) is not dict or type(timings) is not dict:
            raise ValueError("invalid stream progress counters")
        processed = progress.get("processed", 0)
        predicted = timings.get("predicted_n", 0)
        pm = type(processed) is int and self.prompt < processed <= 2048
        gen = type(predicted) is int and self.predicted < predicted <= 768
        if not (pm or gen or content):
            return
        now = time.monotonic()
        first = not self.moved
        self.moved = True
        self.last = now
        if pm:
            self.prompt = processed
        if gen:
            self.predicted = predicted
        if content:
            self.chunks += 1
        if first or (content and self.chunks == 1) or now - self.reported >= 15:
            self.record("generating" if content or gen else "prefill")

    def stalled(self):
        return time.monotonic() - self.last > (STALL_SECONDS if self.moved else FIRST_PROGRESS_SECONDS)


def read_stream(response, progress):
    text = []
    size = events = wire_bytes = 0
    finish = None
    usage = {}
    while True:
        line = response.readline(16385)
        if not line:
            break
        wire_bytes += len(line)
        if wire_bytes > 1024 * 1024:
            raise ValueError("model stream exceeds its framing limit")
        if len(line) > 16384:
            raise ValueError("model stream event exceeds its limit")
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            break
        events += 1
        if events > 2048:
            raise ValueError("too many stream events")
        packet = json.loads(data)
        if type(packet) is not dict:
            raise ValueError("invalid stream packet")
        choices = packet.get("choices") or []
        if type(choices) is not list:
            raise ValueError("invalid stream choices")
        choice = choices[0] if choices else {}
        if type(choice) is not dict or type(choice.get("delta") or {}) is not dict:
            raise ValueError("invalid streamed choice")
        part = (choice.get("delta") or {}).get("content") or ""
        if type(part) is not str:
            raise ValueError("invalid streamed content")
        size += len(part.encode())
        if size > 65536:
            raise ValueError("generated text exceeds its size limit")
        progress.observe(packet, part)
        text.append(part)
        finish = choice.get("finish_reason") or finish
        usage = packet.get("usage") or usage
    progress.record("stream-ended")
    return {"choices": [{"finish_reason": finish, "message": {"content": "".join(text)}}], "usage": usage}
