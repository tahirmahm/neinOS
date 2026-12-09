"""Generate one candidate SIS program using pinned local weights and constrained sampling."""

from contextlib import contextmanager
import http.client
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

import remote_provider
import tcg_profile
from engine import Graph, check_value
from formula import lower
from models import HERE, ModelError, ModelManager, lock

GRAMMAR = (HERE / "models/sis-v1.gbnf").read_text()
SYSTEM = """Compile the user's request into an interactive worksheet. Use each specified value as an editable field with id in_name, the user's label, kind (number/text/boolean), and default. Keep quoted labels and titles exactly. Results have an id out_name, label and formula string. In formulas refer to input ids verbatim. Use parentheses and +, -, *, /, ==, min(a,b), max(a,b), concat(text,text) or select(condition,yes,no). A formula may reference a previously declared result. Put all stages of a calculation in a single formula when one result is requested. Return null if a worksheet cannot do what was requested.
Example for "hours for two shifts of 6 days at 4 hours a day": {"version":1,"title":"Work schedule","fields":[{"id":"in_days","label":"Days","kind":"number","default":6},{"id":"in_hours","label":"Hours per day","kind":"number","default":4}],"outputs":[{"id":"out_hours","label":"Both shifts","formula":"2 * in_days * in_hours"}]}"""
# Keep the measured scalar prompts and grammar intact. A collection request
# adds a closed set of bounded numeric operations to the same compiler.
LIST_GRAMMAR = (GRAMMAR.replace("field-value ::= ", "field-value ::= list-field-value | ", 1)
                .replace("call ::= ", "call ::= list-call | ", 1)
                + "\n" + (HERE / "models/number-lists.gbnf").read_text())
LIST_INSTRUCTIONS = (" For an editable numeric collection use kind number_list with a JSON array default of "
                     "0 to 32 numbers. Valid functions are sum(xs), mean(xs), count(xs), scale(xs,k) and "
                     "filter_at_least(xs,k). The last two return lists. mean needs a nonempty list.")
LIST_REQUEST = re.compile(r"\b(?:(?:numeric|number|editable number)\s+(?:lists?|arrays?|series)|"
                          r"(?:list|array|series)\s+of\s+numbers)\b", re.IGNORECASE)
LIST_NOUN = re.compile(r"\b(?:lists?|arrays?|series)\b", re.IGNORECASE)


def _has_numeric_array(prompt):
    decoder = json.JSONDecoder()
    offset = 0
    while (start := prompt.find("[", offset)) != -1:
        try:
            candidate, offset = decoder.raw_decode(prompt, start)
        except (ValueError, RecursionError):
            offset = start + 1
            continue
        try:
            check_value("number_list", candidate)
            return True
        except ValueError:
            continue
    return False



def _want_lists(prompt, requested):
    if requested is not None and type(requested) is not bool:
        raise SynthesisError("the numeric collection choice must be a boolean")
    if requested is not None:
        return requested
    if type(prompt) is not str or len(prompt) > MAX_PROMPT_BYTES:
        return False
    return bool(LIST_REQUEST.search(prompt) or (LIST_NOUN.search(prompt) and _has_numeric_array(prompt)))


def _lower_scalar(candidate):
    return lower(candidate, collections=False)


MAX_PROMPT_BYTES = 1024
MAX_REPLY_BYTES = 65536
MAX_TOKENS = 768
TOTAL_SECONDS = 360
START_SECONDS = 90
DEADLINE_MESSAGE = "The synthesis time limit expired before a worksheet was ready. Try a shorter request or choose another model."


