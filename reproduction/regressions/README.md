# Three release checks

These examples were run on 28 December 2026. They use shipping clients, disposable projects and scripted local responses. No model chooses an action. The observations below are supplemental checks, separate from the counts in the papers.

| Component | Symptom | What to test after a fix |
| --- | --- | --- |
| [OpenCode patch tool](#patch-context) | A context row changes on disk. | A context-only hunk leaves the file intact or fails before writing. |
| [OpenCode ACP](#completed-acp-diffs) | Two different files produce the same previous text. | Each reported previous file matches the actual one. |
| [Caelum CLI](#required-checks) | The command returns before a required verdict arrives. | The caller gets the verdict or an explicit incomplete result. |

## Patch context

Create `sample.py` with this content and a final newline.

```python
def price(enabled):
    value = 1
    if enabled:
        flag = "old"
        value = 2
    return value
```

Send this string to the native `patch` tool as `patchText`. The line after `@@` begins with **five spaces**. One is the context marker and four are indentation. The file has eight spaces before the assignment.

```diff
*** Begin Patch
*** Update File: sample.py
@@
     value = 2
*** End Patch
```

OpenCode 2.6.7 returned `completed` and moved `value = 2` out of the branch. Reading the resulting source shows why `price(False)` would change from 1 to 2. The [driver](patch_context.py) only reads the file. It never runs the Python fixture.

| Hunk | Observed indentation of `value = 2` | Intended indentation |
| --- | ---: | ---: |
| Edit the flag with exact context | 8 | 8 |
| Edit the flag with the shorter context | 4 | 8 |
| Shorter context alone | 4 | 8 |
| Explicit deletion and addition to outdent | 4 | 4 |

The [parser](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/util/src/patch.ts#L243-L264) copies context into both old and new arrays. The [matcher](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/util/src/patch.ts#L313-L383) can ignore indentation, then the writer uses the supplied new lines. Preserve the original matched rows for context operations or reject the mismatch. An explicit removal and addition must still be able to change indentation.

[Paper 58](../../pdf/58-patch-context.pdf) found three indentation changes in 9,718 matched context rows across 3,612 reconstructed OpenCode 2.5.1 file updates. Those rows came from two updates. These counts cannot establish the frequency of a behaviour change. [Ambiguous placement](../../pdf/81-patch-placement.pdf) is a separate problem. The assignment here occurs just once.

<details>
<summary>Regression test for the OpenCode utility</summary>

Append this test to [packages/core/test/patch.test.ts](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/core/test/patch.test.ts) in the tagged source. It uses the existing imports and `parse` helper. The explicit outdent passes on 2.6.7. The assertion for context alone fails. This tests the preserve-on-match option.

```ts
test("relaxed context matching does not change indentation", () => {
  const source = "def price(enabled):\n    value = 1\n    if enabled:\n        flag = \"old\"\n        value = 2\n    return value\n"
  const apply = (body: string) => {
    const [hunk] = parse(["*** Begin Patch", "*** Update File: sample.py", "@@", body, "*** End Patch"].join("\n"))
    if (hunk?.type !== "update") throw new Error("expected an update")
    return Patch.derive(hunk.path, hunk.chunks, source).content
  }
  expect(apply("-        value = 2\n+    value = 2")).toBe(source.replace("        value = 2", "    value = 2"))
  expect(apply("     value = 2")).toBe(source)
})
```

If the parser records old and new context positions, the ACP fallback that reverses a patch also needs to swap those positions. Keeping indentation in the writer alone does not recover the deleted text in the next example.

</details>

## Completed ACP diffs

In separate projects, write each input below to `receipt.txt`. Start `opencode acp`, initialize a session and request a change. The [driver](acp_diff.py) supplies one native tool call over a loopback endpoint.

```diff
*** Begin Patch
*** Delete File: receipt.txt
*** End Patch
```

Inspect the completed `tool_call_update` in `session/update`. The table uses JSON strings to show whitespace exactly.

| Actual previous text | `diff.oldText` | `diff.newText` | On disk |
| --- | --- | --- | --- |
| `"    total = 3\n"` | `"total = 3\n"` | `""` | Deleted |
| `"total = 3\n"` | `"total = 3\n"` | `""` | Deleted |

Both deletions were correct. A reviewer using the first diff would see incorrect prior content. The [patch producer](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/core/src/tool/plugin/patch.ts#L314-L354) trims common indentation for display. [ACP reconstruction](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/cli/src/acp/permission.ts#L83-L124) can reverse the trimmed display against an empty string without detecting that loss. Carry the exact previous text through completion or omit the unverifiable diff. See [OpenCode PR #53360](https://github.com/anomalyco/opencode/pull/53360) for the related reconstruction logic.

[Paper 63](../../pdf/63-display-diffs.pdf) used extracted components and a mock connection. This check observed the actual ACP messages over standard input and output.

## Required checks

The caller explicitly asks for the test verdict. A scripted reply launches a real Python test and says “Check submitted.” when the result is pending. The test waits at a gate for 650 ms. A separate OpenCode service remains available after the Caelum command exits.

| Single test schedule | Correct verdicts printed |
| --- | ---: |
| Caelum CLI 0.1.395, result pending at the stop | 0/2 |
| Caelum CLI, result already queued | 2/2 |
| Caelum CLI, foreground | 2/2 |
| Native OpenCode 2.6.7, delayed background result | 2/2 |

The two pending commands exited with status 0 before the gate opened. One test later passed and one failed. The continuing service delivered both results to the scripted endpoint, which returned the appropriate answers. Neither verdict appeared in the original terminal output. The successful CLI exit describes the command and cannot establish a passing test.

The [CLI driver](caelum_cli.py) also requests two independent tests together, with one success and one failure. When the shorter foreground wait expires, one tool returns a running job identifier.

| Two-test schedule | Complete pairs printed |
| --- | ---: |
| Caelum CLI, 1.2 s delay, default wait | 2/2 |
| Caelum CLI, 1.2 s delay, 500 ms wait | 0/2 |
| Native OpenCode, 1.2 s delay, 500 ms wait | 2/2 |
| Caelum CLI, 124 s delay, default wait | 0/1 |
| Caelum CLI, 124 s delay, 150 s wait | 1/1 |

The [CLI event handler](https://github.com/caelurium/caelum/blob/v0.1.395/apps/cli/src/main.rs#L720-L725) can finish on execution success or a return to idle. The [caller](https://github.com/caelurium/caelum/blob/v0.1.395/apps/cli/src/main.rs#L512-L525) then returns. For jobs explicitly required by the task, follow each identifier through result delivery and the subsequent reply. The example [required job tracker](../coding-corrections/returns/required.py) uses structured shell identifiers. If a deadline intervenes, expose the unresolved jobs. Optional background servers should be free to continue.

[Paper 97](../../pdf/97-first-stop.pdf) covers the execution boundary. [Papers 98](../../pdf/98-required-check.pdf) and [99](../../pdf/99-two-checks.pdf) used Caelum CLI 0.1.380. This smaller 0.1.395 check uses a fresh service per Caelum trial. It does not test the desktop UI or estimate the rate of early replies by autonomous models.

## Run the checks

The drivers target macOS arm64 with `/usr/bin/sandbox-exec`, Python 3.11 or newer and the pinned native executables below. The Caelum trials also use `/opt/homebrew/bin/python3` and `/opt/homebrew/bin/opencode`. No packages, provider credentials or existing service are required. Start in the repository root. Keep the checkout intact so the drivers can import the original [client harness](../agent-actions/host/probe.py) and [terminal experiments](../coding-corrections/returns/).

| Executable | SHA-256 of the extracted executable |
| --- | --- |
| [OpenCode 2.6.7](https://github.com/anomalyco/opencode/releases/tag/v2.6.7) on `PATH` | `c9590fb67689521185e5f7d640c34ac40a7bde4a4cd5bc11aefb5c73d78e2edc` |
| [Caelum 0.1.395](https://github.com/caelurium/caelum/releases/tag/v0.1.395) from `caelum-cli-v0.1.395-aarch64-apple-darwin.tar.gz` | `6b9c1b75983ff3ae5fcd639777b7db9632028c3a1ef1f91cd19ee7e21852983a` |

Run either OpenCode example independently. The model identifier in the fixture selects the native patch tool. The endpoint serves fixed responses on loopback.

```sh
python3 -ISB reproduction/regressions/patch_context.py
python3 -ISB reproduction/regressions/acp_diff.py
```

For the Caelum comparison, supply a path to the extracted CLI. No installation is needed. The first command runs 14 short cases. The second runs only the two 124-second controls and takes a little over four minutes.

```sh
python3 -ISB reproduction/regressions/caelum_cli.py /path/to/caelum
python3 -ISB reproduction/regressions/caelum_cli.py /path/to/caelum --long
```

Each line of output is one JSON observation. Compare `after` for patching, `before` and `oldText` for ACP, and `shown`, `host_exit` and `wrong` for the CLI. A successful driver exit means the observation ran. The tables describe the outcomes on the pinned versions. Exact timings depend on local scheduling.
