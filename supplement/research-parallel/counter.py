"""Count structural candidates and test exact observations on a local ATIF split.

This reader has no script evaluator, subprocess API, network or write access.
Only aggregate counts and a digest of the ordered inputs leave the reader.
"""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from literal import lower

HERE = Path(__file__).resolve().parent
FRONTIER = HERE.parent / "research-frontier"
SYSTEMS = ("claude-sonnet-5-6", "claude-opus-5-6", "gpt-6.3-astra")
PROFILES = ("strict", "with_target_steps")
PREDICTORS = ("earlier_step", "earlier_trial", "agreement")
N_TASKS = {"dev": 11, "test": 40}


def encode(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(v):
    return sha256(encode(v).encode()).hexdigest()


def without_reasoning(record):
    return {k: record[k] for k in record if k != "reasoning_content"}


def normalized(name):
    return (name or "").removeprefix("openai/").removeprefix("anthropic/")


def identify(trajectory, model):
    steps = [s for s in trajectory["steps"] if s.get("source") == "agent"]
    labels = {normalized(s.get("model_name")) for s in steps if s.get("model_name")}
    header = normalized(trajectory["agent"].get("model_name"))
    if header == model and labels == {model}:
        return "consistent", steps
    target = [s for s in steps if normalized(s.get("model_name")) == model]
    return ("other_with_target" if target else "other"), target


def text_observation(result):
    """Only complete typed text results can enter the memo."""
    if not result or not isinstance(result.get("content"), str):
        return
    extra = result.get("extra") or {}
    md = extra.get("tool_result_metadata") or {}
    if (
        extra.get("tool_result_is_error")
        or not isinstance(md, dict)
        or md.get("is_error")
    ):
        return
    item = md.get("tool_use_result") or {}
    if not isinstance(item, dict) or item.get("type") != "text":
        return
    f = item.get("file") or {}
    if not isinstance(f, dict) or not isinstance(f.get("content"), str):
        return
    if not {"filePath", "startLine", "numLines", "totalLines"} <= f.keys():
        return
    return digest(result["content"]), digest([item, extra.get("tool_result_is_error")])


class Replay:
    """One task, directory label and inclusion rule. Never mix tasks."""

    def __init__(self):
        self.commands = set()
        self.bodies = set()
        self.history = {}
        self.s = Counter()

    def predict(self, step, key):
        earlier = self.history.get(key, [])
        choices = {}
        if key in step:
            choices["earlier_step"] = step[key]
        if earlier:
            choices["earlier_trial"] = earlier[-1]
        if len(earlier) >= 2 and len(set(earlier)) == 1:
            choices["agreement"] = earlier[0]
        return choices

    def read(self, args, previous, current, result):
        self.s["read_calls"] += 1
        key = digest(args)
        guesses = self.predict(previous, key)
        observation = text_observation(result)
        for name, value in guesses.items():
            self.s[name] += 1
            self.s[name + "_different"] += value != observation
            self.s[name + "_unverifiable"] += observation is None
            if isinstance((result or {}).get("content"), str):
                self.s[name + "_visible_different"] += value[0] != digest(
                    result["content"]
                )
            else:
                self.s[name + "_no_reply"] += 1
        if observation is not None:
            self.s["text_results"] += 1
            current[key] = observation

    def write(self, cmd, args, result):
        self.s["shell"] += 1
        if args.get("run_in_background") or args.get("tty"):
            return
        choice = lower(cmd)
        if choice is None:
            return
        self.s["extended"] += 1
        if choice.sep:
            self.s["cd_and" if choice.sep == "&&" else "cd_sequence"] += 1
            return
        self.s["direct"] += 1
        self.s["append"] += choice.op == ">>"
        self.s["continued"] += bool(choice.suffix.strip())
        n = len(choice.body.encode())
        self.s["body_bytes"] += n
        self.s["input_bytes"] += len(cmd.encode())
        self.s["changed_bytes"] += len(choice.rewrite().encode())
        self.s["small"] += n <= 8192
        for label, seen, text in (
            ("command_hits", self.commands, cmd),
            ("body_hits", self.bodies, choice.body),
        ):
            k = digest(text)
            self.s[label] += k in seen
            seen.add(k)
        if result is None:
            self.s["missing_result"] += 1
        elif (result.get("extra") or {}).get("tool_result_is_error"):
            self.s["flagged_error"] += 1
        else:
            self.s["unflagged"] += 1

    def trial(self, steps):
        self.s["trials"] += 1
        direct = self.s["direct"]
        extended = self.s["extended"]
        previous = {}
        for step in steps:
            results = (step.get("observation") or {}).get("results") or []
            lookup = {}
            for r in results:
                k = r.get("source_call_id")
                lookup[k] = r if k not in lookup else None
            current = {}
            for item in step.get("tool_calls") or []:
                self.s["tools"] += 1
                name = item.get("function_name")
                args = item.get("arguments")
                if not isinstance(args, dict):
                    args = {}
                result = lookup.get(item.get("tool_call_id"))
                if name in ("Bash", "exec_command"):
                    cmd = args.get("command" if name == "Bash" else "cmd")
                    self.write(cmd, args, result)
                elif name == "Read" and args:
                    self.read(args, previous, current, result)
            previous.update(current)
        for key, value in previous.items():
            self.history.setdefault(key, []).append(value)
        self.s["direct_trials"] += self.s["direct"] > direct
        self.s["extended_trials"] += self.s["extended"] > extended


def tasks(split):
    all_tasks = (FRONTIER / "tasks.txt").read_text().splitlines()
    ordered = sorted(
        all_tasks, key=lambda t: sha256(("frontier-261226/" + t).encode()).hexdigest()
    )
    selected = (FRONTIER / (split + ".txt")).read_text().splitlines()
    assert len(selected) == N_TASKS[split]
    assert selected == (ordered[:11] if split == "dev" else ordered[11:])
    return selected


def collect(root, split):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    selected = tasks(split)
    mapping = json.loads((root / (split + "-map.json")).read_bytes())
    assert Counter(mapping.values()) == {k: 15 for k in selected}
    used = set()
    rows = []
    for model in SYSTEMS:
        groups = {k: [] for k in selected}
        for f in sorted((root / "atif" / split / model).glob("*.json")):
            if f.stem in used or f.stem not in mapping:
                raise ValueError("Repeated or unexpected trial")
            used.add(f.stem)
            groups[mapping[f.stem]].append(f)
        for rank, task in enumerate(selected, 1):
            observed = Counter(scheduled=5)
            policies = {k: Replay() for k in PROFILES}
            files = groups[task]
            assert len(files) <= 5
            observed["missing"] = 5 - len(files)
            hashes = []
            for f in files:
                payload = f.read_bytes()
                hashes.append(sha256(payload).hexdigest())
                try:
                    trajectory = json.loads(payload, object_hook=without_reasoning)
                    label, steps = identify(trajectory, model)
                except (json.JSONDecodeError, UnicodeError, KeyError):
                    observed["invalid"] += 1
                    continue
                observed[label] += 1
                if label == "consistent":
                    policies["strict"].trial(steps)
                if steps:
                    policies["with_target_steps"].trial(steps)
            rows.append(
                {
                    "model": model,
                    "rank": rank,
                    "inputs_sha256": digest(hashes),
                    "counts": dict(observed),
                    **{k: dict(agent.s) for k, agent in policies.items()},
                }
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=N_TASKS)
    args = parser.parse_args()
    for entry in collect(args.root, args.split):
        print(encode(entry))
