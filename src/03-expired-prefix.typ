#import "theme.typ": *
#let title = "Reasoning across an expired prefix"
#show: paper.with("03", "An expired prefix", title)

#opening(title, [When to hand a completed Claude turn to a different model], size: 25pt)[
  Claude Opus 5.6 can use preserved thinking from Fable 5.2, although it
  cannot inherit a warm Fable cache. Once that cache expires, continuing on
  either model requires a new write. We reprice 20,121 coding calls with
  fixed lengths and arrival times. On the last four days, ordinary refreshes
  cut the Fable estimate by \$69.77. Switching at the first subsequent cold
  prefix saves another \$33.14, with only 22 switches in 107 segments. Opus
  alone remains cheaper. This replay measures an opportunity to switch, not
  the value of preserved thinking. We propose a paired continuation study
  to distinguish that value from the effect of changing models.
]

= Two kinds of continuity

A coding agent finishes a turn. Its next tool result arrives late, perhaps
after a long build. Two questions now matter. Can the next model use the
earlier work? And will the provider charge for reading a cached input or
for writing the whole prompt again? The answers can differ.

#drawing(98, [A completed turn can remain valid after its cache entry expires. The example uses a five-minute entry without refresh. At the later request both choices require a write; only the price differs.],
  alt: "A completed Fable conversation stays usable by Opus beyond 300 seconds while the original cache becomes cold.")[
  #mark(101, 1, 89, "Fable request", pos: left, weight: "semibold")
  #mark(246, 1, 59, "Expiry", color: rust, weight: "semibold")
  #mark(289, 1, 115, "Next request", pos: right, weight: "semibold")
  #mark(0, 27, 97, "History for Opus", pos: left)
  #mark(0, 57, 97, "Fable cache", pos: left)
  #bar(102, 20, 58, 21, pale)
  #mark(102, 27, 58, "In flight", color: quiet)
  #bar(160, 20, 236, 21, sea)
  #mark(160, 27, 236, "Completed turn · usable", color: white, weight: "semibold")
  #bar(102, 50, 173, 21, mist)
  #mark(102, 57, 173, "Within modelled lifetime", color: sea)
  #bar(275, 50, 121, 21, sand)
  #mark(275, 57, 121, "Cold", color: rust, weight: "bold")
  #seg(275, 46, 275, 79, color: rust, thick: 1.2)
  #mark(245, 83, 60, "300 s", color: rust)
  #mark(102, 83, 46, "0 s", pos: left, color: quiet)
  #seg(396, 16, 396, 79, color: ink, thick: 1.1)
]

Anthropic’s compatibility table is directional #c(1). Opus 5.6 can use
Fable 5.2 thinking blocks. On the reverse switch, Fable cannot use the Opus
blocks; they are dropped for that request. Keep the original history intact.
An incompatible block need not be erased from the stored conversation.
Usable blocks count as input and must satisfy the account and conversation
checks. A model’s ability to read a block says nothing about its utility.

This is a new request after a completed response. Ordinary resumption of an
interrupted generation does not permit an arbitrary model change #c(2).
We take the model boundary seriously in the ledger too: a switch receives
no credit for the other model’s cached prefix.

#pagebreak()
= What it costs to move now

The useful unit is a request, priced from the state immediately before it.
Let $s$ be total input tokens, $h$ the portion available as a cache read on
the _current_ model, and $o$ generated tokens including reasoning. For model
$m$ let $w_m$, $r$ and $g_m$ denote write, read and generation prices per
million. We mark the entire input for caching. Before any refresh fees,
the cost in dollars of staying is

$ C_m(s,h,o) = 10^(-6) (w_m (s-h) + r h + g_m o). $

#data((1fr,auto,auto,auto,auto,auto),
  ("Claude model", "Fresh", "5 min write", "1 h write", "Read", "Output"),
  (
    ("Fable 5.2", "$8", "$10", "$16", "$0.20", "$40"),
    ("Opus 5.6", "$4", "$5", "$8", "$0.20", "$20"),
  ),
  [List rates per million tokens #c(3, 4). Both models price reads identically. Five-minute writes are the default throughout. Fresh rates are shown to distinguish writing a reusable input from sending an uncached one.],
)

