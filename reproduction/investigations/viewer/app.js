"use strict";
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const fmt = number => number.toLocaleString("en-US");
const pc = value => value.toFixed(2) + "%";
const set = (id, html) => { $(id).innerHTML = html; };
const ratio = (n,d) => fmt(n) + " / " + fmt(d);
const titles = [
  "Escaped commas in glob patterns", "Version increments", "Directed decimal rounding",
  "Stepped calendar schedules", "Rounding file sizes", "Forwarding unknown flags",
  "Literal display width", "Evaluating a flag expression", "Date separators",
  "Prerelease comparisons", "XML byte offsets", "Duration overflow",
  "Signed durations", "Minimum and maximum values", "Number prefixes",
  "Path segments", "Detecting delimiters", "Variadic arguments",
  "Method cache aliases", "Nested TOML keys", "Documented defaults",
  "Source line offsets", "Large quantity names", "Numeric query literals"
];
const title = key => titles[Number(key.slice(1))-1];
const kinds = {first:"First round",more:"Extra packet",miss:"Missed check",none:"Declined"};
let selected = "P02";

function metrics(id, values) {
  set(id, values.map(([num, label, text]) =>
    '<div class="measure"><b>'+num+'</b><p>'+label+'</p><small>'+text+'</small></div>').join(""));
}
function tabulate(head, rows, hot = -1, small = false) {
  return '<table class="'+(small?"tinytable":"")+'"><thead><tr>'+
    head.map(c=>'<th scope="col">'+c+'</th>').join("")+'</tr></thead><tbody>'+
    rows.map((row,i)=>'<tr class="'+(i===hot?"hot":"")+'">'+
      row.map((v,k)=>k?'<td data-label="'+head[k]+'">'+v+'</td>':'<th scope="row">'+v+'</th>').join("")+
      '</tr>').join("")+'</tbody></table>';
}
function bar(x, max, label) {
  return '<span class="cellbar"><span class="track" aria-hidden="true"><i style="width:'+
    Math.max(0,Math.min(100,(100*x)/(max || 1)))+'%"></i></span><em>'+(label||fmt(x))+'</em></span>';
}
function bind(keys,fn) {
  for (const key of keys) $(key).addEventListener("change",fn);
  fn();
}

function choose() {
  const c=data.cases[selected];
  const grade=$("grade").value;
  const ok=c[grade], no=c.stage==="none";
  const rows=c.native.map((entry,i)=>[String(i+1),fmt(entry.calls),fmt(entry.size),
                ratio(entry.stock,c.targets.stock)]);
  const badge=no?"Declined twice":(!ok?"Missed a wider check":(c.stage==="first"?"Passed at opening":"Passed with extra packet"));
  const summary=no?"No patch was submitted. The unchanged file passed "+c.scores.trial+
    " of "+c.scores.primary+" original checks.":(c.stage==="first"?
    "The first observation was enough to submit a repair.":
    "The solver received "+fmt(c.bytes)+" additional bytes after declining at the opening.");
  const more=selected==="P01"?" The repair passed 20 primary checks and missed one escaped filename in the wider suite.":
    (selected==="P06"?" An ordinary text patch later selected the wrong duplicate lines.":
     (c.stage==="first" && c.rounds>1?" The editable locations all came from numbered search hits.":""));
  set("case-detail",'<p class="kicker">'+selected+' · '+c.language+'</p><h3>'+title(selected)+
   '</h3><span class="badge '+(ok?"":"alert")+'">'+badge+'</span><p>'+summary+more+
   '</p><p class="micro">Original investigation · '+fmt(c.full)+' total decisions</p>'+
   tabulate(["Round","Tools","Bytes","Edit rows seen"],rows,c.first-1,true)+
   '<p class="micro">The last column counts cumulative original edit rows, including both neighbors of insertions.</p>');
  document.querySelectorAll("#matrix button").forEach(b=>b.setAttribute("aria-pressed",String(b.textContent===selected)));
}
function repairs(){
  const lang=$("language").value, mode=$("opportunity").value, grade=$("grade").value;
  const items=Object.entries(data.cases).filter(([,c])=>
    (lang==="all"||lang===c.language) && (mode==="all"||(c.rounds>1)===(mode==="long")));
  const active=new Set(items.map(([id])=>id));
  const early=items.filter(([,c])=>c.stage==="first"&&c[grade]).length;
  const pass=items.filter(([,c])=>c[grade]).length;
  const added=pass-early, n=items.length;
  metrics("repair-numbers",[
    [n?ratio(early,n):"—","Passed at opening","One round of lookups"],
    [n?"+"+added:"—","Additional passes","After a first decline"],
    [n?ratio(pass,n):"—","Total passes",grade==="strict"?"Including wider checks":"Original checks only"]
  ]);
  const langs=lang==="all"?["Go","Rust","JavaScript","Python"]:[lang];
  const style=c=>c.stage==="none"?"none":!c[grade]?"miss":c.stage==="first"?"first":"more";
  const matrix=langs.map(l=>'<div class="matrix-row"><b>'+l+'</b>'+
    Object.entries(data.cases).filter(([,c])=>c.language===l).map(([k,c])=>{
      const s=style(c);
      return '<button type="button" class="'+s+'" aria-pressed="false" aria-label="'+k+' · '+
       title(k)+' · '+kinds[s]+'" '+(active.has(k)?"":"disabled")+'>'+k+'</button>';
    }).join("")+'</div>').join("");
  set("matrix",matrix);
  if(!n){
    set("case-detail",'<h3>No issues in this group</h3><p class="micro">The only one-round controls are in Rust. Change the language or investigation length.</p>');
    return;
  }
  if(!active.has(selected)) selected=items[0][0];
  document.querySelectorAll("#matrix button").forEach(b=>b.addEventListener("click",()=>{selected=b.textContent;choose();}));
  choose();
}
bind(["language","opportunity","grade"],repairs);
const plans={stock:"Original history",first_or_resume:"Try the opening, then resume",staged:"Request a packet on decline",upfront:"Include the packet up front"};
set("scenarios",tabulate(["All 24 issues","Rounds","Decisions","Text bytes"],Object.entries(plans).map(([k,name])=>{
  const a=data.cost[k];
  return [name,fmt(a.rounds),bar(a.steps,119),fmt(a.bytes)];
}),0));

