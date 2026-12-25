#import "theme.typ": *
#let title = "The coverage ceiling"
#show: paper.with("05", "The coverage ceiling", title)
#show table: set text(font: sans, size: 10.65pt, number-width: "tabular")
#show table.cell.where(y: 0): set text(fill: white, weight: "semibold")
#set table(fill: (x,y) => if y == 0 { ink })
#show link: set text(fill: sea)

#opening(title, [How much hosted inference can a small program replace?])[
  A program that reproduces tens of thousands of records may displace only
  pennies of hosted inference. We measure coverage by the share of baseline
  spending a method can replace. On 1,984 web pages, Aperture’s structural
  reading windows cut estimated input by 63.8% against full prompts but 16.7%
  against fixed ranges. On three regular PDFs, Loom inferred programs from
  saved examples and reproduced 31,692 correct records. Those documents
  accounted for just 1.13% of a 43-document bill. Charging for all attempts
  left a simulated saving of 0.31%. Repeated code edits and source recovery
  illustrate how limited coverage and costly fallbacks constrain savings in coding.
]

= A very long list and a very small bill

#let cite05(..ids) = {
  let links = ids.pos().map(n => link(label("p05-ref-" + str(n)), str(n)))
  box([\[#links.join([, ])\]])
}

The Oklahoma list of unclaimed property contains 26,722 reference records. Given the first sixteen rows of a coding agent’s output, a small local program recovered 26,715 correct records, exactly the ones the agent got right. How much could that feat be worth in saved inference? At most 13.04 cents, the agent’s entire bill.

Once a table’s grammar is known, reading the next thousand rows can be cheap. The economic question concerns the work that was expensive *before* we learned that grammar. A long answer in a file need never have been a long answer on the model’s token meter.

We study two forms of *programmatic inference*: using examples to turn part of a model’s job into a repeatable procedure. *Aperture* learns where to read across many documents; the hosted model still answers. *Loom* learns what to emit within one document; a local program completes the list. Both need a way to recognise, early and cheaply, when the repetition has ended.

The most revealing comparison nests four samples. Start with the three
successful lists, then add the failed attempts. Finally put the documents
that never qualified back into the denominator. A saving of 9.84 cents can
look substantial or disappear into a rounding error.

#pagebreak()
= A ceiling on the saving

Take a fixed workload with baseline cost $B$. Let $R$ be the baseline cost of the runs actually replaced, $Q$ the cost of trying the cheaper method on *all* candidates, and $K$ any additional checking, recovery or integration expense. Rejected cases still incur the ordinary baseline cost. With the same output contract and no change to unaffected work, the fraction saved is

$ s = (R - Q - K) / B <= R / B. $

Call $R / B$ *spend coverage*. If a substitution replaces only the input to a call, only that input belongs in $R$. An attempt that falls back contributes to $Q$ but nothing to $R$. This identity is conditional on the stated fallback policy. It does not bound the value of better answers.

= Learning where to read

On repeated layouts, a verified value tells us something about where the next answer might be. Align the value with source text and use nearby recurring structure to define a reading window. On a new page, locate the anchors, preserve the selected passages in source order and widen the window when an anchor is missing or ambiguous. Compared with memorising line numbers, this lets a relevant section move down the page as earlier sections grow.

An offline replay used 1,984 pages from the SWDE extraction split~#cite05(1). Eight examples per site supplied 64 calibration pages, charged at full length. The other 1,920 pages tested the plan. We estimated prompt lengths with `o200k_base` and checked whether each field’s labelled text remained available. All three representations used the same calibration pages.

#figure(
  table(
    columns: (1fr, auto, auto, auto),
    align: (left, right, right, right),
    stroke: none, inset: (x: 0.4em, y: 0.28em),
    table.hline(stroke: 0.6pt),
    table.header([Input], [Tokens], [Cut], [Missing fields]),
    table.hline(stroke: 0.35pt),
    [Full page], [2,120,968], [—], [0],
    [Fixed line ranges], [921,930], [56.5%], [3],
    [Structural anchors], [768,316], [63.8%], [1],
    table.hline(stroke: 0.6pt),
  ),
  caption: [SWDE input estimates including calibration. Both shorter versions remove boilerplate. Cuts are relative to full prompts; missing fields count held-out labels whose text disappeared.],
)

Across six calibration selections, the structural reduction ranged from 62.7% to 64.2%. The single missing field in the table was a film’s directors. Their names extended beyond the window above the cast. A rule that expands only when it cannot find the landmark has no reason to look again.

#pagebreak()
== How strong is the simple filter?

Against full prompts, a 63.8% cut could save a quarter of the total bill if eligible input accounted for at least 39.2% of spend, assuming uniform token prices and unchanged answers. Against fixed ranges, the incremental reduction is only 153,614 tokens, or 16.7%. Even if input were the entire bill, that reduction alone could not save 25%. Differential cache rates, fewer retries or more correct documents could alter the comparison. Finding the labelled string establishes none of those benefits: it may be the wrong occurrence, or its qualifying heading may be gone.

= Learning what to emit

Loom aligns example values with text spans in a PDF. It infers how to recognise a record start, read across columns, join wrapped lines and convert numbers. This is programming by example~#cite05(2). The model supplies ordinary records, rather than source code for a parser. That distinction matters because the baseline coding agent can itself write a script. ExtractBench’s agent harness explicitly encourages scripting large tables~#cite05(3).

== Sampling and scoring

Of the long ExtractBench documents, 16 had saved one-shot GPT-6 Astra predictions. Thirteen of those contained a top-level reference list of at least 20 records. We selected the largest such list per document. Together they contained 65,078 rows, of which the one-shot outputs returned 1,410 correctly. This identifies a hard setting for direct output. For the cost comparison we used the published Codex GPT-6.1 Sol coding-agent runs on these 13 documents and 30 additional ExtractBench Pro cases~#cite05(4, 5).

We matched complete records one to one, ignoring order but preserving multiplicities. We flattened nested objects, equated absent and null values and compared numbers numerically. An extra duplicate therefore cannot compensate for an omitted record. This diagnostic differs from the official field and evidence evaluation. A document can have excellent row recall and still fail an exact-list contract.

== The attempt, the check and the fallback

Before buying examples, inspect the first two pages for at least two recurring columns with 24 or more spans each, grouping by font, size and rounded horizontal position. Seven original and six Pro documents passed. For each attempt, use the agent’s first 16 saved records as a proxy for a short request. Fit the program to 12 and require agreement on all 16. Missing or over-budget examples cause rejection.

#pagebreak()
== Checking what the program left behind

Example agreement leaves real ambiguities. In a multi-column directory, a fixed horizontal window and a rule based on indentation both fit the opening records. The fixed window then quietly ignored the other columns. We therefore checked the source left unexplained. From the first record onward, at least 99.9% of spans in the anchor’s typeface and size had to match a selected value in their row. This check was developed on the original split. It can miss a column swap when values coincide.

Three programs survived. The other ten attempts, including all six Pro attempts, reverted to the full coding agent.

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, right, right, right, right),
    stroke: none, inset: (x: 0.36em, y: 0.28em),
    table.hline(stroke: 0.6pt),
    table.header([Accepted list], [Rows], [Matched], [Agent], [Probe]),
    table.hline(stroke: 0.35pt),
    [Oklahoma property], [26,722], [26,715], [0.1304], [0.0209],
    [Renaissance 13F], [3,213], [3,206], [0.1317], [0.0281],
    [Brown Brothers 13F], [1,800], [1,771], [0.0982], [0.0278],
    table.hline(stroke: 0.35pt),
    [Total], [31,735], [31,692], [0.3603], [0.0768],
    table.hline(stroke: 0.6pt),
  ),
  caption: [Reference rows and correct records, including examples. Agent and program matched the same records. Agent costs are published US dollars; probe costs are simulated.],
)

