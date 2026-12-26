"""Count tool requests in one existing, single-prompt Claude Code stream.

Read CLI stream-json output from stdin. Print only fixed counters. No model
calls, configuration changes, input text, tool arguments or individual IDs.
Use a separate external test to determine whether the repair passed.
"""
import json
import sys

# Names outside these categories are combined. Never echo a supplied name.
CATEGORIES = ("Bash", "Edit", "Grep", "Read", "TaskStop", "ToolSearch", "Write")


def require(condition):
    if not condition:
        raise ValueError("unsupported or incomplete event stream")


def unique_pairs(items):
    obj = {}
    for key, value in items:
        require(key not in obj)
        obj[key] = value
    return obj


def nonfinite(_):
    raise ValueError("invalid number")


def read_events(lines):
    for line in lines:
        if line.strip():
            yield json.loads(line, object_pairs_hook=unique_pairs, parse_constant=nonfinite)


def counts(events):
    started = False
    turns = None
    session = None
    reported = set()
    repeats = 0
    size = None
    tools = dict.fromkeys((*CATEGORIES, "Other"), 0)
    chars = 0
    last = None
    text_blocks = 0
    for event in events:
        require(isinstance(event, dict))
        kind = event.get("type")
        require(isinstance(kind, str) and kind)
        if kind == "system" and event.get("subtype") == "init":
            require(not started)
            session = event.get("session_id")
            require(isinstance(session, str) and session)
            require(isinstance(event.get("tools"), list))
            size = len(event["tools"])
            started = True
        elif kind in ("assistant", "result"):
            require(started and turns is None and event.get("session_id") == session)
            if kind == "result":
                require(event.get("is_error") is False)
                turns = event.get("num_turns")
                require(type(turns) is int and turns > 0)
                continue
            msg = event.get("message")
            require(isinstance(msg, dict) and isinstance(msg.get("content"), list))
            for part in msg["content"]:
                require(isinstance(part, dict) and isinstance(part.get("type"), str))
                if part["type"] == "tool_use":
                    name, ident = part.get("name"), part.get("id")
                    require(isinstance(name, str) and name and isinstance(ident, str) and ident)
                    tools[name if name in CATEGORIES else "Other"] += 1
                    repeats += int(ident in reported)
                    reported.add(ident)
                elif part["type"] == "text":
                    require(isinstance(part.get("text"), str))
                    last = len(part["text"].encode("utf-16-le", errors="surrogatepass")) // 2
                    chars += last
                    text_blocks += 1
        elif kind == "error":
            raise ValueError("reported error")
        # Partial chunks and tool results are not assistant tool-use blocks.
    require(started and turns is not None)
    calls = sum(tools.values())
    return {
        "requests": calls,
        "tool_counts": tools,
        "repeated_tool_ids": repeats,
        "advertised": size,
        "cli_turns": turns,
        "turns_equal_requests_plus_one": turns == calls + 1,
        "text_blocks": text_blocks,
        "last_text_utf16": last,
        "earlier_text_utf16": chars - (last or 0),
    }


def main():
    if len(sys.argv) != 1:
        print("Read one existing CLI stream from standard input.", file=sys.stderr)
        return 2
    try:
        report = counts(read_events(sys.stdin.buffer))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        # A JSON decoder's original error can contain private input.
        print("Unsupported or incomplete stream. No counters emitted.", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