class SynthesisError(RuntimeError):
    """Displayable synthesis failure. No Objective has been stored."""


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def request(path, route, timeout, body=None, progress=None):
    connection = UnixConnection(path, timeout)
    try:
        if body is None:
            connection.request("GET", route)
        else:
            connection.request("POST", route, json.dumps(body).encode(), {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise SynthesisError(f"The local model returned HTTP {response.status}. Try a shorter request.")
        if progress is not None:
            return tcg_profile.read_stream(response, progress)
        data = response.read(MAX_REPLY_BYTES + 1)
        if len(data) > MAX_REPLY_BYTES:
            raise SynthesisError("The local model response exceeded its limit.")
        return json.loads(data)
    finally:
        connection.close()


def admission(model):
    memory = {line.split(":")[0]: int(line.split()[1]) * 1024
              for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith(("MemTotal:", "MemAvailable:"))}
    if not model["automatic"] and memory["MemTotal"] < 6 * 1024 ** 3:
        raise ModelError("The 4B model needs a larger machine with at least 6 GiB of RAM. Select a smaller model.")
    if memory["MemAvailable"] < model["bytes"] + 640 * 1024 ** 2:
        raise ModelError("There is too little available memory to synthesize. Close other models or select a smaller one.")


def rss_kib(child):
    try:
        info = Path(f"/proc/{child.pid}/status").read_text().splitlines()
        return int(next(line for line in info if line.startswith("VmHWM:")).split()[1])
    except (OSError, StopIteration, ValueError):
        return None


@contextmanager
def session(manager, model_fd, metrics, deadline, cancelled=None, diagnostics=False, experiment=None):
    if not manager.runtime.is_file() or not os.access(manager.runtime, os.X_OK):
        raise ModelError("The KERN local inference runtime is missing. Install the packaged llama.cpp runtime.")
    # Short Linux socket paths, a fresh mode-0700 directory and no inherited provider/tool settings.
    with tempfile.TemporaryDirectory(prefix="kern-model-", dir="/tmp") as directory:
        path = Path(directory) / "inference.sock"
        threads = str(min(3, len(os.sched_getaffinity(0))))
        metrics["threads"] = int(threads)
        # EC1 reported its first prefill counter only after 128 tokens on the slow guest.
        batch = "64" if metrics.get("profile") == "adaptive" else "128"
        flags = ["--host", str(path), "--model", f"/proc/self/fd/{model_fd}",
                 "--alias", "kern", "--offline", "--threads", threads, "--threads-batch", threads,
                 "--poll", "0", "--poll-batch", "0",
                 "--parallel", "1", "--ctx-size", "2048", "--batch-size", batch, "--ubatch-size", "64",
                 "--n-gpu-layers", "0", "--cache-ram", "0", "--ctx-checkpoints", "0",
                 "--no-repack", "--no-warmup", "--no-cache-prompt", "--reasoning", "off",
                 "--no-webui", "--no-webui-mcp-proxy", "--no-slots", "--threads-http", "2"]
        if diagnostics:
            flags += ["--verbosity", "4"]
        child = subprocess.Popen([sys.executable, "-I", str(HERE / "model_runner.py"),
                                  str(os.getpid()), str(manager.runtime), *flags],
                                 pass_fds=(model_fd,), cwd=manager.runtime.parent,
                                 env={"PATH": "/usr/bin:/bin", "HOME": directory, "LANG": "C.UTF-8"},
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE if diagnostics else subprocess.DEVNULL)

        def read_allocations():
            # Keep numerical buffer sizes only. Prompts and provider logs are never persisted.
            pattern = re.compile(rb"(model|output|KV|RS|compute) buffer size =\s+([0-9.]+) MiB")
            buffers = metrics["buffers_mib"] = {}
            with child.stderr:
                for line in child.stderr:
                    match = pattern.search(line)
                    if match:
                        buffers[match[1].decode()] = float(match[2])

        log_reader = None
        if diagnostics:
            log_reader = threading.Thread(target=read_allocations, daemon=True)
            log_reader.start()

        # A stuck response or a peer sending one byte per read must still meet the wall-clock budget.
        finished = threading.Event()
        stopped = threading.Event()
        stalled = threading.Event()
        expired = threading.Event()

        def watch():
            while not finished.wait(0.25):
                try:
                    interrupted = (cancelled and cancelled()) or manager.selected() != metrics["model_id"]
                except (OSError, ModelError):
                    interrupted = True
                if interrupted:
                    stopped.set()
                    child.kill()
                    return
                progress = experiment.get("progress") if experiment is not None else None
                if progress and metrics.get("profile") in tcg_profile.WATCHED_PROFILES and progress.stalled():
                    stalled.set()
                if time.monotonic() >= deadline:
                    expired.set()
                if stalled.is_set() or expired.is_set():
                    metrics["peak_model_rss_kib"] = rss_kib(child)
                    child.kill()
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        start = time.monotonic()
        try:
            while time.monotonic() < min(start + START_SECONDS, deadline):
                if child.poll() is not None:
                    raise SynthesisError("The local model could not start. Check available memory and the packaged runtime.")
                try:
                    if request(path, "/health", 1).get("status") == "ok":
                        break
                except (OSError, http.client.HTTPException, SynthesisError, ValueError):
                    pass
                time.sleep(0.1)
            else:
                raise SynthesisError("The local model took too long to start. Try a smaller model.")
            metrics["start_seconds"] = round(time.monotonic() - start, 3)
            yield path
        finally:
            metrics["peak_model_rss_kib"] = rss_kib(child) or metrics.get("peak_model_rss_kib")
            finished.set()
            watcher.join()
            child.terminate()
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            if log_reader:
                log_reader.join()
            metrics["child_reaped"] = child.returncode is not None
            if experiment is not None:
                summary = {k: metrics.get(k) for k in ("model_id", "verify_seconds", "start_seconds", "peak_model_rss_kib",
                                                        "buffers_mib", "attempts", "child_reaped", "threads")}
                print("KERN " + metrics["profile"] + " outcome " + json.dumps(summary, separators=(",", ":")), file=sys.stderr, flush=True)
            if expired.is_set():
                raise SynthesisError(DEADLINE_MESSAGE)
            if stalled.is_set():
                raise SynthesisError("The emulator stopped reporting model progress. The experimental request timed out.")
            if stopped.is_set():
                raise SynthesisError("Model synthesis cancelled.")


def completion(path, messages, deadline, attempt, grammar, check, measurement=None, remote_send=None):
    body = {"model": "kern", "messages": messages, "grammar": grammar,
            "chat_template_kwargs": {"enable_thinking": False}, "temperature": 0.0 if attempt == 1 else 0.2,
            "seed": 41 + attempt, "max_tokens": MAX_TOKENS, "stream": False}
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise SynthesisError(DEADLINE_MESSAGE)
    result = remote_send(body) if remote_send else request(path, "/v1/chat/completions", remaining, body)
    choice = result["choices"][0]
    if measurement is not None:
        measurement["tokens"] = result.get("usage", {})
    if choice.get("finish_reason") == "length":
        raise ValueError("the candidate exceeded the output token limit")
    if choice.get("finish_reason") != "stop":
        raise SynthesisError("The model ended generation without a complete response. Try a shorter request or choose another model.")
    candidate = json.loads(choice["message"]["content"])
    if measurement is not None:
        measurement["candidate"] = candidate
    if candidate is None:
        raise SynthesisError("This request is outside the worksheet instruction set. Describe editable inputs and a calculation.")
    return check(candidate)


@contextmanager
def _target(manager, stats, start, deadline, cancelled, diagnostics, report):
    if manager.selected() == remote_provider.REMOTE:
        profile = manager.remote_profile()
        if profile is None:
            raise ModelError("The selected remote profile is missing. Configure a provider in KERN Models.")
        deadline = min(deadline, start + remote_provider.MAX_SECONDS)
        stats.update(provider="remote", model_id=profile["model"])

        def send(body):
            def stopped():
                return (cancelled and cancelled()) or manager.selected() != remote_provider.REMOTE
            return remote_provider.send(profile, {**body, "model": profile["model"]}, deadline, stopped)

        yield None, send, deadline
        return
    try:
        profile = tcg_profile.packaged(HERE / "release.json")
    except (OSError, ValueError, RecursionError):
        raise ModelError("The packaged synthesis profile is invalid. Check the installed release metadata.") from None
    stats["profile"] = profile
    streaming = profile == "compact" or profile in tcg_profile.WATCHED_PROFILES
    # Reading weights retains the interactive limit; only productive generation gets a longer budget.
    report("verifying")
    with manager.verified(deadline=deadline, cancelled=cancelled) as (model, stream):
        stats.update(provider="local", model_id=model["id"], model_sha256=model["sha256"],
                     verify_seconds=round(time.monotonic() - start, 3))
        admission(model)
        if cancelled and cancelled():
            raise SynthesisError("Model synthesis cancelled.")
        experiment = {} if streaming else None
        if profile in tcg_profile.WATCHED_PROFILES:
            deadline = start + tcg_profile.TOTAL_SECONDS
        report("loading")
        with session(manager, stream.fileno(), stats, deadline, cancelled, diagnostics or streaming, experiment) as path:
            def stream_reply(body):
                progress = experiment["progress"] = tcg_profile.Progress(stats, report)
                settings = {**body, "stream": True, "return_progress": True, "timings_per_token": True,
                            "stream_options": {"include_usage": True}}
                return request(path, "/v1/chat/completions", max(0.01, deadline - time.monotonic()), settings, progress)
            yield path, stream_reply if streaming else None, deadline


def _generate(prompt, system, grammar, check, manager, metrics, cancelled, progress=None):
    if (type(prompt) is not str or not prompt.strip() or len(prompt) > MAX_PROMPT_BYTES
            or len(prompt.encode("utf-8", "surrogatepass")) > MAX_PROMPT_BYTES
            or any(0xd800 <= ord(char) <= 0xdfff for char in prompt)):
        raise SynthesisError(f"Enter a worksheet request of 1–{MAX_PROMPT_BYTES} UTF-8 bytes.")
    manager = manager or ModelManager()
    stats = {} if metrics is None else metrics
    start = time.monotonic()
    deadline = start + TOTAL_SECONDS
    attempt = 0

    def report(phase, **counters):
        if progress is not None:
            progress({"phase": phase, "attempt": attempt, **counters})

    try:
        with lock(manager.config / "synthesis.lock", "Another Objective is being generated. Wait for it to finish."):
            with _target(manager, stats, start, deadline, cancelled, metrics is not None, report) as (path, send, deadline):
                if stats.get("profile") in ("adaptive", "compact", "tcg-evaluation") and check in (lower, _lower_scalar):
                    lists = check is lower
                    system = tcg_profile.SYSTEM + (tcg_profile.LIST_INSTRUCTIONS if lists else "")
                    grammar = tcg_profile.grammar(grammar, collections=lists)
                    check = lambda candidate: tcg_profile.compile_sheet(candidate, collections=lists)
                messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
                is_remote = stats.get("provider") == "remote"
                calls = stats["calls"] = []
                for attempt in (1, 2):
                    if cancelled and cancelled():
                        raise SynthesisError("Model synthesis cancelled.")
                    stats["attempts"] = attempt
                    report("remote" if is_remote else "submitted")
                    measurement = {"attempt": attempt}
                    calls.append(measurement)
                    began = time.monotonic()
                    try:
                        return completion(path, messages, deadline, attempt, grammar, check,
                                          measurement if metrics is not None and not is_remote else None, send)
                    except (ValueError, KeyError, TypeError, IndexError, RecursionError) as exc:
                        detail = "invalid candidate structure or graph" if is_remote else str(exc)[:160]
                        if time.monotonic() >= deadline:
                            raise SynthesisError(DEADLINE_MESSAGE) from None
                        measurement["validation_error"] = detail
                        if attempt == 2:
                            raise SynthesisError("The selected model produced two invalid candidates. Simplify the calculation or choose another model.") from None
                        # Only the validator's short error crosses back; never execute or trust model-proposed actions.
                        messages.append({"role": "user", "content": f"Regenerate the whole worksheet. Fix this validation problem: {detail}"})
                    finally:
                        measurement["seconds"] = round(time.monotonic() - began, 3)
    except (ModelError, remote_provider.RemoteError, OSError, http.client.HTTPException) as exc:
        if isinstance(exc, (ModelError, remote_provider.RemoteError)):
            raise SynthesisError(str(exc)) from None
        if time.monotonic() >= deadline or isinstance(exc, TimeoutError):
            raise SynthesisError(DEADLINE_MESSAGE) from None
        if isinstance(exc, tcg_profile.InterruptedStream):
            raise SynthesisError("The model stream ended before the complete response arrived. Retry or choose another model.") from None
        raise SynthesisError("The local model connection ended or timed out. Check memory or select a smaller model.") from exc
    finally:
        stats["total_seconds"] = round(time.monotonic() - start, 3)


def synthesize(prompt, *, manager=None, metrics=None, cancelled=None, collections=None, progress=None):
    """Return a validated SIS candidate. No persisted state is modified by generation."""
    if _want_lists(prompt, collections):
        return _generate(prompt, SYSTEM + LIST_INSTRUCTIONS, LIST_GRAMMAR, lower, manager, metrics, cancelled, progress)
    return _generate(prompt, SYSTEM, GRAMMAR, _lower_scalar, manager, metrics, cancelled, progress)


def synthesize_patch(prompt, base_program, *, manager=None, metrics=None, cancelled=None, collections=None, progress=None):
    """Propose only new fields and outputs, preserving all bindings in the validated base."""
    graph = Graph(base_program)
    # Share interface names and types only. Existing definitions and values are not part of the task.
    ports = {node["id"]: {"label": node["label"], "type": graph.kinds[node["id"]]}
             for node in base_program["fields"] + base_program["outputs"]}
    context = json.dumps(ports, ensure_ascii=False, separators=(",", ":"))
    if len(context.encode()) > 2600:
        raise SynthesisError("This worksheet's port list exceeds the local model context available for extensions.")
    epoch = 1
    while any(name.startswith((f"in_ext{epoch}_", f"out_ext{epoch}_")) for name in ports):
        epoch += 1
    in_prefix, out_prefix = f"in_ext{epoch}_", f"out_ext{epoch}_"
    system = f"""Add a calculation to an existing worksheet. You have read-only access to the named ports listed below. Use their exact names as variables in your new formula. The fields list contains ONLY additional user-editable inputs explicitly requested in this change. A field uses an id beginning {in_prefix}, label, kind (number/text/boolean), and default. Use an empty fields list when no new input is needed. The outputs list contains ONLY new results with id beginning {out_prefix}, label, and formula. Compose +, -, *, /, ==, min, max, concat and select(condition,yes,no) over port names. Return null if impossible.
Example: with an existing out_pay port, adding a bonus starting at 5 and showing increased pay yields {{"fields":[{{"id":"{in_prefix}bonus","label":"Bonus","kind":"number","default":5}}],"outputs":[{{"id":"{out_prefix}pay","label":"Increased pay","formula":"out_pay + {in_prefix}bonus"}}]}}.
Existing read-only variables: """ + context
    lists = _want_lists(prompt, collections) or "number_list" in graph.kinds.values()
    if lists:
        system += LIST_INSTRUCTIONS
    source_grammar = LIST_GRAMMAR if lists else GRAMMAR
    existing = " | ".join(json.dumps(port) for port in ports)
    grammar = (source_grammar.replace("root ::= program", "root ::= patch")
               .replace("in_", in_prefix).replace("out_", out_prefix)
               .replace("{0,27}", f"{{0,{30 - len(in_prefix)}}}")
               .replace("{0,26}", f"{{0,{30 - len(out_prefix)}}}")
               .replace("ref ::= ", f"ref ::= {existing} | ", 1))

    def check(patch):
        return lower(patch, base_program, collections=lists)

    return _generate(prompt, system, grammar, check, manager, metrics, cancelled, progress)
