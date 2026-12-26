"""Static serializer for the release's messages and tool schemas.

No model code, retrieved chat template, or archived command is executed.
Inputs are plain strings, JSON data and a public tokenizer vocabulary.
"""

import json
import re
from dataclasses import dataclass
from functools import lru_cache

from tokenizers import Tokenizer

START = "<|im_start|>"
END = "<|im_end|>"
HEADER = START + "assistant\n"


def value(x):
    return json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else str(x)


def extras(fields, already):
    return "".join(
        f"\n<{k}>{value(v)}</{k}>" for k, v in fields.items() if k not in already
    )


def instructions(root):
    # Only the literal, invariant prose at the bottom of the pinned tools
    # definition is read from the file. No dynamic template evaluation.
    template = json.loads((root / "tokenizer_config.json").read_text())["chat_template"]
    after = template.split(r'"\n</tools>"', 1)[1]
    trailer = re.search(r"\{\{- '([^']+)' \}\}", after)[1].replace(r"\n", "\n")
    assert trailer.endswith("</IMPORTANT>")
    tools = json.loads((root / "tools.json").read_text())
    result = "\n\n# Tools\n\nYou have access to the following functions:\n\n<tools>"
    for tool in tools:
        f = tool["function"]
        result += "\n<function>\n<name>" + f["name"] + "</name>"
        if "description" in f:
            result += "\n<description>" + f["description"].strip() + "</description>"
        result += "\n<parameters>"
        params = f.get("parameters", {})
        for name, fields in params.get("properties", {}).items():
            result += "\n<parameter>\n<name>" + name + "</name>"
            for tag in ("type", "description"):
                if tag in fields:
                    result += f"\n<{tag}>{value(fields[tag]).strip()}</{tag}>"
            result += extras(fields, {"name", "type", "description"}) + "\n</parameter>"
        result += extras(params, {"type", "properties"}) + "\n</parameters>"
        result += extras(f, {"name", "description", "parameters"}) + "\n</function>"
    return result + "\n</tools>" + trailer


def assistant(m):
    # Return the assistant's generated part, excluding the prompt's header.
    content = m["content"] or ""
    calls = m.get("tool_calls") or []
    if not calls:
        return content + END
    text = START + "assistant"
    if content.strip():
        text += "\n" + content.strip() + "\n"
    for call in calls:
        f = call["function"]
        text += "\n<tool_call>\n<function=" + f["name"] + ">\n"
        args = json.loads(f["arguments"])
        for key, val in args.items():
            text += f"<parameter={key}>\n{value(val)}\n</parameter>\n"
        text += "</function>\n</tool_call>"
    assert text.startswith(HEADER)
    return text[len(HEADER) :] + END


def observation(contents):
    return (
        START
        + "user\n"
        + "".join("<tool_response>\n" + c + "\n</tool_response>\n" for c in contents)
        + END
        + "\n"
    )


def inputs(messages, tools):
    rendered = []
    grouped = []
    for msg in messages:
        role = msg["role"]
        if role == "tool":
            grouped.append(msg["content"] or "")
            continue
        if grouped:
            rendered.append(observation(grouped))
            grouped = []
        assert role in ("user", "system")
        extra = tools if role == "system" else ""
        rendered.append(START + role + "\n" + msg["content"] + extra + END + "\n")
    if grouped:
        rendered.append(observation(grouped))
    return rendered


@dataclass(frozen=True)
class Turn:
    index: int
    prelude: int
    completion: int
    history: int  # Retained assistant message, including header and final newline.


@dataclass(frozen=True)
class Ledger:
    fresh: int
    cached: int
    output: int
    calls: int

    def units10(self, read10=1, output10=40):
        return self.fresh * 10 + self.cached * read10 + self.output * output10


class Counter:
    def __init__(self, root):
        self.encoder = Tokenizer.from_file(str(root / "tokenizer.json")).compile()
        self.tools = instructions(root)
        self.prompt_tail = len(self.encoder.encode(HEADER))
        self.count_small = lru_cache(maxsize=4096)(self._count)

    def _count(self, string):
        return len(self.encoder.encode(string))

    def count(self, string):
        return self.count_small(string) if len(string) < 32768 else self._count(string)

    def obs(self, content):
        return self.count(observation([content]))

    def turns(self, messages, verify=False):
        start = 0
        transcript = ""
        tokens = 0
        assert messages[0]["role"] == "system"
        for index, msg in enumerate(messages):
            if msg["role"] != "assistant":
                continue
            prelude = inputs(messages[start:index], self.tools)
            generated = assistant(msg)
            before = sum(self.count(part) for part in prelude)
            # Full prefixes end at an atomic special token plus newline.
            # Count the retained version separately from generated content.
            history = HEADER + generated + "\n"
            stored = self.count(history)
            completed = self.count(generated)
            # These messages have an atomic stop token, then an inserted LF.
            # The next prompt can therefore reuse this one's complete prefix.
            assert stored == self.prompt_tail + completed + 1
            if verify:
                transcript += "".join(prelude)
                assert (
                    self.count(transcript + HEADER)
                    == tokens + before + self.prompt_tail
                )
                transcript += history
                tokens += before + stored
                assert self.count(transcript) == tokens
            yield Turn(index, before, completed, stored)
            start = index + 1


def price(turns, header_tokens, overrides=None, skip=()):
    """All previous prompts stay warm. Repricing cached at 1 gives cold traffic."""
    total = output = history = calls = last = 0
    overrides = overrides or {}
    for t in turns:
        if t.index in skip:
            continue
        history += overrides.get(t.index, t.prelude)
        last = history + header_tokens
        total += last
        output += t.completion
        calls += 1
        history += t.history
    return Ledger(last, total - last, output, calls)
