"""Opt-in CodeGraph guide substitution for one known indexed OpenCode setup.

The caller retains ownership of the original MCP response and all permissions.
A None result means preserve the original response exactly.
"""
from hashlib import sha256

_VERSION = "1.6.7"
_NAME = "codegraph"
_GUIDE_SHA256 = "470f2dab638b9b9ac68234113fd7607c8f29c3e9bfd53b884391775d9e5c1fd4"
_GUIDE_BYTES = 7105
_MARKER = "- **After editing, check the staleness banner.**"
_PREFIX = (
    "Check permissions and stay within authorized projects. For indexed code, "
    "call `codegraph_codegraph_explore` before Read, Grep or edits. "
    "Reuse fresh, numbered source for edits. Do not delegate lookups. "
    "Use Read or Grep only for missing details, unindexed content or the "
    "freshness checks below.\n\n"
    "Ask a question or give symbol names, code words or file paths. Matching "
    "is lexical. Qualify names with `.`, `::` or `/`. For call paths, give exact "
    "endpoints together. Check overloads, dynamic dispatch and dependents. "
    "Results are capped. Retry explicitly with narrower or suggested names. "
    "Suggested call counts are advisory.\n\n"
)


def compact_instructions(
    initialize: object, *, server_key: str, enabled: bool = False
) -> str | None:
    """Return replacement instructions only on an exact match, else None.

    Pass the decoded MCP initialize result as a plain JSON object. The caller
    separately verifies the server executable, project scope and exposed tools.
    No tool listing, credential, filesystem or client configuration is used.
    """
    if enabled is not True or type(server_key) is not str or server_key != _NAME:
        return None
    if type(initialize) is not dict:
        return None
    info = initialize.get("serverInfo")
    if type(info) is not dict:
        return None
    name, version = info.get("name"), info.get("version")
    if type(name) is not str or name != _NAME:
        return None
    if type(version) is not str or version != _VERSION:
        return None
    guide = initialize.get("instructions")
    if type(guide) is not str or len(guide) > _GUIDE_BYTES:
        return None
    try:
        raw = guide.encode("utf-8")
    except UnicodeEncodeError:
        return None
    if len(raw) != _GUIDE_BYTES or sha256(raw).hexdigest() != _GUIDE_SHA256:
        return None
    pos = guide.find(_MARKER)
    if pos < 0 or guide.count(_MARKER) != 1:
        return None
    return _PREFIX + guide[pos:]
