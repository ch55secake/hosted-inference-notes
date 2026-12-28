"use strict";
(() => {
  const id = key => document.getElementById(key);
  const data = JSON.parse(id("dataset").textContent);
  const number = value => value.toLocaleString("en-GB", {maximumFractionDigits: 0});
  const pct = value => (100 * value).toFixed(2).replace("-", "−") + "%";
  const field = key => id(key).value;
  const write = (key, text) => { id(key).textContent = text; };
  const on = (keys, f) => {
    for (const key of keys.split(" ")) id(key).addEventListener("input", f);
  };
  const titles = {sonnet_56:"Claude Code · Sonnet 5.6", opus_56:"Claude Code · Opus 5.6",
    astra_63:"Codex · GPT-6.3 Astra", opencode:"OpenCode · GPT-6.3 Astra"};
  const track = value =>
    `<div class="track" aria-hidden="true"><div class="fill" style="width:${Math.max(0, Math.min(100, 100 * value))}%"></div></div>`;
  const graph = (value, secondary = false) =>
    `<div class="barline ${secondary ? "secondary" : ""}">${track(value)}<b>${pct(value)}</b></div>`;
  const labelled = (label, num, total) =>
    `<div class="trackhead"><span>${label}</span><b>${number(num)} / ${number(total)}</b></div>${graph(num / total)}`;
  function navigate() {
    const views = Array.from(document.querySelectorAll("main > section"));
    const selected = views.find(s => "#" + s.id === location.hash) || views[0];
    for (const view of views) view.hidden = view !== selected;
    for (const link of document.querySelectorAll("nav a")) {
      if (link.hash === "#" + selected.id) {
        link.setAttribute("aria-current", "page");
        const nav = link.parentElement;
        nav.scrollLeft = Math.max(0, link.offsetLeft - nav.offsetLeft - 36);
      } else link.removeAttribute("aria-current");
    }
    if (location.hash) id("main").focus({preventScroll:true});
    window.scrollTo(0, 0);
  }
  document.querySelector(".skip").addEventListener("click", e => {
    e.preventDefault(); id("main").focus();
  });
  window.addEventListener("hashchange", navigate);
  for (const select of document.querySelectorAll(".level")) {
    for (const n of [4096,8192,16384]) select.add(new Option(number(n), String(n), n === 8192, n === 8192));
  }
  function observer() {
    const group = field("observerGroup"), mode = field("observerCount");
    const d = data.observer[group][mode][field("observerGuard")];
    write("observerShare",pct(d.tp/d.large));
    write("observerHits",`${number(d.tp)} of ${number(d.large)} large inputs flagged`);
    const stats = [[number(d.n),"All decisions"],[pct(d.tp/d.flagged),"Warning precision"],
      [number(d.fp),"False alarms"],[number(d.fn),"Large inputs missed"]];
    id("observerStats").innerHTML = stats.map(([v,s]) => `<div class="stat"><b>${v}</b><span>${s}</span></div>`).join("");
    id("observerVolume").innerHTML=labelled("Large input volume flagged",d.captured,d.volume);
    const messages={
      bound:"Tool warnings require the local lower bound to reach the threshold. The real input may still differ from the formula.",
      estimated:"The fitted rule uses the ordinary text splitter and one coefficient learned on the 25 development sessions.",
      complete:"The full rule counts each supported tool result with the local dictionary. The next cache read remains uncertain."
    };
    write("observerMode",messages[mode]);
    write("observerBytes",mode==="complete"?"3.61 MB":"13.4 KB");
    write("observerFiles",mode==="complete"?"Optional dictionary, plus 13.4 KB of source. The client and runtime are separate.":
      "Six source modules. No tokenizer dictionary or model service is needed. The client and runtime are separate.");
    const text=(key,label)=>{
      const v=data.conditional[key][mode];
      return `${label} · ${number(v.tp)} of ${number(v.large)} large inputs and ${number(v.fp||0)} false alarms across ${number(v.n)} pairs.`;
    };
    write("observerPairs",text("reserved","Comparison sessions")+" "+text("trials","Earlier repairs"));
  }
  on("observerGroup observerCount observerGuard",observer);
  observer();
  function warning() {
    const d = data.risk[field("sample")][field("threshold") + "_" + field("rule")];
    write("detected", pct(d.tp / d.large));
    write("reacted", `${number(d.tp)} of ${number(d.large)} large inputs flagged`);
    const stats = [[number(d.n),"All decisions"],[pct(d.tp / (d.tp + d.fp)),"Alert precision"],
      [number(d.fp),"False alarms"],[number(d.fn),"Large inputs missed"]];
    id("sideStats").innerHTML = stats.map(([v,s]) => `<div class="stat"><b>${v}</b><span>${s}</span></div>`).join("");
    id("cover").innerHTML = labelled("Large input volume flagged", d.captured, d.volume);
    write("coverageNote", "Volume counts all fresh units on inputs at or above the threshold. Decisions with unusable zero counts stay in the denominator. A return requires a user or synthetic event and a prior prompt at least as large as the threshold.");
  }
  function compute() {
    const fields = ["prior","visible","reason","texts","tools","grep"].map(id);
    const [p,out,reason,texts,n,g] = fields.map(el => el.valueAsNumber);
    if (fields.some(el => !el.validity.valid || !Number.isSafeInteger(el.valueAsNumber)) || g > n) {
      write("calculation", "Enter whole counts in range. The grep count cannot exceed the tool count.");
      return;
    }
    const growth = out + reason + texts + 2 + 8 * n + g;
    write("calculation", `Estimated growth ${number(growth)} · Next prompt ${number(p + growth)} · Fresh input ${number(growth + 3)}`);
  }
  function transfer() {
    id("compare").innerHTML = Object.keys(titles).map(k => {
      const row = data.models[k];
      const d = row[field("est") + "_" + field("otherLimit")] || row["standard_" + field("otherLimit")];
      return `<div class="comparison"><div class="rowname"><strong>${titles[k]}</strong><small>${number(d.tp)} of ${number(d.tp + d.fn)} large · ${number(d.fp)} false alarms</small></div>` +
        graph(d.tp / (d.tp + d.fn)) + graph(d.taken / d.volume, true) + "</div>";
    }).join("");
  }
  function calls() {
    const d = data.actions[field("cohort")];
    const syntax = field("syntax");
    id("quotes").disabled = syntax === "none";
    const groups = +field("groups"), quotes = syntax === "none" ? 0 : +field("quotes");
    write("gOut", groups + "%"); write("qOut", quotes + "%");
    const saved = (d.grouping * groups + (d[syntax] || 0) * quotes) / 100;
    const rate = saved / d.generated;
    write("share", pct(rate)); id("share").classList.toggle("negative", rate < 0);
    write("projected", "Projected reduction in generation");
    write("basis", `${number(Math.abs(saved))} ${rate < 0 ? "extra" : "fewer"} units against ${number(d.generated)} over ${d.sessions} sessions.`);
    id("target").innerHTML = `<div class="trackhead"><span>Reduction in generation</span><b>10% target</b></div>${track(rate / .2)}`;
    const msg = syntax === "none" || !quotes ? "No patch savings or label overhead are modeled." :
      `Labeling every eligible read adds an estimated ${number(d.view_delta)} input units before repeats. The replay contains ${number(d.patches)} completed patches.`;
    write("assumptions", msg + " Input and generation are counted separately.");
  }

  // A row includes its terminating LF. Only the numbers of rows reach the result markup.
  const examples = {
    shift:["alpha\nbeta\ngamma\n","first\nalpha\nbeta\ngamma\n"],
    repeat:["start\nx\nx\nend\n","start\nx\nend\n"],
    change:["one\ntwo\nthree\n","one\nTWO\nthree\n"]
  };
  function matching(a, b) {
    const n = a.length, m = b.length;
    const grid = () => Array.from({length:n + 1}, () => new Uint16Array(m + 1));
    const left = grid(), right = grid();
    for (let i = 0; i < n; ++i) for (let j = 0; j < m; ++j)
      left[i + 1][j + 1] = a[i] === b[j] ? left[i][j] + 1 : Math.max(left[i][j + 1], left[i + 1][j]);
    for (let i = n - 1; i >= 0; --i) for (let j = m - 1; j >= 0; --j)
      right[i][j] = a[i] === b[j] ? right[i + 1][j + 1] + 1 : Math.max(right[i + 1][j], right[i][j + 1]);
    const ranks = Array.from({length:left[n][m]}, () => []);
    for (let i = 0; i < n; ++i) for (let j = 0; j < m; ++j)
      if (a[i] === b[j] && left[i][j] + 1 + right[i + 1][j + 1] === ranks.length)
        ranks[left[i][j]].push(`${i + 1} → ${j + 1}`);
    return ranks;
  }
  function match() {
    const lines = key => field(key).match(/[^\n]*\n|[^\n]+$/g) || [];
    const a = lines("old"), b = lines("new");
    if (a.length > 80 || b.length > 80) {
      write("match", "Use at most 80 lines per version."); return;
    }
    const ranks = matching(a, b);
    const certain = ranks.filter(v => v.length === 1).flat();
    const options = ranks.filter(v => v.length > 1).flat();
    const list = (v, cls) => v.length ? `<div class="lines">${v.slice(0,50).map(pair =>
      `<span class="${cls}">${pair}</span>`).join("")}${v.length > 50 ? `<span>+${v.length - 50} more</span>` : ""}</div>` : "";
    const changes = a.length + b.length - 2 * ranks.length;
    id("match").innerHTML = `<strong>${certain.length} forced pairs · ${ranks.length} matched lines · ${changes} insertions or deletions</strong>` +
      list(certain, "forced") + (options.length ? "<p>Possible pairs with competing matches</p>" + list(options, "uncertain") : "");
  }
  function setExample() {
    const pair = examples[field("case")];
    if (pair) [id("old").value, id("new").value] = pair;
    match();
  }
  function versions() {
    const d = data.versions;
    id("evidence").innerHTML = labelled("Same version", d.native_full, d.items) +
      labelled("Same text at the same address", d.coordinate_full, d.items) +
      labelled("Allow forced movement", d.moved_full, d.items);
    write("reuse", `Allowing movement adds ${d.moved_full - d.native_full} fully covered reads over the same-version rule. Whole decisions covered remain at ${d.moved_whole} of ${d.all_read_eligible} eligible read-only decisions.`);
    const all = data.buffers.all, row = data.buffers["lru_" + field("capacity")];
    write("buffer", `${number(row.calls)} of ${number(all.calls)} reads · ${pct(row.bytes / all.bytes)} of file bytes · At most ${(row.upper_ms / 1000).toFixed(3)} seconds saved on timed hits.`);
  }
  function duration() {
    const recovered = +field("recovery");
    write("recovered", recovered + "%");
    const ranges = [];
    id("cost").innerHTML = ["sonnet_56","opus_56"].map(key => {
      const row = data.term[key], d = row[field("band") + "_" + field("policy")];
      const penalty = 39 * d.forfeit + 15 * d.writes;
      const rate = (39 * d.convert * recovered / 100 - penalty) / row.baseline;
      const needed = (row.baseline / 10 + penalty) / (39 * d.convert);
      const name = titles[key].split(" · ")[1];
      const [low, high] = d.bounds[field("lag")];
      ranges.push(`${name} ranges from ${pct(low)} to ${pct(high)}`);
      const condition = needed <= 1 ? `Reaching 10% requires ${pct(needed)} of possible hits.` : "Even full conversion falls short of 10%.";
      return `<article><h3>${name}</h3><b class="${rate < 0 ? "negative" : ""}">${pct(rate)}</b><p>${condition}</p><p>${d.switch} attempts switch. With full conversion the equal-task average is ${pct(d.equal)}.</p></article>`;
    }).join("");
    write("lagResult", "With full conversion, " + ranges.join(". ") + ". These intervals vary request start times and hold conversion at 100% regardless of the slider above.");
  }
  const capLabels = {all_tools:"All tools",shell:"Shell only",watch_word:"Watch word",direct_interval:"Direct watches"};
  const sample = data.clocks.reserved;
  const caps = Object.keys(sample.caps.all_tools.gain_by_cap_ms).map(Number).sort((a,b) => a-b);
  id("waitCap").max = caps.length;
  const seconds = ms => (ms / 1000).toLocaleString("en-GB", {maximumFractionDigits:3});
  const phaseNames = {first:"Before first token",after:"After first token",stream:"Both stream phases",service:"All tool service"};
  for (const rate of Object.keys(sample.stages.first.gain_ms).map(Number).sort((a,b) => a-b)) {
    id("uniform").add(new Option(rate + "% shorter",String(rate),rate === 20,rate === 20));
  }
  const bar = (title,note,m,den) =>
    `<div class="trackhead"><strong>${title}</strong><span>${note}</span></div>${graph(m / den)}`;
  function waiting() {
    const d = data.clocks[field("waitCohort")];
    const t = d.clock.duration_ms, selected = d.caps[field("waitMode")];
    const cap = caps[+field("waitCap")];
    const value = entry => cap ? entry.gain_by_cap_ms[cap] : entry.maximum_ms;
    const shown = cap ? seconds(cap) + " s" : "Full allowance";
    write("waitSeconds",shown);
    id("waitCap").setAttribute("aria-valuetext",shown);
    write("waitShare",pct(value(selected) / t));
    const stats = [[number(selected.calls),"Eligible calls"],[number(selected.positive),"Batches with a gain"],
      [number(value(selected)/1000),"Seconds removed"],[number(t/1000),"Timed seconds"]];
    id("waitStats").innerHTML = stats.map(([v,s]) => `<div class="stat"><b>${v}</b><span>${s}</span></div>`).join("");
    const target = selected.minimum_integer_ms;
    write("waitNeed",target ? `Reaching 10% requires at least ${seconds(target)} seconds of allowance per selected call.` :
      (selected.calls ? "Even the full allowance falls short of 10%." : "No calls in these sessions match this screen."));
    write("waitDetail",`${number(d.clock.timed)} of ${number(d.clock.decisions)} decisions have a clock. ${number(d.clock.incomplete)} timed decisions with incomplete tool records receive no credit. Counts of seconds are rounded.`);
    id("waitComparison").innerHTML = Object.entries(capLabels).map(([k,label]) =>
      bar(label,number(d.caps[k].calls) + " calls",value(d.caps[k]),t)).join("");
  }
  function generation() {
    const d = data.clocks[field("genCohort")], t = d.clock.duration_ms;
    const name = field("genMode"), key = field("genBase"), timing = field("genLaunch");
    const q = d.edit[name], g = d.edit.group;
    // Putting every launch at stream end subtracts a fixed overlap from time removed.
    const delayed = r => key === "half" ? r.batch - r.amount / 2 :
      key === "visible" ? r.visible_batch : r.batch;
    let saved = q[key];
    if (timing === "batch") saved = delayed(q);
    else if (timing === "delay_group" && name !== "patch") saved += delayed(g) - g[key];
    write("genShare",pct(q.delta/d.generated)); write("genTime",pct(saved/t));
    id("genTime").classList.toggle("negative",saved < 0);
    write("genUnits",`${number(q.delta)} fewer units out of ${number(d.generated)}.`);
    write("genSeconds",`${number(Math.abs(saved)/1000)} seconds ${saved<0 ? "added" : "removed"} out of ${number(t/1000)}.`);
    write("genNote",`${number(q.turns)} changed decisions. Full adoption is assumed. The stream starts at the recorded time and each tool keeps its original service duration.`);
    const x = field("uniform");
    id("phaseComparison").innerHTML = Object.entries(phaseNames).map(([k,title]) => {
      const z = d.stages[k];
      const label = z.target_fraction === null ? "Target unreachable" : "Target " + pct(z.target_fraction);
      return bar(title,label,z.gain_ms[x],t);
    }).join("");
    const price = d.price;
    write("priceInfo",`For these sessions, with free-form quotes, grouped calls and proportionally moved launches, 10% less time requires ${(price.all.minimum/1e6).toFixed(3)} times the local proportional reduction. Charging a fixed time per deleted unit instead requires ${(price.us.minimum/1000).toFixed(3)} ms per unit.`);
  }
  on("waitCohort waitMode waitCap", waiting);
  on("genCohort genMode genBase genLaunch uniform", generation);
  waiting(); generation();
  on("sample threshold rule", warning);
  on("prior visible reason texts tools grep", compute);
  on("est otherLimit", transfer);
  on("groups quotes cohort syntax", calls);
  on("old new", () => { id("case").value = "edit"; match(); });
  on("case", setExample);
  id("reverse").addEventListener("click", () => {
    [id("new").value, id("old").value] = [field("old"), field("new")];
    id("case").value = "edit"; match();
  });
  on("capacity", versions);
  on("policy band recovery lag", duration);
  warning(); compute(); transfer(); calls(); versions(); setExample(); duration(); navigate();
})();