On a switch from Fable to Opus, substitute zero for $h$ in the Opus bill.
Writing $u=s-h$ for the part Fable would have to write anyway, the
incremental cost of switching on this call is

$ 10^6 (C_O(s,0,o) - C_F(s,h,o)) = 4.8 h - 5 u - 20 o. $

The first term is the price of losing a read. A hot switch is cheaper only
if new writes and output savings outweigh that loss. At expiry, $h=0$:
the lost-read term vanishes. Equal lengths now favour Opus for every
nonempty request, even though the new write is still substantial.

#lead[Example.] An agent has 100,000 tokens of previous input, adds 2,000
and generates 1,000. If hot, staying on Fable costs \$0.08. Switching to
Opus costs \$0.53. If cold, staying costs \$1.06 and switching still costs
\$0.53. The sign of the decision changes without changing a word of input.

One can turn the same calculation into a threshold on expected output.
While hot, an immediate change in this example requires more than 23,500
generated tokens just to be cheaper on the first request. Planning a switch
solely because the destination halves the output rate misses that threshold.

This is a one-step comparison. A switch that loses money immediately may
pay off over many later turns. Conversely, one extra attempt at a repair can
consume the saving. Crucially, the price calculation above would be the same
for a model unable to use the earlier reasoning if its billed lengths were
identical. The ledger cannot establish the benefit of transfer.

#pagebreak()
= A replay without Claude calls

Our starting point is a twelve-day record of GPT-6.3 Astra coding activity,
12–23 December 2026 UTC. We replay request sizes, timing and tool indicators
and report aggregates. The underlying workload has 20,121 calls,
8,301,260 generated tokens and 1,606,470 tokens reported as reasoning.
No Claude outputs, cache hits or repair outcomes were collected.

We start a fresh segment on a conversation boundary, compaction, model
change or decrease in reported input length. This yields 309 nondecreasing
segments, 281 with a completed patch operation. Input size includes prior
cache reads. A new user message marks a new turn but need not end a segment.
One segment can contain several tasks, and a task can span segments.

At a call’s arrival we approximate elapsed time since the preceding request
started by adding its duration to the intervening idle gap. Within five
minutes we credit the _previous input_ as reusable, never the newly generated
answer. The first request in a segment is cold. Nondecreasing length is not
proof of a byte-identical prefix; this is an optimistic model of reuse.

#data((1fr,auto,auto,auto,auto),
  ("Without refresh", "Writes", "Reads", "Output", "Total USD"),
  (
    ("Fable throughout", "984.06", "474.01", "332.05", "1,790.12"),
    ("Switch after first patch", "743.57", "469.40", "196.43", "1,409.40"),
    ("Wait for expiry after patch", "731.15", "474.01", "286.50", "1,491.66"),
    ("Opus throughout", "492.03", "474.01", "166.03", "1,132.06"),
  ),
  [Repricing all 309 segments at five-minute rates. Each mixed policy starts on Fable and switches to Opus at most once per segment. Components are rounded independently. A patch is a completed tool operation, not a verified repair.],
)

Switching on the first call after a patch triggers 280 handoffs. Forgone
reads cost \$110.64 relative to a fictitious transferable cache, already
included in the bill. Waiting for the first expiry _after_ a patch eliminates
that penalty but cuts handoffs to 107. Every one of those segments is
cheaper than staying on Fable; most segments never switch. The median
cost ratio against Fable therefore remains one.

The replay freezes later tool choices, token counts and arrival times. If we
instead limit hot reads to the observed Astra read counts, Fable rises to
\$1,812.10. Treating 5% of eligible hot input as missed raises it to
\$2,951.44. The high volume of repeat reads magnifies small errors.

The immediate policy still costs less overall. It buys far less Fable
generation: 18.3% of output versus 72.6% with the delayed policy. The
right comparison depends on what one is trying to preserve.

#pagebreak()
= The price of waiting for a return

An immediate objection to switching at expiry is that an inexpensive refresh
might prevent the expiry. Where supported, a `max_tokens: 0` request can
process the marked prefix without generating an answer #c(4). We model one
such ping every 270 seconds, up to a cap $b$ after each ordinary request. For
elapsed seconds $d$, the ping count $n$ and remaining cache condition are

