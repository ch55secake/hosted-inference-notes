## Format sensitivity

25 December 2026 UTC. The warm-up for the two artificial functions
returned a valid answer inside a Markdown JSON fence. During the run,
before inspecting any of the 96 files' model responses, I added an
exploratory parser accepting exactly one optional outer Markdown fence
with an empty or lowercase json language tag. It parses the entire
interior using the same strict rule as the primary test. No extraction
from prose, answer repair or extra inference. Report both outcomes.
The primary outcome and the original protocol remain unchanged.