The programs recovered 99.86% of reference rows on the accepted lists. None of the three lists was exactly right. There were 43 missing records and 46 unmatched outputs among 31,738 returned. Oklahoma supplied 84% of the reference rows. Substituting the first 16 published Opus 5.5 or Sonnet 5.5 records produced the same local records. All three agents could inspect the full document. A short text-only request might produce different examples.

= Where the saving went

We charged each probe for two pages of plain text, the schema and 512 instruction tokens, then compact example JSON plus 256 overhead tokens, with a 2,048-token output cap. At \$2 per million input tokens and \$10 per million output tokens~#cite05(6), the 13 probes cost \$0.2619 for 54,658 input and 15,255 output tokens. Every rejection also paid the full published agent cost. We assigned no cost to local execution.

#pagebreak()
== Zooming out

#figure(
  layout(area => {
    let w = area.width
    let small = w * 0.3603 / 31.8089
    let cut = w * 0.0768 / 0.3603
    let net = w * 0.0984 / 0.3603
    block(width: w, height: 41mm, {
      set text(font: sans, size: 10.5pt)
      let at(x, y, it) = place(top + left, dx: x, dy: y, it)
      let band(x, y, span, shade) = at(x, y, rect(
        width: span, height: 5mm, fill: if shade == 20% { sea } else if shade == 55% { rust } else if shade == 77% { rule } else { pale }, stroke: none,
      ))
      let centred(x, y, span, body) = at(x, y, box(width: span, align(center, body)))
      at(0mm, 0mm, [Displaced: 36.03¢])
      at(0mm, 0mm, box(width: w, align(right, [Retained agent runs: \$31.4486])))
      band(0mm, 5mm, w, 89%)
      band(0mm, 5mm, small, 20%)
      at(0mm, 10mm, line(end: (0mm, 14mm), stroke: 0.55pt))
      at(small, 10mm, line(end: (w - small, 14mm), stroke: 0.55pt))
      for (x, span, shade, name, amount) in (
        (0mm, cut, 77%, [Accepted], [7.68¢]),
        (cut, w - cut - net, 55%, [Rejected], [18.51¢]),
        (w - net, net, 20%, [Net saving], [9.84¢]),
      ) {
        band(x, 24mm, span, shade)
        centred(x, 31mm, span, name)
        centred(x, 36mm, span, amount)
      }
    })
  }),
  caption: [The top bar represents the \$31.8089 baseline. The lower bar magnifies the 1.13% displaced by the three accepted programs. Probes on rejected documents consume more than half of that amount.],
)

