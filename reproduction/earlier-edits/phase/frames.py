"""Generated event fixtures. Never talks to a provider."""

import json

F = "final_answer"
C = "commentary"
A = "The first part of the message"
B = " can arrive before the second."
TEXT = A + B
UPDATE = "I am checking the ticket rate."
READ = {"path": "ticket.txt"}
PATCH = {
    "patchText": "*** Begin Patch\n*** Update File: ticket.txt\n@@\n-rate = 19\n+rate = 20\n*** End Patch"
}
START = {"ticket.txt": "rate = 19\n"}
END = {"ticket.txt": "rate = 20\n"}

# First endpoint, completion endpoint. None means the optional field is absent.
CASES = {
    "early": (F, F),
    "late": (None, F),
    "first_only": (F, None),
    "absent": (None, None),
    "comment": (C, C),
    "revision": (F, C),
    "promotion": (C, F),
    "transition": (F, F),
    "with_tool": (C, C),
    "false_end": (F, F),
}
WITH_TOOL = {"with_tool", "false_end"}


def pack(o):
    return json.dumps(
        o, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode()


def message(k, text, phase):
    v = dict(
        type="message",
        id="msg_trial_" + str(k),
        role="assistant",
        status="completed" if text else "in_progress",
        content=[]
        if not text
        else [dict(type="output_text", text=text, annotations=[], logprobs=[])],
    )
    if phase:
        v["phase"] = phase
    return v


def stimulus(kind, seq):
    """One ordinary edit, the message under study, and a final reply if needed."""
    if (
        kind not in CASES
        or seq not in (0, 1, 2)
        or (seq == 2 and kind not in WITH_TOOL)
    ):
        raise ValueError("fixture selection")
    frames = [[] for _ in range(5)]
    base = dict(
        id="resp_trial_" + str(seq),
        object="response",
        created_at=1,
        status="in_progress",
        error=None,
        incomplete_details=None,
        instructions=None,
        model="gpt-6.3-astra",
        output=[],
        parallel_tool_calls=True,
        tool_choice="auto",
        tools=[],
        previous_response_id=None,
        usage=None,
        metadata={},
    )
    complete = []

    def frame(stage, event, **kw):
        frames[stage].append(dict(type="response." + event, **kw))

    frame(0, "created", response=base)
    frame(0, "in_progress", response=base)

    def text(opening, closing, left, right, step):
        index = len(complete)
        k = seq * 10 + index
        head = message(k, "", opening)
        end = message(k, left + right, closing)
        parts = dict(item_id=head["id"], output_index=index, content_index=0)
        frame(0, "output_item.added", output_index=index, item=head)
        frame(
            step,
            "content_part.added",
            **parts,
            part=dict(type="output_text", text="", annotations=[], logprobs=[]),
        )
        frame(step, "output_text.delta", **parts, delta=left, logprobs=[])
        if right:
            frame(step * 2, "output_text.delta", **parts, delta=right, logprobs=[])
        frame(step * 2, "output_text.done", **parts, text=left + right, logprobs=[])
        frame(step * 2, "content_part.done", **parts, part=end["content"][0])
        frame(step * 3, "output_item.done", output_index=index, item=end)
        complete.append(end)

    def tool(stage, name, arguments):
        args = pack(arguments).decode()
        index = len(complete)
        k = seq * 10 + index
        head = dict(
            id="fc_trial_" + str(k),
            type="function_call",
            name=name,
            call_id="call_trial_" + str(k),
            arguments="",
            status="in_progress",
        )
        end = head | dict(arguments=args, status="completed")
        frame(stage, "output_item.added", output_index=index, item=head)
        frame(
            stage,
            "function_call_arguments.delta",
            output_index=index,
            item_id=head["id"],
            delta=args,
        )
        frame(
            stage,
            "function_call_arguments.done",
            output_index=index,
            item_id=head["id"],
            name=name,
            arguments=args,
        )
        frame(stage, "output_item.done", output_index=index, item=end)
        complete.append(end)

    if seq == 0:
        tool(0, "patch", PATCH)
    elif seq == 1:
        if kind == "transition":
            text(C, C, UPDATE, "", 0)
        text(*CASES[kind], A, B, 1)
        if kind in WITH_TOOL:
            tool(4, "read", READ)
    else:
        text(F, F, "Done.", "", 0)
    usage = dict(
        input_tokens=25,
        output_tokens=12,
        total_tokens=37,
        input_tokens_details=dict(cached_tokens=0),
        output_tokens_details=dict(reasoning_tokens=0),
    )
    frame(
        4,
        "completed",
        response=base | dict(status="completed", output=complete, usage=usage),
    )
    n = 0
    for stage in frames:
        for line in stage:
            line["sequence_number"] = n
            n += 1
    return frames


def wire(frame):
    return b"".join(
        b"event: " + e["type"].encode() + b"\ndata: " + pack(e) + b"\n\n" for e in frame
    )
