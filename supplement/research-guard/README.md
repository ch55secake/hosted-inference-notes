# Study 24 · When Several Local Repairs Pass the Examples

A paired replay of first-request routing on RunBugRun v2. The primary
contrast is **Guard versus Unique** on Qwen2.5-Coder-7B-Instruct. Both
policies confirm a unique survivor. Guard can also confirm the first
of two passing spellings, or the first of a larger set if removing each
example separately preserves the count and first digest. The confirmation
always checks all four displayed examples. The [protocol](protocol.md)
defines every comparison, charge and exclusion.

This analysis reuses study 18's actual first and shadow responses. It makes
zero new model requests. Policy request counts are reconstructed. Studies
18 and 24 share the 384 problems and the two models. They must not be
counted as independent replications. The source programs, reply texts
and reserved test contents stay outside this directory.

## What changed on the held problems

On 384 cases Guard reduced calls from 334 to 312 and gained eight
solves while losing two with each reader. On 7B, solves rose from 169
to 175 and false acceptances from 23 to 31. The reduction in calls
per solve was 9.79% with paired 95% interval 5.23–14.81%. On 4B the
corresponding counts were 154 to 160 solves and 21 to 30 false
acceptances. Calls per solve fell 10.09% with interval 5.29–15.42%.

**Nine of the 22 newly accepted proposals failed**, including six of
twelve pairs. The behavioral comparison Probe added 18 skips, three
wrong, with ten gains and one loss per reader. It was a prespecified
control. The direct comparison between Probe and Guard came after
unblinding. Its paired solve-rate interval includes zero.

## Verification from this directory

Use a plain copy of the supplement and Python 3.11 or later with
assertions enabled. The checks below use the standard library. They
require no model, network, database, task text or macOS sandbox.
They neither generate model replies nor execute benchmark programs.

```sh
set -e
for list in frozen.sha256 implementation.sha256 seal.sha256 audit.sha256
do
    shasum -a 256 -c "$list"
done
python3 -E -s -S -B -m unittest test_rule test_visible test_analysis test_explore
python3 -E -s -S -B develop.py | cmp - development.json
python3 -E -s -S -B estimate.py | cmp - results.json
python3 -E -s -S -B estimate.py --switches | cmp - switches.jsonl
python3 -E -s -S -B recount.py
python3 -E -s -S -B explore.py | cmp - exploratory.json
```

The raw byte comparisons above target the recorded Python 3.13.15
arithmetic. A different Python version or C library may differ in
insignificant last digits. The collection verifier compares parsed
numbers with a tolerance. [recount.py](recount.py) independently
reconstructs all nine policies' routes, request counts, measured costs
and grades for both audit lengths. It recomputes the primary 10,000
paired draws for both readers using the gains-and-losses identity.
It imports neither routing rule nor estimator. The synthetic tests
exercise deletion logic, timeouts, failed confirmations, ledger
integrity, reuse of an existing grade, coverage matching, interval
endpoints and undefined ratios.

[tables.py](tables.py) emits the five numerical LaTeX table bodies.
To check the stand-alone paper against the estimates, run the following
command with the location of its source.

```sh
python3 -B tables.py --check ../guard-paper/24-stable-edits.tex
```

The paper uses pdfLaTeX with the standard article class, Computer
Modern, AMS symbols, booktabs, microtype and hyperref. It contains its own
bibliography, tables and formulas. No external data file is needed at
typesetting time.

## Evidence and timeline

1. **Development.** [development.md](development.md) records the exploratory
   questions. [develop.py](develop.py) joins study 15's [one-second source
   searches](../research-splice/test-fast.jsonl) to the [first model
   responses](../research-splice/test.jsonl) and [extra visible
   measurements](dev-visible.jsonl). The [totals](development.json) use
   the original grades without another confirmation. Its 412 starts span
   154 distinct problems, with up to three submissions per problem. The
   68 clean ambiguities cover 44 problems. The 27 selected by Guard span
   21. These are discovery observations.
2. **Specification.** The protocol, [decision function](rule.py), six
   original synthetic tests, development data and fixed inputs were
   preserved in commit `4194f77854d66b1962c9c1f8be3d22f9a477d4e3`.
   [frozen.sha256](frozen.sha256) binds these inputs. At that point the
   study 24 analyst knew only study 18's public methods, schema,
   enrollment and aggregate of 50 skipped requests. The investigators
   running the earlier study could see its generation process. This
   dated record has no independent external registration.
3. **Implementation.** [implementation.sha256](implementation.sha256)
   records the remaining collection, audit and estimation code in commit
   `a5f305f`, before opening individual study 18 records. The random comparison at equal
   coverage and the deletion diagnostics in [comparisons.py](comparisons.py)
   are exploratory. Their inputs are fixed decisions. They never alter
   an answer or request. A separate check on study 15 alone,
   [order_check.py](order_check.py), prices all 24 orders of the four
   deletions. In the displayed order the first failed deletion ends
   the prefix after 121 workers in total instead of 216, reducing their
   summed time from 39.405 to 21.213 seconds. The best retrospectively
   chosen permutation saves another 0.305 seconds. The evaluation order
   remains the displayed order.
4. **Selection.** [visible.py](visible.py) checks the visible task bytes
   and the [pre-inference routing commitment](../research-colab/routing.json).
   It reads the local decision journal, whose model fields must all be null.
   Only the input, four examples and original search are used for new
   measurements. The [receipt](choices.json) and [384 choices](choices.jsonl)
   were closed in commit `8585921` before either study opened reserved grades.
   [seal.sha256](seal.sha256) binds these records.