The apparent saving depends on when we choose the sample. Selecting after we know which programs worked gives 78.7%. Selecting before paying for examples on the original split gives 19.6%. Expanding to all attempts makes the six failed Pro probes visible. Adding the 30 documents screened out before the first call leaves the absolute saving unchanged but multiplies the denominator more than fivefold.

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, right, right, right, right),
    stroke: none, inset: (x: 0.36em, y: 0.28em),
    table.hline(stroke: 0.6pt),
    table.header([Scope], [Baseline], [Replay], [Ceiling], [Saved]),
    table.hline(stroke: 0.35pt),
    [3 accepted], [0.3603], [0.0768], [100.00%], [78.68%],
    [7 original attempts], [0.9662], [0.7773], [37.29%], [19.55%],
    [13 attempts], [5.7786], [5.6802], [6.24%], [1.70%],
    [43 documents], [31.8089], [31.7105], [1.13%], [0.31%],
    table.hline(stroke: 0.6pt),
  ),
  caption: [Nested samples, US dollars. The ceiling makes every probe free but holds the accepted set fixed. Percentages use the displayed dollar amounts.],
)

The three accepted cases averaged 12 cents of baseline spend; the other forty averaged 79 cents. Even perfect advance knowledge of which probes to skip would save only \$0.2835, or 0.89% overall, at the assumed successful-probe prices.

The 1.13% ceiling is itself generous. The local programs did not deliver every citation or metadata field. Where original filings are available, an existing 13F parser can also shrink the baseline before inference enters the comparison~#cite05(7). Conversely, a business processing thousands of copies of a single layout could have much higher coverage. These 43 documents were selected for comparison, not sampled from a production queue.

#pagebreak()
= Do code edits have the same structure?

A bulk migration resembles a long table: infer a transformation from two examples, then apply it everywhere. We examined 18,644 update hunks in 3,553 completed patch calls. We stripped shared prefixes and suffixes, tokenised both sides and compared changed segments while ignoring matching runs. After two examples of a transformation in a patch, we credited the *entire* token count of every subsequent match, granting free target selection and verification.

That allowance reached 18,495 of 3,107,669 patch tokens, or 0.60%. Grouping nearby calls within a session raised it to 0.71%. This denominator covers patch text alone. A semantic rewrite system might recognise more transformations, and a workload selected for migrations might contain more of them.

== The source is a larger target

Input offered more scope but exposed the cost of recovery. In a separate replay of 20,121 calls, Folio rendered numbered source as images. Across 13,677 eligible reads, estimated payload fell from 16.58 million tokens to 5.58 million. We used the documented GPT-6 Astra image rule as a proxy for GPT-6.3~#cite05(6), preserved historical cache behaviour and carried the smaller inputs through later calls. At \$10, \$0.40 and \$40 per million fresh, cached and generated tokens respectively, the simulated \$1,895.87 bill fell by 14.06%.

Now restore the original text whenever a later patch quotes a previously imaged observation. Those 1,346 recovery calls consumed 80% of the apparent saving, leaving 2.79%. Simply removing line numbers saved 4.13% with unchanged behaviour. Adding 100 reasoning tokens at each affected reading step alongside recovery left 0.93%. A quotation indicates possible need, not a measured failure. These scenarios show how little extra work would reverse the ranking.

