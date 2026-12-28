// Inputs come solely from explorer.py. URL fragments select existing sections.
const el = id => document.getElementById(id);
const value = id => el(id).value;
const write = (id, markup) => { el(id).innerHTML = markup; };
const say = (id, text) => { el(id).textContent = text; };
const num = n => Number(n).toLocaleString("en-US", {maximumFractionDigits:3});
const pct = (n, d) => d ? (100*n/d).toFixed(2)+"%" : "—";
const sign = n => (n>0 ? "+" : n<0 ? "−" : "") + num(Math.abs(n));
const entries = Object.entries;
const amount = (x, field) => x.reduce((n,q) => n+Number(q[field]),0);
const change = (ids, fn) => ids.split(" ").forEach(id => el(id).addEventListener("change", fn));

function options(id, choices, initial) {
  const select = el(id);
  select.replaceChildren();
  for (const [key, title] of entries(choices)) select.add(new Option(title,key));
  if (initial !== undefined) select.value = initial;
}

function stats(cells) {
  return `<div class="stats">${cells.map(([title,n]) =>
    `<div class="stat"><b>${n}</b>${title}</div>`).join("")}</div>`;
}

function meter(x, signed=false) {
  const w = Math.min(1,Math.abs(x)||0) * (signed?50:100);
  const l = signed?(x<0?50-w:50):0;
  return `<svg class="meter" viewBox="0 0 100 5" preserveAspectRatio="none" aria-hidden="true">
    <rect x="${l}" width="${w}" height="5" class="${x<0?'negative':''}"/>
    ${signed?'<line x1="50" y1="0" x2="50" y2="5"/>':''}</svg>`;
}

function table(caption, topics, data, active="", narrow=false) {
  return `<table class="${narrow?'':'measurements'}">
    <caption class="sr">${caption}</caption>
    <thead><tr>${topics.map(k=>`<th scope="col">${k}</th>`).join("")}</tr></thead>
    <tbody>${data.map(([key,name,...items])=>
      `<tr data-key="${key}" class="${active===key?'strong':''}"><th scope="row">${name}</th>
        ${items.map((n,i)=>`<td data-title="${topics[i+1]}">${n}</td>`).join("")}</tr>`).join("")}
    </tbody></table>`;
}

