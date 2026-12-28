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
