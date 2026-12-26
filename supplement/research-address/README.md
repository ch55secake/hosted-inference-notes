# Line numbers after truncating a long view

The [OpenHands patch](openhands-line-addresses.patch) preserves the head
and tail and counts the line breaks hidden in the middle. It removes the
number on the row with fragments from both sides of the cut. Apply it only
to the [pinned revision](https://github.com/OpenHands/software-agent-sdk/tree/72acd635ccd02dbec55b1f03aedc106754f13646)
or review it against your checkout first. The upstream [MIT license](OpenHands-LICENSE)
applies to the OpenHands code. This is a research patch. Nothing here publishes
a change to the upstream project.

[Selection](select_files.py) · [Files and targets](files.json) · [Actual
editor replay](render.py) · [Original results](before.json) · [Patched
results](after.json) · [Fixed model protocol](protocol.md) · [Checksums](frozen.sha256)

In the paired addressing check, 96 public files each supply one head and
one tail target. Asking the actual editor to insert after the number
shown next to each target put 96 of 192 markers at the expected address.
The patch put all 192 there. These are constructed operations on temporary
copies. The follow-up tests a model reading the labels in these files.

The optional [compact display adapter](codec.md) restores exact gutter
spacing on demand. Its [tests](test_codec.py) also exercise the second
clipping limit in the SDK message serializer. The [archive replay](../research-toolrounds/README.md)
covers the larger set of 1,351 reconstructed issue views, with prior work
and data provenance.
