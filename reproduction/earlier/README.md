# Selected earlier tools

The original work is preserved at [93fb6ff](https://github.com/ch55secake/hosted-inference-notes/tree/93fb6ffa2924501d3a2c99cf6a277e577c03bde6/supplement). The portable selection keeps the code directly usable without the earlier research environment.

* [Row addresses](address/translate_view.py) and the [display codec](address/codec.py) have synthetic tests and the published SDK counts. The [OpenHands patch](address/openhands-line-addresses.patch) is historical. Its [license](address/OpenHands-LICENSE) is included. Tests requiring external editor snapshots or an installed SDK remain in the historical supplement.
* [Module hints](packages/hint.py) rank Python source locations from an issue and one supplied file. The script reads source without importing or executing it.
* [Stream counts](instructions/ledger.py) accept an existing single-prompt Claude Code event stream. Try `python3 -ISB instructions/ledger.py < instructions/example.jsonl` from this directory.
* [The earlier cache meter](usage/meter.py) implements a historical Opus 5.5 accounting model. The helper modules retain the numerical functions used by the tests. Check contemporary pricing separately before applying any old tariff. The default verification uses synthetic cases.

From a complete Git checkout, the following local command exports the entire original supplement with its scripts, numerical ledgers, notices and supporting files into a new archive. Use a fresh destination. The export does not run its contents.

```sh
git archive --format=zip --output=../historical-supplement.zip 93fb6ffa2924501d3a2c99cf6a277e577c03bde6 supplement
```

The historical archive retains the original dependencies and experiment instructions. The [portable verification](../verify.py) covers only the selection here.