$ n = min(b, floor(d / 270)), quad "hot" <=> d - 270 n < 300. $

At $b=3$, pings at 270, 540 and 810 seconds extend the modelled window
to just under 1,110 seconds. Each replays the previous input at its current
model’s read rate. We pay all $b$ pings after a segment’s last request too:
a real sender cannot know that the caller will never return.

#drawing(155, [Full-trace Fable cost versus maximum refreshes per gap. Assuming perfect knowledge of the last call removes abandoned pings and shifts the cheapest tested cap from three to twelve. Lines join tested settings.],
  alt: "Without refresh Fable costs 1,790 dollars. With abandoned pings included the cost bottoms at 1,580 dollars at three; deleting those pings gives a minimum near 1,510 at twelve.")[
  #let px(n) = 48 + n * 21.6
  #let py(v) = 129 - (v - 1500)*.34
  #for (n, val) in ((1500,"1,500"),(1600,"1,600"),(1700,"1,700"),(1800,"1,800")) {
    let y = py(n)
    mark(1,y - 3,38,val,pos:right,color:quiet,size:9.5)
    seg(46,y,399,y,color:rule,thick:.5)
  }
  #for n in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16) {
    mark(px(n) - 10, 137, 20, str(n), color: quiet, size: 9.5)
  }
  #for (x, name, col) in ((85, "All pings billed", sea), (243, "Known end", rust)) {
    seg(x,7,x+19,7,color:col,thick:1.8,dash: if col==sea {"solid"} else {"dashed"})
    dot(x+9.5,7,2.5,col)
    mark(x+25,3,110,name,pos:left,weight:"semibold",color:col)
  }
  #mark(0,3,39,"USD",color:quiet,pos:right,weight:"semibold",size:9.5)
  #let counts = (0,1,2,3,4,5,6,8,10,12,16)
  #for (col, vals, best) in (
    (rust,(1790.12,1640.80,1601.14,1547.50,1539.46,1535.50,1528.69,1524.81,1510.77,1510.07,1510.75),12),
    (sea,(1790.12,1651.49,1622.52,1579.57,1582.21,1588.95,1592.83,1610.33,1617.67,1638.34,1681.79),3),
  ) {
    for (i,n) in counts.enumerate() {
      let x = px(n)
      let y = py(vals.at(i))
      if i > 0 {
        seg(px(counts.at(i - 1)),py(vals.at(i - 1)),x,y,color:col,thick:1.5,
          dash: if col==sea {"solid"} else {"dashed"})
      }
      dot(x,y,if n==best {4} else {2.4},col)
    }
  }
]

We selected three on segments starting in the first eight days, among caps
0–6, 8, 10, 12 and 16. Applied to all twelve days it buys 1,869 pings for
\$53.03, of which \$32.07 follows ended segments. Fable’s total falls from
\$1,790.12 to \$1,579.57. One-hour writes without pings cost \$1,851.10.

A 1% chance of paying a write for each ping raises the three-ping estimate
to \$1,605.55. Extending the assumed lifetime by a minute instead gives
\$1,574.15. The break-even cap depends on return times and the cost of
refreshing abandoned work; three is a fitted setting, not an API constant.

Zero-output calls have constraints. Streaming and forced tool selection, for
example, are incompatible. A refresh must still match the intended prefix.

#pagebreak()
= The first cold prefix

Fix the cap at three. On each later request, ask whether the prefix would
still be warm on Fable, accounting for pings already bought. If cold, move
to Opus and stay there. Initial calls always start on Fable under this rule.
There is no need to predict the next idle interval. Waiting for an edit or
a large prompt is an additional restriction, not part of the basic rule.