const paths={serial:"Serial",parallel:"Parallel",conditional:"Conditional"};
function wire(){
  const m=data.wire[$("width").value+"x"+$("padding").value];
  const baseline=$("baseline").value, b=m[baseline], c=m.conditional;
  const max=Math.max(...Object.values(m).map(z=>z.bytes));
  const diff=b.bytes-c.bytes;
  metrics("wire-numbers",[
    [String(c.requests),"Conditional requests",String(b.requests)+" for "+paths[baseline].toLowerCase()],
    [fmt(c.bytes),"Conditional bytes","Complete exchange"],
    [pc(100*Math.abs(diff)/b.bytes),diff>=0?"Fewer bytes":"More bytes",fmt(Math.abs(diff))+" bytes "+(diff>=0?"saved":"added")]
  ]);
  set("wire",tabulate(["Policy","Requests","Tool calls","Result bytes","Request bytes"],Object.entries(paths).map(([k,name])=>{
    let v=m[k];return [name,v.requests,v.calls,fmt(v.results),bar(v.bytes,max)];
  }),2));
}
bind(["width","padding","baseline"],wire);
const rules={branch:"Conditional, weighted",primary:"Primary terms only",all:"Union, weighted",
 balanced:"Conditional, distance",flat:"Union, distance",plain:"Union, fixed context",
 near:"Nearest search hits",issue:"Issue identifiers",ranges:"Earlier three ranges"};
function coverage(){
  const method=data.methods[$("cap").value], target=$("target").value;
  $("anchor").disabled=target==="chosen";
  const field=target+((target!=="chosen"&&$("anchor").value==="one")?"_one":"");
  const n=target==="chosen"?23:24;
  const keys=Object.keys(rules);
  const vals=keys.map(k=>method[k][field]);
  set("exposure",tabulate(["Policy","Complete issues","Added bytes"],keys.map(k=>{
    let m=method[k];return [rules[k],bar(m[field],n,ratio(m[field],n)),fmt(m.bytes)];
  }),vals.indexOf(Math.max(...vals))));
  $("target-note").textContent=target==="chosen"?
    "The 23 new proposals used the opening or the conditional packet to choose their replacement rows. They are a biased target. Byte totals still include all 24 issues.":
    "Coverage requires all the old positions of one complete solution. The byte total charges the displayed source and labels across 24 issues. No alternate policy received a fresh solver run.";
}
bind(["cap","target","anchor"],coverage);
function field(){
  const k=$("group").value,z=data.field[k][$("scope").value], s=data.scope[k];
  metrics("field",[
    [pc(z.percent),"Later lookup positions",fmt(z.candidate)+" of "+fmt(s.n)+" decisions"],
    [pc(z.time),"Summed time","Share on these positions"],
    [pc(z.generation),"Generated units","Includes reasoning"]
  ]);
  $("field-note").textContent="Across "+s.sessions+" sessions, the first position in each consecutive lookup run remains. Later positions would only disappear if the complete sequence could be combined. These shares describe opportunity. No time saving was measured.";
}
bind(["group","scope"],field);

