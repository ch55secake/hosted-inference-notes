"use strict";
const el = id => document.getElementById(id);
const data = JSON.parse(el("numbers").textContent);
const value = id => el(id).value;
const set = (id,s) => { el(id).textContent = s; };
const put = (id,s) => { el(id).innerHTML = s; };
const fmt = (n,d=0) => n.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const pct = (n,total=1000000,d=2) => fmt(100*n/total,d)+"%";
const signed = (n,d=0) => (n>0?"+":"")+fmt(n,d);
const ms = (v,d=1) => fmt(v/1000,d)+" ms";
const listen = (ids,fn,ev="change") => ids.split(" ").forEach(k=>el(k).addEventListener(ev,fn));
function options(id, map, chosen) {
  const input = el(id);
  input.replaceChildren(...Object.entries(map).map(([key,name])=>new Option(name,key)));
  if(chosen!==undefined && Object.hasOwn(map,chosen))input.value=chosen;
}
function stats(id, rows) {
  put(id,rows.map(([label,num,detail,bad])=>'<div class="stat"><span>'+label+'</span><div class="metric'+(bad?' bad':'')+'">'+num+'</div><p>'+detail+'</p></div>').join(""));
}
function bars(id, rows, unit="",limit) {
  const max = limit || Math.max(1,...rows.map(x=>x[1]));
  put(id,rows.map(([name,n,tone=""])=>'<div class="mark"><span>'+name+'</span><b>'+fmt(n)+unit+'</b></div><div class="bar"><div class="'+tone+'" style="width:'+100*n/max+'%"></div></div>').join(""));
}
const seriesKey=()=>value("lib")+"_"+value("scene");
function showPair() {
  const series=data.runs[+value("series")], k=seriesKey(), mode=value("baseline");
  const j=+value("block"), block=series.blocks[k][j];
  const rows=[[mode==="final"?"Last fragment":"After applying",block[mode]],["Early schedule",block.early]];
  const end=Math.max(...rows.map(r=>r[1][0]));
  const width=x=>100*x/end+"%";
  put("timeline",rows.map(([name,[time,first,last,begin,finish]])=>
    '<div class="line"><span>'+name+'</span><b>'+ms(time)+'</b></div><div class="trace" role="img" aria-label="Stream from '+ms(first)+' to '+ms(last)+', check from '+ms(begin)+' to '+ms(finish)+', request at '+ms(time)+'">'+
    '<i style="left:'+width(first)+';width:'+width(last-first)+'"></i><b style="left:'+width(begin)+';width:'+width(finish-begin)+'"></b><em style="left:'+width(time)+'"></em></div>'
  ).join("")+'<div class="axis"><span>0 ms</span><span>'+ms(end*.5)+'</span><span>'+ms(end)+'</span></div>');
  const [time,,last,begin,finish]=block.early,delta=block[mode][0]-time;
  set("trace-note","The early check started "+ms(Math.abs(last-begin))+(begin<=last?" before":" after")+" the final fragment and finished "+ms(Math.abs(last-finish))+(finish<=last?" before":" after")+" it. This pair "+(delta>=0?"saved ":"cost an extra ")+ms(Math.abs(delta),3)+".");
  [...el("deltas").children].forEach((b,i)=>b.setAttribute("aria-pressed",String(i===j)));
}
function showTimings(){
  const series=data.runs[+value("series")], k=seriesKey(), mode=value("baseline");
  const result=series.cells[k], blocks=series.blocks[k];
  const group=result[mode==="final"?"gain":"vs_post"], x=group.interval_us,p=group.process_us;
  stats("timing",[
    ["Interval saved",pct(x.ppm),"Across all pairs",x.ppm<0],
    ["Median saved",ms(x.median,3),"Within paired intervals",x.median<0],
    ["Faster pairs",x.positive+" / "+result.n,"Earlier next request"],
    ["Process saved",pct(p.ppm),"From startup to exit",p.ppm<0]
  ]);
  options("block",Object.fromEntries(blocks.map((b,j)=>[j,String(j+1)])),value("block"));
  const values=blocks.map(b=>b[mode][0]-b.early[0]);
  const min=Math.min(...values,0),max=Math.max(...values,0),scale=100/Math.max(max-min,1);
  const zero=-min*scale;
  put("deltas",values.map((v,i)=>
    '<button type="button" class="delta" aria-label="Block '+(i+1)+', '+ms(v,3)+' saved"><span>'+(i+1)+'</span><span class="stripe"><i class="zero" style="left:'+zero+'%"></i><i class="'+(v<0?"loss":"")+'" style="left:'+(zero+Math.min(0,v)*scale)+'%;width:'+Math.abs(v)*scale+'%"></i></span><span>'+ms(v,3)+'</span></button>').join(""));
  [...el("deltas").children].forEach((b,i)=>b.addEventListener("click",()=>{el("block").value=String(i);showPair();}));
  set("timing-note",(value("scene").startsWith("reverse")?"The source arrives last, so the early policy waits for the same fragment as the final policy. ":"")+"The total difference is "+ms(x.sum,3)+" from "+ms(x.before,3)+" of baseline time. Percentages use totals.");
  showPair();
}
function showWork(){
  const split=value("cohort"), key=value("policy");
  const r=data.field[split], all=r.scope, d=r[key]||data.broader[split][key];
  const n=d.n||0, cost=d.branch_out||0, out=d.out||0, net=out-cost;
  stats("mass",[
    ["Later decisions",fmt(n),"Of "+fmt(all.n)+" decisions"],
    ["Time share",pct(d.ms||0,all.ms),fmt((d.ms||0)/1000,1)+" recorded seconds"],
    ["Generated share",pct(out,all.out),fmt(out)+" tokens"],
    ["Sequences",fmt(d.long||0),"At least two inspections"]
  ]);
  const msg=key==="native"&&n?" The largest project supplies "+d.max_project+" of "+n+" positions.":"";
  set("work-text","In "+all.sessions+" sessions across "+all.projects+" projects, "+fmt(all.patches)+" decisions contained only successful patches."+msg);
  bars("cost",[["Later inspection output",out],["Duplicate edit output",cost,"muted"]]," tokens");
  set("net",net===0?"No net change in generated tokens.":"The duplicate would "+(net>0?"leave a saving of ":"increase generation by ")+fmt(Math.abs(net))+" tokens.");
}
function schedule(){
  const h=+value("lookups"),p=+value("patch");
  set("lookup-value",h+" ms"); set("patch-value",p+" ms");
  // Critical completion 870, immutable stream 140, check duration 740.
  const post=130,alone=Math.min(730,130+h),joint=h+post,fast=h+Math.min(730,130+p);
  bars("schedule",[["Keep inspections, check during them",alone,"muted"],["Remove inspections, check after edit",joint],["Remove inspections, check during edit",fast]]," ms");
  set("double","Adding "+h+" ms of deleted inspections to "+alone+" ms of overlap counts "+(h+alone-joint)+" ms twice. An instant candidate can also use the edit duration.");
}
function evidence(){
  const key=value("model"), rule=value("gate");
  const ref=data.comparison.reference,a=data.comparison.assessment[key];
  const c=a.alarms[rule],read=k=>c[k]||0;
  const actors=key==="pooled"?["opus","sol"]:[key];
  const calls=actors.reduce((z,k)=>z+ref[k].scope.calls,0);
  stats("alarms",[
    ["Triggered",fmt(read("alarm")),"Of "+fmt(c.active)+" active attempts"],
    ["Matched",fmt(read("hit")),"Of "+fmt(read("known"))+" assessable triggers"],
    ["With work left",fmt(read("useful")),"Match and later inspection"],
    ["Calls in reach",fmt(read("gain")),pct(read("gain"),calls)+" of "+fmt(calls)+" calls"]
  ]);
  set("alarm-note",(rule==="oracle"?"Hindsight chooses the first eligible match with work remaining. ":"")+"Each rule can trigger at most once per attempt. The following categories are exclusive.");
  bars("alarm-bars",[["Unassessed",read("unknown"),"muted"],["No match",read("known")-read("hit"),"muted"],["Match, no later inspection",read("hit")-read("useful"),"muted"],["Match with work left",read("useful")]],"",Math.max(1,read("alarm")));
  const net=n=>n>0?fmt(n)+" fewer calls":n<0?fmt(-n)+" extra calls":"no change";
  set("alarm-gain","Counting one extra call per trigger gives "+net(c.duplicate)+". Replacing the eventual edit on every match gives "+net(c.promote)+". Both assign zero savings to unassessed cases.");
  put("brier","<b>Target</b><span>Constant</span><span>Full</span>"+[["next","Write next"],["matching","Text match"]].map(([k,label])=>{const v=a[k],x=v.constant_brier_ppm,y=v.full_brier_ppm;return "<b>"+label+'</b><span class="'+(x<y?"win":"")+'">'+fmt(x/1e6,4)+'</span><span class="'+(y<x?"win":"")+'">'+fmt(y/1e6,4)+"</span>";}).join(""));
  set("examples","The write forecast uses "+fmt(a.next.examples)+" positions. The text-match forecast uses "+fmt(a.matching.examples)+" positions with a qualifying alternative. Repeated positions in one attempt share weight.");
}
function choosePair(){
  const key=value("author");
  options("pair",Object.hasOwn(data.paired,key)?{primary:"Attempts 0 and 1",left:"Attempts 0 and 2",right:"Attempts 1 and 2",all:"All pairs, equal issue weights"}:{first:"Attempts 0 and 1",second:"Attempts 2 and 3",all:"All pairs, equal task weights"});
  order();
}
function order(){
  const k=value("author"),p=value("pair"),long=Object.hasOwn(data.paired,k);
  const d=long?(p==="all"?data.order[k].all:data.paired[k][p]):data.transfer_pairs[k][p];
  const v=d.counts||d.units,change=d.change_ppm,weighted=!!d.units;
  const n=weighted?d.scope.tasks:v.pairs;
  const unit=long?"calls":"decisions";
  stats("contrasts",[
    [weighted?"Matched tasks":"Matched pairs",fmt(n),weighted?fmt(d.scope.pairs)+" pairs before weighting":fmt(v.total)+" candidate pairs"],
    [long?"Calls saved":"Decisions saved",pct(change.calls),"Per recorded success",change.calls<0],
    ["Output saved",pct(change.out),"Per recorded success",change.out<0],
    ["Time saved",pct(change.ms),long?"Wall time per success":"Agent time per success",change.ms<0]
  ]);
  set("pair-note","Mean "+unit+" per attempt. The bars include failures. The percentages above also depend on the pass rates.");
  const max=Math.max(v.a_calls,v.b_calls);
  put("distribution",[["a","Earlier"],["b","Later"]].map(([s,name])=>{
    const count=v[s+"_calls"],pre=v[s+"_pre"];
    return '<div class="pair-label"><b>'+name+'</b><span>'+fmt(count/v.pairs,2)+' '+unit+' · '+pct(v[s+"_pass"],v.pairs,1)+' passed</span></div><div class="stack" role="img" aria-label="'+fmt(pre/v.pairs,2)+' before, '+fmt((count-pre)/v.pairs,2)+' from the write"><i style="width:'+100*pre/max+'%"></i><b style="width:'+100*(count-pre)/max+'%"></b></div>';
  }).join(""));
  const control=long?" Random markers on the original eligible pair give an apparent median saving of "+pct(data.order[k].placebo.median_ppm)+" per success.":" These attempts come from a separate terminal benchmark.";
  set("selection","Average difference per pair (later minus earlier) is "+signed(v.pre_gap/v.pairs,2)+" before and "+signed((v.b_rest-v.a_rest)/v.pairs,2)+" from the write onwards."+control);
}
function bias(){
  const a=+value("short"),b=+value("long"),n=Math.max(a,b)-1,m=Math.min(a,b)-1;
  set("length-a",a+" calls");set("length-b",b+" calls");
  set("bias",a===b?"Equal lengths create no apparent call advantage.":"The shorter run sorts first "+pct(1-m/(2*n),1,1)+" of the time. The earlier label appears "+fmt((n-m)**2/n,2)+" calls cheaper on average. No work was saved.");
}
const arms={
  fresh_final:"Fresh · final fragment",fresh_early:"Fresh · early",
  ready_final:"Primed · final fragment",ready_early:"Primed · early"
};
const comparisons={
  early_ready:["ready_final","ready_early"],early_fresh:["fresh_final","fresh_early"],
  reuse_final:["fresh_final","ready_final"],reuse_early:["fresh_early","ready_early"],
  early_vs_reuse:["ready_final","fresh_early"],joint:["fresh_final","ready_early"]
};
let selected=16;
const state=i=>"ABC"[Math.floor(i/2)]+String(1+i%2);
function matrix(){
  const id=[value("version"),value("form"),value("libs")].join("_");
  const rows=data.reuse.transitions[id], root=el("matrix");
  root.replaceChildren();
  const header=name=>{const v=document.createElement("span");v.textContent=name;root.append(v);};
  header("↓→");
  for(let i=0;i<6;i++)header(state(i));
  function choose(i){
    selected=i;
    const [before,used,expected,ok]=rows[i];
    const status=code=>code?"TS2322":"pass";
    const label=state(Math.floor(i/6))+" → "+state(i%6);
    const detail=ok?"The status and diagnostic bytes agree.":(used===expected?"The compiler retained the old error message.":(used?"An old error survived a fix.":"An old pass hid a new error."));
    set("transition",label+". Original "+status(before)+", incremental "+status(used)+", fresh "+status(expected)+". "+detail);
    root.querySelectorAll("button").forEach((button,n)=>button.setAttribute("aria-pressed",String(n===i)));
  }
  rows.forEach((r,i)=>{
    if(i%6===0)header(state(Math.floor(i/6)));
    const b=document.createElement("button");
    b.type="button";
    b.className=r[3]?"yes":"no";
    b.textContent=r[3]?"✓":"×";
    b.setAttribute("aria-label",state(Math.floor(i/6))+" to "+state(i%6)+(r[3]?", match":", disagreement"));
    b.addEventListener("click",()=>choose(i));
    root.append(b);
  });
  const misses=rows.filter(r=>!r[3]).length;
  set("disagree",misses+" of 36 disagree in this setting. "+(misses?"Select a cross to inspect a stale report.":"Choose global scripts and 7.0.2 to see stale reports."));
  choose(selected);
}
function reuse(){
  const key=value("form")+"_"+value("libs"), name=value("treatment");
  const group=data.reuse.cells[key+"_"+value("condition")];
  const service=data.reuse.service[key], contrast=group[name];
  const q=contrast.interval_us, t=contrast.process_us;
  stats("reuse-stats",[
    ["Interval saved",pct(q.ppm),"Across matched blocks",q.ppm<0],
    ["Median saved",ms(q.median,3),"Within paired intervals",q.median<0],
    ["Faster pairs",q.wins+" / "+q.pairs,"Earlier next request"],
    ["Process saved",pct(t.ppm),"Includes startup and exit",t.ppm<0]
  ]);
  const [a,b]=comparisons[name];
  const medians={};
  for(const k of Object.keys(arms))medians[k]=group[k].interval_us;
  // The arm fields are medians. The total changes compare paired sums.
  set("base-note","Median time to the next request. Compare "+arms[b].toLowerCase()+" with "+arms[a].toLowerCase()+" as the baseline.");
  const colors=k=>k===a?"muted":k===b?"":"muted";
  const max=Math.max(...Object.values(medians));
  put("arms",Object.entries(medians).map(([k,u])=>
    '<div class="mark"><span>'+arms[k]+(k===a?" (base)":k===b?" (selected)":"")+'</span><b>'+ms(u,2)+'</b></div><div class="bar"><div class="'+colors(k)+'" style="width:'+100*u/max+'%"></div></div>').join(""));
  const med=service.median_us;
  set("reuse-note","In the separate compiler-only test, the median full check took "+ms(med.fresh,2)+" and a primed check took "+ms(med.ready,2)+". Priming "+(service.reuse.ppm<0?"increased":"reduced")+" total service time by "+pct(Math.abs(service.reuse.ppm))+".");
  set("setup-note","The saved file used "+fmt(service.seed_size[0])+" bytes. Creating it took "+ms(med.seed,2)+" at the median. "+(service.breakeven?"At these mean costs, "+service.breakeven+" uses of one base would cover setup.":"At these mean costs, reuse does not recover setup."));
}
function tab(){
  const key=location.hash.slice(1), chosen=["checks","work","evidence","order","reuse"].includes(key)?key:"checks";
  document.querySelectorAll("main section").forEach(s=>s.hidden=s.id!==chosen);
  document.querySelectorAll("nav a").forEach(a=>{if(a.hash==="#"+chosen)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");});
  if(key!=="content")window.scrollTo(0,0);
}
function init(){
  options("scene",data.scenes);
  options("condition",data.scenes);
  listen("form libs",()=>{reuse();matrix();});
  listen("treatment condition",reuse);
  listen("version",matrix);
  options("policy",data.policies);
  options("gate",data.gates,"full50");
  options("author",data.systems);
  const total=k=>data.runs.reduce((z,r)=>z+r.scope[k],0);
  set("controls-note","Across "+total("sessions")+" isolated sessions, "+total("reports")+" reports matched fresh compiler controls. The "+total("refused")+" rejected edits received no verdict. The schedules discarded "+total("discarded")+" of "+total("jobs")+" compiler results.");
  const c=data.input_clocks.reserved,s=c.stable;
  set("field-note","A separate policy keeps later verification in engineering logs. Of "+c.scope.multi+" multi-file patches, "+s.pairs+" had a stable linked check and "+s.positive+" gained any additional overlap. The timing model leaves "+fmt(s.gain/1000,3)+" seconds in reach, "+pct(s.gain,data.field.reserved.scope.ms,3)+" of summed decision time.");
  listen("lib scene series baseline",showTimings);
  listen("block",showPair);
  listen("cohort policy",showWork);
  listen("lookups patch",schedule,"input");
  listen("model gate",evidence);
  listen("author",choosePair);
  listen("pair",order);
  listen("short long",bias,"input");
  window.addEventListener("hashchange",tab);
  showTimings();showWork();schedule();evidence();choosePair();bias();reuse();matrix();tab();
}
init();