#data((1fr,auto,auto,auto,auto),
  ("Switch rule", "12 days", "Last four", "F output", "F reasoning"),
  (
    ("Fable only", "1,579.57", "410.65", "100%", "100%"),
    ("After first patch", "1,324.02", "352.15", "22.1%", "25.5%"),
    ("Cold after a patch", "1,436.60", "380.32", "85.8%", "90.1%"),
    ("Cold, input ≥ 65,536", "1,450.09", "383.92", "89.7%", "92.3%"),
    ("Cold at a new turn", "1,440.59", "380.99", "84.8%", "89.8%"),
    ("First cold, any size", "1,430.77", "377.52", "84.7%", "89.7%"),
    ("Opus only", "1,055.99", "272.34", "0%", "0%"),
  ),
  [Repriced USD, including refreshes. Differences use unrounded bills. The last four days comprise 107 segments assigned by start time. Shares refer only to that holdout: the fraction of output or reasoning tokens assigned to Fable, not a measure of transferred knowledge.],
  focus: (6,),
)

On the holdout, unrefreshed Fable costs \$480.42. Refreshing without
switching saves \$69.77. Switching then saves a further \$33.14, or 8.1% of
the refreshed Fable total. Opus with the same refresh cap is still \$105.17
cheaper than the mixed policy. No result here establishes a quality premium
for spending the difference.

The refresh choice itself is uncertain. In hindsight, six pings would have
minimised Fable’s bill in the final four days at \$408.95, while one would
have minimised the first-cold policy’s bill at \$374.91. We use neither
result to retune the comparison: the cap was chosen for Fable in the first
202 segments and held fixed for every policy.

Only 22 of 107 segments switch; 19 do so on new user turns. Three have no
earlier reported reasoning at all. The median amount before a switch is
625.5 reasoning tokens. Even when the prefix is long, the part distinctive
to preserved thinking may be small, stale or irrelevant to the new task.

Changing the trigger changes the population. Waiting for a cold request
after a patch gives 19 switches and a median of 1,567 preceding reasoning
tokens, with none at zero. This looks useful for recruiting an experiment,
but selecting on prior work would narrow the conclusion to editing sessions.

Across all twelve days, the first-cold rule switches 74 times, 64 at new
turns. The holdout is part of that total, not an independent replication.

#pagebreak()
= A control that never switches

One can buy an intermediate price without transferring anything. Independently
assign each whole segment to Fable with probability $p$ and to Opus otherwise.
With fixed trajectories and the same ping cap, the expected bill is linear.
For single-model costs $C_F,C_O$ and target bill $B$, choose

$ p = (B - C_O) / (C_F - C_O) approx (377.52 - 272.34) / (410.65 - 272.34) approx 0.760. $

This lottery puts 76.0% of reasoning tokens on Fable in expectation. The
first-cold rule assigns 89.7% at the same expected spend. It also assigns
82.1% of calls and 84.1% of patch operations to Fable. These are allocation
statistics. A model that needs more reasoning for the same result would look
better by the first measure while being less efficient.

#drawing(146, [Holdout spend in USD (horizontal) and share of reasoning tokens assigned to Fable (vertical). The line mixes whole segments randomly. The post-patch policy spends heavily for its Fable share.],
  alt: "The first-cold policy is above the random allocation line, while the immediate patch policy is well below it. First-input selection is an intermediate control.")[
  #let px(cost) = 40 + (cost - 272.34)*2.45
  #let py(r) = 119 - 1.05*r
  #for p in (0,25,50,75,100) {
    mark(0,py(p) - 3.5,32,str(p)+"%",pos:right,color:quiet,size:9.4)
    seg(38,py(p),397,py(p),color:rule,thick:.45)
  }
  #for (d, s) in ((272.34,"$272"), (300,"$300"), (350,"$350"), (400,"$400")) {
    mark(px(d) - 21,129,42,s,color:quiet,size:9.5)
  }
  #seg(px(272.34),py(0),px(410.65),py(100),color:quiet,thick:1.25,dash:"dashed")
  #for (d, p, col) in ((272.34,0,quiet),(410.65,100,quiet),(352.15,25.5,rust),(349.51,66.4,sea),(377.52,89.7,sea)) {
    dot(px(d),py(p),3.6,col)
  }
  #mark(47,105,49,"Opus",pos:left,color:quiet)
  #mark(343,0,51,"Fable",pos:left,color:quiet)
  #mark(39,53,98,"Random mix",pos:left,color:quiet)
  #seg(101,62,164,80,color:quiet,thick:.65)
  #mark(114,38,107,"Small first input",pos:right,color:sea,weight:"semibold")
  #mark(188,15,101,"First cold",pos:right,color:sea,weight:"semibold")
  #mark(245,88,140,"After first patch",pos:left,color:rust,weight:"semibold")
]