const variants={bare:"Bare replacement",three:"Up to three neighbors",grow:"Adaptive neighbors",marker:"Earlier line headers"};
function placement(){
  const k=$("patch").value, m=data.p06[k];
  const rows=[["First site",1092,1160,k!=="bare"],["Second site",1240,1281,m.exact]];
  set("landings",rows.map(([label,wrong,correct,ok])=>
    '<div class="land">'+label+'<div class="site '+(ok?"":"wrong")+'">'+fmt(wrong)+'<small>'+
    (ok?"Skipped":"Changed")+'</small></div><div class="site '+(ok?"selected":"")+'">'+fmt(correct)+
    '<small>'+(ok?"Changed as intended":"Intended")+'</small></div></div>').join(""));
  const copy={
    bare:"The first exact occurrence won at both sites. In one branch the new variables were undefined. In the other the return had too few values.",
    three:"The first site is fixed. The row before 1,281 was missing from the view and the next three lines repeated at both sites.",
    grow:"The editor added adjacent visible lines only where they ruled out earlier matches. Both locations now reproduce the tested version.",
    marker:"Two earlier visible lines advanced the search past the competing matches. They added 17 bytes and required no additional source view."
  };
  set("patch-detail",'<p class="kicker">Client reported success</p><h3>'+fmt(m.size)+' patch bytes</h3><span class="badge '+
      (m.exact?"":"alert")+'">'+(m.exact?"Built and passed 16 of 16 checks":"Compilation failed")+'</span><p>'+copy[k]+'</p>');
  compare();
}
function compare(){
  const sample=$("sample").value,point=$("point").value;
  const field=sample==="large", small=sample==="trial";
  $("point").disabled=small||field;
  const m=field?data.large:small?data.edits.trial:data.edits[point+"_"+sample];
  const rows=Object.entries(variants).map(([k,name])=>{
    let n=field?m.covered:m[k].total;
    let exact=field?m[k+"_matched"]:m[k].exact;
    let declined=field?m[k+"_refused"]||0:m[k].declined||0;
    let bytes=field?m[k+"_bytes"]:m[k].bytes;
    return [name,bar(exact,n,ratio(exact,n)),n-exact-declined,declined,fmt(bytes)];
  });
  set("placement-table",tabulate(["Method","Exact","Wrong","Declined","Bytes"],rows,Object.keys(variants).indexOf($("patch").value)));
  $("sample-note").textContent=field?
    "Only 329 of 778 verified engineering updates had the necessary old rows in earlier native results. These are offline simulations. The original issued changes are the target.":
    small?"One of 24 tasks had no submission. P06 is the only placement failure in either unguarded control.":
    (sample==="distinct"?"Repeated final files within each task count once. ":"Identical final files count once per original attempt. ")+
    "The 29 bare errors come from seven issues. All seven header refusals are on one issue. The replay used 238 distinct client invocations across both checkpoints.";
}
bind(["patch"],placement);
bind(["sample","point"],compare);
function page(){
  const hash=location.hash.slice(1);
  const key=["early","reads","placement"].includes(hash)?hash:"early";
  document.querySelectorAll("main>section").forEach(s=>s.hidden=s.id!==key);
  document.querySelectorAll("nav a").forEach(a=>{
    if(a.hash==="#"+key) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  document.title=$(key).getAttribute("aria-label")+" · Coding investigations";
  window.scrollTo(0,0);
}
window.addEventListener("hashchange",page);
page();

function opening(){
  const v=data.opening[$("opening-cap").value][$("opening-rule").value];
  metrics("opening-numbers",[
    [ratio(v.trial,23),"Proposed edits covered","Every replacement row"],
    [ratio(v.any,24),"Historical solutions covered","One complete solution per issue"],
    [ratio(v.evidence,24),"All source rows recovered","Includes the extra packet if opened"]
  ]);
  $("opening-note").textContent="The search found the proposed edit rows on "+v.first+" of 8 first passes and "+v.extension+
    " of 15 additional passes. It returned "+fmt(v.bytes)+" bytes across 24 issues. The compact plans add "+fmt(v.plan)+
    " bytes. No solver was asked to act on this replacement packet.";
}
bind(["opening-cap","opening-rule"],opening);
function crossover(){
  const m=Number($("fan").value), e=$("extra-bytes").valueAsNumber, both=$("availability").value==="both";
  if(!Number.isSafeInteger(e)||e<0||e>1000000){
    $("boundary").textContent="Enter a whole number from 0 to 1,000,000.";
    return;
  }
  const difference=1791-336*m-2*e-(both?1659:0);
  const edge=both?0:data.cross.edges[String(m)];
  const result=difference===0?"The totals tie.":(difference<0?"Conditional":"Parallel")+" saves "+
    fmt(Math.abs(difference))+(Math.abs(difference)===1?" byte.":" bytes.");
  const threshold=edge?" The first conditional win is at "+fmt(edge)+" extra bytes.":
    " Conditional wins even with no extra bytes in the alternatives.";
  set("boundary","<strong>"+result+"</strong>"+threshold);
}
bind(["fan","availability"],crossover);
$("extra-bytes").addEventListener("input",crossover);
function bound(){
  const s=data.scope[$("group").value];
  const v=s.native[$("limit").value];
  set("bound","<strong>"+fmt(v)+" of "+fmt(s.n)+" decisions ("+pc(100*v/s.n)+")</strong> could be combined under this limit. The unrestricted count in the same group is "+fmt(s.native.after_first)+".");
}
bind(["group","limit"],bound);