5. **Scoring.** [score.py](score.py) recovers confirmed spellings by
   digest. It reuses study 18's grade for the same problem and digest
   when possible. New proposals receive the same one- and two-second
   reserved audits. [additions.jsonl](additions.jsonl) contains only the
   newly eligible confirmed ambiguities. [audit.sha256](audit.sha256)
   binds the scores, original model decisions and derived results.

These hashes check byte identity and cross-file consistency. They
cannot establish the correctness of an execution, the independence
of an observation or a chronology without the accompanying history.

## How to read the data

- **choices.jsonl** has one row per problem in enrollment order.
  `search` is study 18's original full search. `drop` lists the four
  reduced searches in displayed order for clean ambiguities. `probe`
  is a separate behavioral worker. `confirm` is the full-suite check,
  shared when several controls select the same candidate.
  `skip` lists every policy that would use a local proposal.
- **Search counters** use `n` for distinct passing portable texts,
  `sha` for the first text digest, `examined` for syntax-tree trials,
  `runs` for checks on tree variants and portable spellings, and
  `wall_us` for elapsed worker microseconds. These runs exclude the
  preliminary source check. Some missing counters are null. Study 18's
  original journal records missing counts as zero. Counts from killed
  workers are lower bounds. Their entire elapsed time is charged.
  A probe worker reports trials and input count separately. Its
  observation count is survivors times probes on completed workers.
- **additions.jsonl** stores the problem, digest, audit suite size,
  reuse flag, both audit outcomes and additional audit time. A zero
  time here means an existing grade was reused. Audit time is a study
  expense and is excluded from every first-pass price.
- **switches.jsonl** lists every locally accepted proposal under the
  permissive All policy, including unique cases. Its local outcome,
  the outcome of each unconditional first rewrite and the list of
  accepting policies identify each gain and loss without reply text.
- **results.json** contains common measurements, collection overhead,
  the exploratory diagnostics, and per-model totals, transition counts,
  risks and paired intervals. Costs ending in `_us` are microseconds.
  `prompt` and `output` are token counts. `weighted` is prompt plus
  four times output. `serial_us` includes generation, model reply
  checking and all required visible work. `lengths` counts generation
  length stops. `prefix` prices Guard stopping at its first failed
  deletion without changing any observed outcome. A policy pays for
  all four deletion workers whenever its rule requires them, even if
  an earlier worker failed. Prefix is priced separately.
- **Inference.** Changes in solve and false acceptance rates use
  percentage points. Resource savings are relative percentages. Risk
  estimates and exact binomial limits are proportions. The two-sided
  limits invert 2.5% binomial tails. With zero events, the additional
  one-sided 95% bound equals `1 - 0.05**(1/k)` for `k` accepted
  proposals. The paired bootstrap samples 384 whole problems with
  replacement. The draw at a given index is shared by every policy
  and both models. An undefined ratio suppresses its interval.
  Intervals are marginal. The conditional exact limits assume
  independent comparable problems. Coverage-matched intervals instead
  describe a hypothetical random subset of the fixed observed pool.

## Post-audit sensitivity

[explore.py](explore.py) and [exploratory.json](exploratory.json) are
separate from the locked analysis. They compare the already measured
Probe and Guard routes directly, examine which additions they share,
and price false acceptances under hypothetical review penalties.
The intervals of minimum observed cost compare nine recorded policies
by exact rational arithmetic. A tie occurs at each listed boundary.
The same observations determine the lowest-cost policy and its cost.
These calculations do not measure review time or predict a best policy
or deployment saving. They were added after seeing the held outcomes.

## Repeating the measurements

Reproducing the arithmetic above requires no submitted code. New
measurements execute benchmark programs. Use only the pinned data
and unchanged isolated workers in a disposable macOS environment
with Python 3.13.15, enabled assertions and no sensitive data. Review
the [worker conditions](../research-splice/reproduce.md) before
proceeding. New deadlines or timing can change a route or grade.

To reconstruct the development diagnostics, use a new output path and
the exact study 15 visible test packet file. The driver checks the
membership digest before it dispatches any work.

```sh
"$py" -B diagnostic.py "$study15/test/tasks.jsonl" "$work/dev-new.jsonl"
```

For the evaluation, use a **disposable supplement copy** and the matching
study 18 private work directory `d`. If these data are absent, first follow
[study 18's reconstruction](../research-gate/reproduce.md) through the two
ungraded decisions and the precommit check. Use the resulting routing
manifest in that copy. All paths below are relative to `research-guard`.
Keep raw data outside this directory. No model calls occur in these
commands.

```sh
set -e
"$py" -B visible.py "$d" "$work/guard"
cp "$work/guard/choices.json" "$work/guard/choices.jsonl" .
shasum -a 256 implementation.sha256 choices.json choices.jsonl \
    ../research-colab/routing.json > seal.sha256
"$py" -B -c 'from records import load_decisions; print(len(load_decisions()))'
```

Preserve the new selection files and seal before grading. Complete
study 18's reserved audit into the disposable copy. Then run the new
reserved checks and rebuild the reports.

```sh
"$py" -B score.py "$d" "$work/guard/additions.jsonl"
cp "$work/guard/additions.jsonl" .
"$py" -B estimate.py > results.json
"$py" -B estimate.py --switches > switches.jsonl
"$py" -B recount.py
```

If interrupted, both drivers accept `--resume` with the same arguments
and a complete line boundary. The selection driver validates its recorded
prefix and refuses to reopen a closed run. Keep all fresh hashes and
results distinct from the original measurements.