#lead[The denominator matters.] Assigning Fable only to segments starting
at or below 32,768 tokens costs \$349.51 and places 66.4% of reasoning
there. Switching immediately after a patch costs slightly _more_ (\$352.15)
and places just 25.5% there. Yet neither percentage specifies how many
repairs would pass a test.

If these holdout costs applied to equal sets of repair tasks, the mixed
policy would need 38.6% more verified repairs than Opus alone to break
even on cost per repair. Against Fable it could afford to retain about 91.9%
of the repairs. The trace has no such repair labels. These ratios set a
standard for a future test; they do not score this workload.

#pagebreak()
= The experiment that identifies transfer

Repeated routing and cache refreshes already have practical precedents
#c(5, 6, 7). The unresolved question is narrow: _does Opus repair more
defects when it can use Fable’s earlier thinking?_ Comparing two model
bills cannot identify that effect.

#lead[Recruit at natural expiries.] Start real coding tasks on Fable, using
a fixed refresh policy. At the first eligible expiry after a completed
response, snapshot the checkout, tool state and next input. Record whether
the next request starts a user turn and whether earlier thinking is present.
Report the fraction eligible among all starts. Never count a cold initial
request as a transfer.

#lead[Branch from one state.] Continue on Fable; continue on Opus with
the full returned history; and start a separate Opus request with the same
visible history and tool state alone. The latter two form the primary pair.
Keep the full branch’s system prompt, tools, order and returned blocks intact
in the same eligible account. Check for dropped blocks and prefix errors
#c(1, 8). Verify that cold branches cannot warm one another. A missing-history
control must be valid in its own right.

#lead[Isolate the effect.] Randomise branch order and use multiple seeds.
Stratify by new turn, prior patch and amount of earlier reasoning. The cases
without earlier thinking are a negative control: a systematic gap there
would signal a difference in how the two Opus requests were built or served.
Count rejected transfers and recovery work rather than discarding them.

#lead[Measure the whole policy.] Also run Opus from the original task,
Fable throughout and a conventional plan–execute switch #c(9). Match tool
limits and dollar ceilings. Use isolated builds and hidden functional checks;
charge preparation, pings, lost cache reads, retries and recovery. Compare
paired success at a fixed continuation budget, then cost per verified repair
and latency across all starts. Report uncertainty by task and repository.
Prefer the mixed policy only if preserved history helps over visible history
and the full policy beats the best simpler control without delaying repairs.

#sources((
  ("https://platform.claude.com/docs/en/build-with-claude/preserved-thinking#which-model-switches-keep-reasoning", [Anthropic. _Preserved thinking._ Model-switch compatibility and account scope.]),
  ("https://platform.claude.com/docs/en/build-with-claude/resumption-requests", [Anthropic. _Resumable Messages requests and limits._ Fields that can change.]),
  ("https://platform.claude.com/docs/en/about-claude/pricing", [Anthropic. _Pricing._ Fable 5.2 and Opus 5.6 list rates. December 2026.]),
  ("https://platform.claude.com/docs/en/build-with-claude/prompt-caching", [Anthropic. _Prompt caching._ Entry lifetime, pre-warming and zero-output restrictions.]),
  ("https://arxiv.org/abs/2612.10269", [_Relay-Router: A Model Routing System for Real-World Agents._ arXiv:2612.10269 (2026).]),
  ("https://github.com/karanb192/cache-tax", [_cache-tax._ Claude Code prefix refresh and cold-send cost estimates. Software repository.]),
  ("https://github.com/jhammond045/subsimmer", [_subsimmer._ Refreshing subagent caches during long tool operations. Software repository.]),
  ("https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks", [Anthropic. _Prefix checks on thinking blocks._ Validation rules and mismatch outcomes.]),
  ("https://code.claude.com/docs/en/model-config", [Anthropic. _Claude Code model configuration._ The `opusplan` model setting.]),
))