function route() {
  const all = Array.from(document.querySelectorAll("main section"));
  const id = all.some(s=>"#"+s.id===location.hash) ? location.hash.slice(1) : "versions";
  all.forEach(s=>{s.hidden = s.id!==id;});
  document.querySelectorAll("nav a").forEach(a=>{
    if (a.hash==="#"+id) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  document.title = el(id).querySelector("h1").textContent+" · Hosted Inference Notes";
  if (location.hash!=="#study") window.scrollTo(0,0);
}

let first=0, second=0;
const schedule = () => D.cases[value("scenario")];
function restore() {
  first=schedule().a;
  second=schedule().b;
  draw();
}

function draw() {
  const q=schedule(), v=q.states, final=v[v.length-1];
  const observed=first===q.a && second===q.b;
  const price=v[first][0], fee=v[second][1], total=price+fee;
  const current=final[0]+final[1];
  const present=price===final[0] && fee===final[1];
  const coherent=v.slice(first,second+1).some(([p,f])=>p===price && f===fee);
  const exists=v.some(([p,f])=>p===price && f===fee);
  const passing=v.some(([p,f])=>p+f===20);
  const pass=total===20, correct=current===20;
  say("source-kind",observed?`Recorded in ${q.n} runs`:"Simulated read order");
  el("source-kind").classList.toggle("sim",!observed);
  el("reset").disabled=observed;
  const button=(j,k,n,chosen)=>{
    const what=k==="a"?"price":"fee";
    return `<button type="button" data-pick="${k}" data-index="${j}" aria-label="Read ${what} ${n} at version ${j}" aria-pressed="${j===chosen}" ${j>q.last?"disabled":""}>${n}</button>`;
  };
  write("states",v.map(([p,f],i)=>{
    const title=i===0?"At launch":p!==v[i-1][0]?"Price edited":f!==v[i-1][1]?"Fee edited":"Memo edited";
    const mark=p+f===20;
    return `<tr><th scope="row">${title}<small>v${i}${i===v.length-1?" · final":""}</small></th>
      <td>${button(i,"a",p,first)}</td><td>${button(i,"b",f,second)}</td>
      <td><span class="status ${mark?'ok':'bad'}">${p+f} ${mark?"pass":"fail"}</span></td></tr>`;
  }).join(""));
  say("gesture",q.last<v.length-1 ? "The edit happens after the check exits. Both reads are locked to the launch version." :
    q.last===0 ? "There is only one version in this schedule." :
    "Select a price and a fee to move the reads. The fee is always read second, so the other read may move too.");
  write("seen",`${price} + ${fee} = <b>${total}</b>`);
  const exit=(pass,label)=>`<span class="${pass?"ok":"bad"}">${label} · ${pass?"pass":"fail"}</span>`;
  write("reported",exit(pass,pass?0:1));
  write("expected",exit(correct,`${final[0]} + ${final[1]} = ${current}`));
  let text;
  if (!q.trust) text="The inputs happen to match. The receiver lacks proof that the input list is complete, so it withholds attribution.";
  else if (!exists && !passing && pass) text="Every version on disk fails. The check passed on a pair of values that never existed together.";
  else if (!exists) text="The two values never existed together. A separate intermediate version happens to pass.";
  else if (!coherent) text="The values occurred together outside the two reads. They never coexisted during the read interval.";
  else if (present) text=`The inputs match at delivery. This ${pass?"pass":"failure"} applies to the current files.`;
  else if (pass===correct) text="The check read different inputs. Its exit happens to agree with the current test.";
  else if (q.last<v.length-1) text="The result was current when the check finished. An edit before delivery changed the answer.";
  else text=`The test read an earlier version. A new check would ${correct?"pass":"fail"}.`;
  say("reason",text);
}
el("states").addEventListener("click",e=>{
  const btn=e.target.closest("button");
  if (!btn || btn.disabled) return;
  const n=Number(btn.dataset.index), a=btn.dataset.pick==="a";
  if (a) { first=n; second=Math.max(first,second); }
  else { second=n; first=Math.min(first,second); }
  draw();
  el("states").querySelectorAll("button")[2*n+(a?0:1)].focus({preventScroll:true});
});
function cross() {
  const f=D.field[value("field-panel")];
  write("cross",`<p class="big">${f.over} of ${f.passes}</p>${meter(f.over/f.passes)}
    <p>passing notices arrived after another patch. The group has ${num(f.n)} linked background results in total.</p>
    <p>Of ${num(f.reports)} reports, <b>${f.post}</b> followed such a pass. In <b>${f.open_report}</b>, at least one of those passes had no newer recognised success launched after the intervening edit.</p>`);
}

function switchSuite() {
  const name=value("suite"), search=name==="filtered", demo=name==="checks";
  const cases={any:"All programs",pass:"Passing",wrong:"Wrong result"};
  if (demo) cases.syntax="Syntax error";
  options("case",cases);
  el("length-label").hidden=search;
  options("length",demo?{all:"Both lengths",2:"2 lines",24576:"24,576 lines"}:{all:"Both lengths",32:"32 tests",4096:"4,096 tests"},"all");
  say("side-label",search?"Search term":"View");
  options("side",search ? {any:"All terms",all:"Checking",diagnostic:"FAIL",absent:"NO_SUCH_MARK"} :
    {any:"Head and tail",head:"Head",tail:"Tail"});
  checks();
}

function checks() {
  const name=value("suite"), side=value("side"), size=value("length"), program=value("case");
  const records=D.trials[name].filter(q=>
    (program==="any" || q.case===program) &&
    (name==="filtered" || size==="all" || q.n===Number(size)) &&
    (side==="any" || q.side===side || q.rule==="direct"));
  const data=[];
  for (const [rule,title] of entries(D.methods)) {
    const z=records.filter(q=>q.rule===rule);
    if (!z.length) continue;
    const fraction=key=>amount(z,key)+" / "+z.length;
    data.push([rule,title,fraction("complete"),z.filter(q=>q.exit===q.ref).length+" / "+z.length,
      fraction("correct"),z.filter(q=>q.exit===0 && q.ref!==0).length,
      num(Math.round(10*amount(z,"bytes")/z.length)/10)]);
  }
  const note=name==="filtered" ? "The search can return no matches when a suite passes. Keeping the two statuses separate preserves that successful exit." :
    name==="framework" ? "Direct requests the full result and is subject to client truncation. The same direct control appears for each side. Other methods request eight lines." :
    "Length counts generated lines on each side of the verdict. The view requests the first or last eight lines.";
  write("check-result",`<h2>${records.length} recorded trials</h2>`+
    table("Check outcomes",["Method","Finished","Exit agrees","Correct","False pass","Mean result bytes"],data,name==="filtered"?"separate":"view")+
    `<p class="note">${note} A false pass is a zero exit for a program expected to fail. Byte counts cover the returned tool result.</p>`);
}
function chart(items, labels, scale, signed=false) {
  return `<div class="chart">${entries(items).map(([key,n])=>
    `<div class="bar" data-key="${key}"><span>${labels[key]}</span>${meter(n/scale,signed)}<b class="${n<0?'bad':''}">${signed?sign(n):pct(n,scale)}</b></div>`).join("")}</div>`;
}

function loops() {
  const mode=value("mode"), wt=value("weight"), x=D.main[value("loop-panel")][mode];
  const t=x.scope, total=t[wt];
  const scale=wt==="ms" || wt==="capped"?num(total/1000)+" s":num(total);
  const bars=(rows,labels)=>chart(Object.fromEntries(entries(rows).map(([k,r])=>[k,r[wt]])),labels,total);
  write("loop-result",stats([["Decisions",num(t.n)],["Recognised results",num(x.returned)],["Exact windows",num(x.closed)],["Selected denominator",scale]])+
    `<div class="duo"><article><h2>After a failed check</h2>${bars(x.corrections,D.tags)}
    <p class="note">“After the result” counts only positions after the failure became visible. The entire remaining run needs no recheck. All bars show shares of the selected denominator.</p></article>
    <article><h2>Apparent inactivity</h2>${bars(x.flags,D.loss)}
    <p class="note">The broad union counts each position once. ${mode==="notices"?"The residual excludes equal-endpoint patches, all-error decisions and empty decisions.":"Residual unions use the linked-notice boundary only."} A reversal can be a useful experiment.</p></article></div>`);
}

function clock() {
  const k=value("threshold"), x=D.alarms[k], total=D.main.reserved.notices.scope.ms;
  const list=entries(D.alarms).map(([t,v])=>[t,t+" s",v.hits,v.wrong,num(v.lead_ms/1000),pct(v.lead_ms,total)]);
  write("raw-clock",stats([["Transport alarms",x.hits+" / 40"],["Other alarms",x.wrong],["Raw lead",num(x.lead_ms/1000)+" s"],["Share of recorded time",pct(x.lead_ms,total)]])+
    `<div class="alarm-table">${table("Deadline comparison",["Limit","Transport","Other","Lead in seconds","Time share"],list,k)}</div>`);
}

function awake() {
  const z=D.sleep[value("wake")][value("pad")];
  write("awake",`<p class="big">${z.hit_covered_adjusted} of ${z.hit_covered}</p><p>covered transport alarms still cross 300 seconds after excluding sleep. Across these jobs, ${num(z.known_remaining/1000)} of ${num(z.known_lead/1000)} seconds of raw lead remain beyond the adjusted threshold.</p><p>${z.hit_uncovered} of ${z.hit_n} transport alarms lack coverage. Their adjusted lead is unknown.</p>`);
}

function review() {
  const frame=D.review[value("review-panel")], t=frame.scope;
  const ms=Number(value("setup")), lag=el("lag").selectedIndex;
  const scale=ms*t.reports;
  const rows=entries(D.labels).map(([key,name])=>{
    const r=frame.rules[key], ben=r.overlap[ms][lag];
    return [key,name,num(r.issued),num(r.useful),num(r.discarded),r.twice===null?"—":num(r.twice/2),num(ben)+meter(scale?ben/scale:0)];
  });
  write("review-result",`<h2>${num(t.versions)} changes · ${num(t.reports)} eligible reports</h2>`+
    table("Preparation policy comparison",["Start rule","Started","Retained","Discarded","Median lead in ms","Overlap in ms"],rows,"hybrid250")+
    `<p class="note">${t.reports?`Bars use a maximum of ${num(scale)} ms across all eligible reports. Each hybrid rule starts at the first of its delay and the final label, while the change remains eligible.`:"This panel has no eligible report under the stricter version rule."}</p>`);
}

function writing() {
  const x=D.test[value("arm")][value("indices")];
  const bars=(counts,names)=>chart(counts,names,Math.max(1,...Object.values(counts).map(Math.abs)),true);
  write("writing-result",stats([["Matched issues",x.pairs],["Before writing",sign(-x.before)],["From the first write",sign(x.after)],["Across both segments",sign(x.total)]])+
    `<div class="duo"><article><h2>Calls from the first write</h2>${bars({a:x.delta_look,b:x.delta_write,c:x.delta_check,d:x.delta_other,e:x.delta_uninvoked},{a:"Inspection",b:"Likely write",c:"Check",d:"Other",e:"Uninvoked"})}
    <p class="note">The pairs cover ${x.projects} repositories. ${x.a_pass} earlier-writing and ${x.b_pass} later-writing attempts passed. Each chart has its own scale, with zero at the centre.</p></article>
    <article><h2>Relative to a failure signal</h2>${bars({a:x.pre,b:x.tail},{a:"Before, at or without a signal",b:"Strictly after a signal"})}
    <p class="note">${x.marked} pairs have a recognised signal in at least one attempt. Their entire second segments contribute ${sign(x.gap)} calls. Only the second bar requires the call to follow a signal in that same attempt.</p></article></div>`);
}

options("scenario",Object.fromEntries(entries(D.cases).map(([key,v])=>[key,v.title])),"phantom");
options("field-panel",D.panels);
options("loop-panel",D.panels);
options("suite",D.suites,"framework");
options("threshold",Object.fromEntries(entries(D.alarms).map(([k])=>[k,k+" seconds"])),"300");
options("review-panel",Object.fromEntries(entries(D.panels).filter(([key])=>D.review[key])),"reserved");
const delays=values=>Object.fromEntries(values.map(n=>[n,n+" ms"]));
options("setup",delays([100,250,500,1000]),"250");
options("lag",delays([0,25,100,250]),"100");
options("arm",D.arms);
options("indices",D.pairs);
const policies=entries(D.rules).map(([key,name])=>{
  const q=D.scores[key];
  return [key,name,q.current,q.different,q.wrong,q.false_pass];
});
write("policies",table("Attribution rules",["Accept when","Current","Different","Wrong","False pass"],policies,"receipt",true));
change("scenario",restore);
el("reset").addEventListener("click",restore);
change("field-panel",cross);
change("suite",switchSuite);
change("case side length",checks);
change("mode weight loop-panel",loops);
change("threshold",clock);
change("wake pad",awake);
change("review-panel setup lag",review);
change("arm indices",writing);
document.querySelector(".skip").addEventListener("click", e=>{
  e.preventDefault();
  el("study").focus();
  el("study").scrollIntoView();
});
window.addEventListener("hashchange",route);
restore();
cross();
switchSuite();
loops();
clock();
awake();
review();
writing();
route();
function middle(items) {
  const ns=items.slice().sort((a,b)=>a-b);
  const n=ns.length;
  return (ns[Math.floor((n-1)/2)]+ns[Math.floor(n/2)])/2;
}

function verdict(){
  const chosen=value("caller"), truth=value("truth"), hold=value("hold");
  const all=D.delivery.host.filter(z=>(truth==="any"||z.exit===Number(truth))&&(hold==="any"||z.delay===Number(hold)));
  const runs=all.filter(z=>z.mode===chosen);
  const miss=chosen==="pending", early=chosen==="early", native=chosen==="native";
  const begin="The runner reaches its gate.";
  const run="The gate opens and the test runs.";
  const stop="The assistant acknowledges submission.";
  const end="The command exits with code zero.";
  const sequence=miss?[begin,stop,end,"The gate opens after exit."]:
                 early?[begin,run,stop,"The verdict arrives in a second reply.",end]:
                 native?[begin,stop,"OpenCode waits for the background job.",run,"A second reply reports the verdict.",end]:
                 [begin,run,"The next reply reports the verdict.",end];
  write("host-order",sequence.map((s,i)=>`<li class="${miss&&i===2?"gap":""}">${s}</li>`).join(""));
  const offset=middle(runs.map(z=>z.release_to_exit_us))/1000;
  say("host-time",`Across ${runs.length} trials the command exited a median ${num(Math.abs(offset).toFixed(1))} ms ${offset<0?"before":"after"} gate release.`);
  const quote=truth==="1"?"The test failed.":"The test passed.";
  const line=truth==="any"?"A verdict matching the test.":quote;
  const output=(runs[0].submitted?"Check submitted.":"")+
    (miss?"":(runs[0].submitted?"<br>":"")+`<span class="answer">${line}</span>`);
  const row=(s,k)=>`<div class="pair"><span>${s}</span><strong>${k}</strong></div>`;
  write("host-output",`<div class="eyebrow">${truth==="any"?"Reply summary":"Terminal text"}</div><div class="term">${output}</div>`+
    (miss?'<p class="omitted">No verdict reached the terminal.</p>':"")+
    row("Verdicts printed",amount(runs,"shown")+" / "+runs.length)+
    row("Task requests",amount(runs,"requests"))+row("Title requests",amount(runs,"titles")));
  const cells=entries(D.delivery.arms).map(([k,n])=>{
    const a=all.filter(t=>t.mode===k);
    return [k,n,a.length,amount(a,"requests"), amount(a,"titles"),amount(a,"done_at_exit"),amount(a,"shown")];
  });
  write("host-table",table("The same outcome requirement across four schedules",
    ["Command","Trials","Task requests","Title requests","Test finished by exit","Verdicts"],cells,chosen));
}

function api(){
  const pending=value("api-order")==="pending";
  const a=D.delivery.direct.filter(t=>t.pending===pending);
  const order=pending?["First reply stops.","Execution 1 succeeds before the test runs.","The result is queued and execution 2 starts.","The second reply stops and execution 2 succeeds."]:
     ["The result enters the queue.","First reply stops.","The same execution receives the result.","The second reply stops and execution 1 succeeds."];
  write("api-flow",`<ol class="timeline">${order.map((s,i)=>`<li class="${pending&&i===1?"gap":""}">${s}</li>`).join("")}</ol>`);
  const ready=amount(a,"first_ready"),last=amount(a,"last_ready");
  write("api-results",`<p class="big">${ready} of ${a.length}</p><p>First execution successes after delivery of the required result</p>`+
     meter(ready/a.length)+`<p class="big">${last} of ${a.length}</p><p>Final execution successes after delivery</p>`+
     meter(last/a.length)+`<p class="note">${amount(a,"requests")} requests · ${amount(a,"stops")} stopped steps · ${amount(a,"success")} execution successes</p>`);
}

function delivery(){
  const g=D.delivery.ledger[value("build-panel")];
  const q=g.data[value("strength")], ms=value("buffer-ms"), c=q.thresholds[ms];
  const count=(n,subject)=>`<p class="big">${n}</p><p>${subject}</p>`;
  write("build-result",stats([["Passes across a patch",g.passes],["With this evidence",q.n],
    ["Before last patch",c.last],["After last patch",c.after]])+
    `<div class="sheet experiment"><div class="ledger"><h2>When was the build already over?</h2>
    <p class="note">Share of ${q.n} passing results that finished more than ${num(ms)} ms before each stage of the last patch.</p>`+
    chart({message:c.message,token:c.token,created:c.tool,dispatch:c.last},{message:"Reply created",token:"First token",created:"Tool created",dispatch:"Tool dispatched"},q.n)+
    `</div><div class="readout"><div class="eyebrow">Event order</div><h2>${c.first} before the first patch</h2>
     <p>${c.last} finished before the last patch began. For ${c.local} of those, the last patch named a file inside the build root after resolving relative paths.</p>
     <p>${q.n-c.last-c.after} fell within the final patch interval or the chosen margin.</p></div></div>`);
  write("build-window",count(c.another+" of "+q.all,
    `Linked results of either status with an intervening reply created after estimated finish plus the margin. These cover ${c.calls} distinct decisions.`));
  write("build-resume",count(g.resumed+" of "+g.reports,
    `Reports followed by more assistant work before a break. ${g.matched} had a matched background completion immediately afterwards. Their continuations include ${g.tools} tool calls.`));
}

options("caller",D.delivery.arms,"pending");
options("truth",{any:"Pass and fail","0":"Pass","1":"Fail"},"any");
options("hold",{any:"All delays","150":"150 ms","650":"650 ms","2000":"2,000 ms"},"any");
options("api-order",{pending:"Finishes after execution 1",queued:"Queued before the first stop"},"pending");
options("build-panel",D.panels,"reserved");
options("strength",{confirmed:"Matching history number",linked:"Number optional"},"confirmed");
options("buffer-ms",Object.fromEntries([0,100,1000,2000].map(x=>[x,num(x)+" ms"])),"1000");
change("caller truth hold",verdict);
change("api-order",api);
change("strength build-panel buffer-ms",delivery);
verdict();
api();
delivery();
const pairRows = () => D.two.records.filter(r=>r.hold===Number(value("pair-hold")));
const pairSubset = () => pairRows().filter(r=>r.arm===value("pair-mode"));
const asSeconds = v => (v/1000000).toFixed(3)+" s";
const outcome = code => code===1?"failed":code===0?"passed":"pending";
function loadPairModes(){
  const modes=new Set(pairRows().map(r=>r.arm));
  options("pair-mode",Object.fromEntries(entries(D.two.labels).filter(([k])=>modes.has(k))),"default");
  loadPairCases();
}
function loadPairCases(){
  const records=pairSubset();
  const cells=records.map((r,i)=>[String(i),(r.slow_exit?"Pack fails":"Unit fails")+" · "+(r.reverse?"pack":"unit")+" first"+(records.length>2?" · "+(i<4?"A":"B"):"")]);
  options("pair-run",Object.fromEntries(cells),"0");
  drawPair();
}
function drawPair(){
  const record=pairSubset()[Number(value("pair-run"))], s=record;
  const tracks=["Unit","Pack"].map((label,i)=>{
    const start=s.starts_us[i], end=s.ends_us[i];
    if(start===null)return '<div class="track-label"><b>'+label+'</b>Start unobserved</div>';
    const color=end===null?"pending":s.exits[i]?"failure":"";
    const w=100*((end===null?s.total_us:end)-start)/s.total_us;
    const range=asSeconds(start)+" → "+(end===null?"exit":asSeconds(end));
    return '<div class="track-label"><b>'+label+'</b><span>'+range+'</span></div>'+
      '<div class="test-track" aria-hidden="true"><i class="'+color+'" style="margin-left:'+100*start/s.total_us+'%;width:'+w+'%"></i></div>';
  });
  write("pair-bars",tracks.join(""));
  const overlap=s.overlap_us===null?"Overlap unknown":s.overlap_us>0?asSeconds(s.overlap_us)+" observed overlap":"No observed overlap";
  say("pair-span",overlap+". The command returned after "+asSeconds(s.total_us)+".");
  const tool=k=>s.receipts[k]==="running"?"running":outcome(s.receipts[k]);
  const reply=s.shown?"Unit "+outcome(s.exits[0])+" / pack "+outcome(s.exits[1]):"Acknowledgement only";
  const part=(k,v)=>'<div class="pair"><span>'+k+'</span><strong>'+v+'</strong></div>';
  write("pair-output",'<div class="eyebrow">Terminal outcome</div><div class="term">'+reply+'</div>'+
    part("Tool returns",tool(0)+" / "+tool(1))+part("Results seen per request",s.coverage.join(" → "))+part("Task + title requests",s.requests+" + "+s.titles));
  const info=entries(D.two.labels).flatMap(([k,n])=>{
    const q=pairRows().filter(z=>z.arm===k);
    return q.length?[[k,n,q.length,amount(q,"shown"),amount(q,"requests"),amount(q,"titles"),asSeconds(middle(q.map(z=>z.total_us)))]]:[];
  });
  write("pair-table",table("All command variants at this delay",["Client and wait","Runs","Correct pairs","Task calls","Titles","Median time"],info,s.arm));
  const prompt=s.arm==="serial"?"The two tests used separate task requests.":s.arm==="native"?"OpenCode kept the command open to receive the outstanding result.":s.arm==="async_"?"The agent requested background execution for both tests.":s.receipts.includes("running")?"A foreground wait expired. The returned job still needed a result.":"The two test outcomes arrived in the same task request.";
  say("pair-lesson",prompt+" "+(s.shown?"The terminal included the failed test in its answer.":"The terminal returned without both requested verdicts."));
}
const frame=D.two.archive;
say("pair-field",frame.steps.overlapping+" of "+frame.steps.two_exit+" decisions with multiple foreground checks had overlapping tool times. "+frame.absent_running.n+" checks returned as running with no background flag. "+frame.absent_running.near+" of those returned within one second of the specified or default wait.");
options("pair-hold",{"1200":"1.2 seconds","124000":"124 seconds"},"124000");
change("pair-hold",loadPairModes);
change("pair-mode",loadPairCases);
change("pair-run",drawPair);
loadPairModes();