#drawing(86, [Estimated percentage of the full model bill saved. The plain-text control costs less than the image plan once missing source is restored.],
  alt:"Without recovery the image plan saves 14.06 per cent. Line-number removal saves 4.13 per cent and images with recovery save 2.79 per cent.")[
  #for (i, (name, value, paint)) in (
    ("Images, no recovery",14.06,quiet), ("Omit line numbers",4.13,sea),
    ("Images with recovery",2.79,rust), ("Also add 100 tokens",0.93,rust),
  ).enumerate() {
    let y = 22*i
    mark(0,y+3,110,name,pos:left)
    bar(116,y,235,14,pale)
    bar(116,y,235*value/15,14,paint)
    mark(356,y+3,48,str(value)+"%",pos:right,color:paint,weight:"semibold")
  }
]

#pagebreak()
= A test on unseen layouts

Suppose the cheaper path consumes one fifth of the expense it replaces.
Even with perfect advance selection and free checks, saving a quarter
of the whole bill requires reaching $0.25 / 0.8 = 31.25%$ of it. Counting
the share of *documents* reached would give the same answer only if their
mean cost matched the overall mean.

Freeze the read plans, program checks and fallback rules before inspecting a new collection. Hold out whole layout families, then test later revisions separately. Compare full prompts, fixed ranges, retrieval and structural windows, each against direct parsing where available. Randomise the addition of Loom and obtain its examples through actual short calls. Audit accepted and rejected documents against complete records, metadata and evidence locations.

Charge calibration at each family’s observed frequency, plus expansions, retries, cache writes, verification and fallbacks. Report spend coverage, whole-document accuracy and total cost per correct document, with uncertainty resampled by family. The test is a 25% reduction in that last quantity against the strongest practical control at equivalent accuracy. If a quarter of the bill cannot even be reached, making the accepted programs run faster cannot settle the matter. The next example worth studying is an expensive document the method turned away.

#heading(numbering:none)[References]
#set text(font:sans, size:10.5pt, fill:quiet)
#set par(leading:.51em,justify:false)
#set enum(spacing:8pt)

+ #link("https://huggingface.co/datasets/Vikrantkhedkar/swde-extraction")[SWDE extraction split]<p05-ref-1>, Vikrantkhedkar on Hugging Face. Token estimates use OpenAI’s #link("https://github.com/openai/tiktoken/blob/main/tiktoken_ext/openai_public.py")[public encoding definitions].
+ Microsoft PROSE. #link("https://github.com/microsoft/prose/tree/main/api-samples/Extraction.Text")[Text extraction from examples]<p05-ref-2>. For a contrasting approach, see the #link("https://arxiv.org/abs/2612.08326")[December 2026 study of model-generated programs for inference].
+ LlamaIndex. #link("https://github.com/run-llama/ExtractBench/blob/main/src/extract_bench/inference/providers/extract/codex_code_extract.py")[ExtractBench Codex extraction harness] <p05-ref-3> and #link("https://github.com/run-llama/ExtractBench/tree/main/src/extract_bench/inference/providers/extract/table_codegen")[table code-generation harness].
+ LlamaIndex. #link("https://huggingface.co/datasets/llamaindex/ExtractBench")[ExtractBench]<p05-ref-4>, #link("https://huggingface.co/datasets/llamaindex/ExtractBench-results")[released predictions] and #link("https://huggingface.co/datasets/llamaindex/ExtractBench-results/tree/main/results/codex_code_extract_gpt_6_1_sol_low_evidence")[Codex GPT-6.1 Sol results].
+ LlamaIndex. #link("https://huggingface.co/datasets/llamaindex/ExtractBenchPro")[ExtractBench Pro] <p05-ref-5> and #link("https://huggingface.co/datasets/llamaindex/ExtractBenchPro-results/tree/main/results/codex_code_extract_gpt_6_1_sol_low_evidence")[corresponding Codex results].
+ OpenAI. #link("https://developers.openai.com/api/docs/pricing")[API pricing] <p05-ref-6> and #link("https://developers.openai.com/api/docs/guides/images-vision")[image input accounting]. Price scenarios dated 25 December 2026.
+ EdgarTools. #link("https://github.com/dgunning/edgartools/tree/main/edgar/thirteenf/parsers")[Form 13F parsers] <p05-ref-7> and #link("https://github.com/dgunning/edgartools/releases/tag/v6.7.0")[release 6.7.0].
