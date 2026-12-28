(() => {
"use strict";
const id = k => document.getElementById(k);
const qa = (q, r = document) => Array.from(r.querySelectorAll(q));
const {books, trials, tables:T} = JSON.parse(id('data').textContent);
const esc = val => String(val).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const fmt = (v,d=0) => v.toLocaleString('en-GB',{minimumFractionDigits:d,maximumFractionDigits:d});
const mag = (v,d=2) => (v<0?'−':v>0?'+':'') + fmt(Math.abs(v),d);
const pct = (v,d=2) => fmt(v,d)+'%';
const rel = (a,b) => b ? mag((a/b-1)*100)+'%' : a ? 'n/a' : 'equal';
const mb = v => fmt(v/1e6,2)+' MB';
const ratio = (n,d) => fmt(n)+' / '+fmt(d);
const set = (k,s) => {id(k).innerHTML=s;};
const txt = (k,s) => {id(k).textContent=s;};
const doc = n => books.find(r => r.n===Number(n)).pdf;
const a = (src,caption) => '<a href="'+esc(src)+'">'+esc(caption)+'</a>';
const group = (k,attr,cb) => {
  const buttons = qa('button[data-'+attr+']',id(k));
  const press = (value) => {
    buttons.forEach(b => b.setAttribute('aria-pressed',b.dataset[attr]===value?'true':'false'));
    cb(value);
  };
  buttons.forEach(b=>b.addEventListener('click',()=>press(b.dataset[attr])));
  return press;
};
const listOptions = (el,arr) => el.replaceChildren(...arr.map(([v,label])=>new Option(label,v)));
const toggle = (k,cb) => id(k).addEventListener('change',cb);
const stat = (v,label,c='') => '<div><b class="'+c+'">'+esc(v)+'</b><small>'+esc(label)+'</small></div>';
const metric = (v,label) => '<div><b>'+esc(v)+'</b><p>'+esc(label)+'</p></div>';
const part = (v,max,c) => '<i class="'+c+'" style="width:'+(max?100*v/max:0)+'%"></i>';
const bar = (name,value,strokes) => '<div class="rowbar"><div class="barlabel"><span>'+esc(name)+'</span><div class="value">'+value+'</div></div><div class="track" aria-hidden="true">'+strokes+'</div></div>';
function bars(rows, format=fmt, limit=0, reference=false){
  const max = Math.max(limit,...rows.map(x=>x[1]));
  return rows.map(([label,v,c],i) => {
    let extra='';
    if(reference){
      const base=rows[0][1];
      const tag=!i?'baseline':rel(v,base);
      extra='<span class="delta '+(!i||v===base?'':v<base?'down':'up')+'">'+tag+'</span>';
    }
    return bar(label,'<b>'+esc(format(v))+'</b>'+extra,part(v,max,c));
  }).join('');
}
const row = (v, cells) => '<tr><td>'+esc(v)+'</td>'+cells.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>';
const policies={stock:'Standard excerpt',anchored:'Guided excerpt',last:'Last lines',
                manual:'Separate',choice:'Choice',attached:'Attached'};
const notes={
  '55':{
    label:'Fixed continuations on 23 public package repairs',
    explain:'Each attempt resumed from a controlled checkpoint. Standard kept the start of an earlier read. Guided picked lines around a cue. Last kept the end.',
    focus:'anchored',verdict:'All 69 runs reopened source.',
    caution:'Guided saved four decisions across 23 repairs. Total elapsed time rose 2.09%. These short continuations do not establish an improvement for long sessions.',
    file:'continuations'},
  '56':{
    label:'Required verification on 12 fictional JSON repairs',
    explain:'Separate used a second tool for the required check. Choice let the model request an edit with or without a check. Attached ran the approved check after each successful edit.',
    focus:'attached',verdict:'Fewer turns when a check is mandatory.',
    caution:'Choice saved 13 decisions but used 26.73% more fresh input. The timing comparison is sensitive to when each policy ran. Only 51 of 14,556 historical decisions met the narrow follow-up screen.',
    file:'verification'},
  '57':{
    label:'Optional inspection on 6 public Python changes',
    explain:'A source inspection was available separately, as an option on the edit, or automatically after it. The report described syntax and structure. Grading was independent.',
    focus:'attached',verdict:'Four fewer decisions saved 0.37 seconds in total.',
    caution:'A small timing shift reverses the attached result. Choice took 16.03% longer. All 18 final solutions also passed their independent extra probes, 78 per policy.',
    file:'code-verification'}
};
const measures={
  assistant:['Assistant decisions','One response from the main model counts as a decision, including the final response. A decision can request several tools.'],
  elapsed_s:['Elapsed seconds','Seconds summed across attempts, including grading. Conditions were interleaved. One attempt per policy and task leaves substantial timing uncertainty.'],
  input:['Fresh input tokens','Reported input after cache accounting. Changes in repeated prefixes can change how much input is fresh. These counters do not measure a bill.'],
  cached:['Cached input tokens','Reported cache reads. A lower value can reflect less work or less reuse. Compare fresh input as well.'],
  tools:['Tool calls','Client tool invocations. Work performed inside a combined tool need not appear as a separate call.'],
  output:['Visible output tokens','Reported output excluding reasoning. Edited text sent to tools can contribute to generated tokens.'],
  reasoning:['Reasoning tokens','Reported reasoning counts. A small or zero value describes the counter, and cannot establish how the model reasoned.']
};
let study='56', selected, rows;
function total(key,metric,include=true) {
  return rows.reduce((n,r) => n+((!include||selected.has(r.name))?r.cells[key][metric]:0),0);
}
const human = r => r.name.replaceAll('_',' ');
function paintLive(){
  const m=id('metric').value;
  const f=notes[study],arms=T[study].arms,base=arms[0],focus=id('compare').value;
  const fmtVal=v=>fmt(v,m==='elapsed_s'?2:0);
  const N=selected.size;
  txt('chart-title',measures[m][0]);
  txt('chart-cap',f.label+'. Showing '+N+' of '+trials[study].length+' matched tasks.');
  txt('unit',measures[m][1]);
  set('bars', N ? bars(arms.map((p,i)=>[policies[p],total(p,m),['','b2','b1'][i]]),fmtVal,0,true) :
    '<p class="note shade">Select at least one task below to see the comparison.</p>');
  const fields=['assistant','elapsed_s','input'];
  set('takeaway','<div class="stamp">Full study · '+study+'</div><h3 class="gap">'+esc(f.verdict)+'</h3>'+
    '<p class="note gap">'+esc(f.explain)+'</p><div class="note rule"><strong>'+policies[focus]+' vs '+policies[base].toLowerCase()+' · '+N+' selected</strong></div>'+
    '<div class="facts">'+fields.map((k,i)=>stat(N?rel(total(focus,k),total(base,k)):'—',['decisions','elapsed time','fresh input'][i])).join('')+'</div>'+
    '<p class="note">'+esc(f.caution)+'</p><div class="linkset rule">'+a(doc(study),'Paper '+study)+a('aggregate/'+f.file+'.json','Trial rows')+'</div>');
  const delta=r=>r.cells[focus][m]-r.cells[base][m];
  const groupRows=rows.filter(r=>selected.has(r.name));
  const fewer=groupRows.filter(r=>delta(r)<0).length,more=groupRows.filter(r=>delta(r)>0).length;
  txt('sensitivity',N ? policies[focus]+' vs '+policies[base].toLowerCase()+' on '+measures[m][0].toLowerCase()+' · '+fewer+' lower, '+(N-more-fewer)+' tied, '+more+' higher. The omission button uses the largest absolute time difference in that pair.' : 'No tasks selected. Reset to restore the full study.');
  id('omit').disabled=!N;
  txt('case-caption','Individual tasks · '+N+' selected of '+rows.length);
  set('case-head','<tr><th>Task</th><th>Group</th>'+arms.map(p=>'<th>'+esc(policies[p])+'</th>').join('')+'<th>'+esc(policies[focus])+' change</th></tr>');
  const active=document.activeElement;
  const key=active&&active.dataset.case;
  set('case-body',rows.map((r,i)=>{
    const on=selected.has(r.name),chg=delta(r);
    return '<tr class="'+(on?'':'unchecked')+'"><td><label><input data-case="'+i+'" type="checkbox" '+(on?'checked':'')+'>'+esc(human(r))+'</label></td><td>'+esc(r.group)+'</td>'+
     arms.map(k=>'<td>'+fmtVal(r.cells[k][m])+'<small title="Run period">P'+r.cells[k].period+'</small></td>').join('')+
     '<td class="final '+(chg<0?'low':chg>0?'high':'')+'">'+mag(chg,m==='elapsed_s'?2:0)+'</td></tr>';
  }).join(''));
  if(key!==undefined)id('case-body').querySelector('input[data-case="'+key+'"]').focus({preventScroll:true});
}
function filterTasks(){
  rows=trials[study].filter(r=>!id('group').value||id('group').value===r.group);
  selected=new Set(rows.map(r=>r.name));
  paintLive();
}
const studySwitch=group('studies','study',s=>{
  study=s;
  listOptions(id('compare'),T[s].arms.slice(1).map(k=>[k,policies[k]]));
  id('compare').value=notes[s].focus;
  listOptions(id('group'),[['','All groups'],...Array.from(new Set(trials[study].map(r=>r.group))).sort().map(g=>[g,g])]);
  filterTasks();
});
toggle('group',filterTasks);
toggle('compare',paintLive);
toggle('metric',paintLive);
toggle('case-body',e=>{
  const key=rows[Number(e.target.dataset.case)].name;
  if(e.target.checked)selected.add(key);else selected.delete(key);
  paintLive();
});
id('reset').onclick=()=>studySwitch(study);
id('omit').onclick=()=>{
  const d=r=>Math.abs(r.cells[id('compare').value].elapsed_s-r.cells[T[study].arms[0]].elapsed_s);
  const victim=rows.filter(r=>selected.has(r.name)).sort((l,r)=>d(r)-d(l))[0];
  if(victim)selected.delete(victim.name);
  paintLive();
};
studySwitch('56');


const methods={
  live:'Immediate · display',raw_live:'Immediate · lossless',
  load:'Final · display',raw_load:'Final · lossless',
  stop:'Reverse · stop on failure',walk:'Reverse · continue on failure',raw_walk:'Reverse · lossless, continue',
  load_guard:'Final · verify each pair',guarded_chain:'Verified suffix · display',
  lossless_chain:'Verified suffix · lossless',indexed:'Version index',
  existing_seeds:'Index + display pass',positional_seeds:'Index + position pass',
  all_seeds:'Index + both extra passes',bounded_live:'Bounded check · immediate',bounded_load:'Bounded check · final'
};
function historyPanel(){
  const key=id('panel').value, score=id('hmetric').value, p=T[64].panels[key];
  const M=p.methods, base=M.load, v=M.indexed, e=M.all_seeds;
  const matching=base.signed-base.exact;
  set('hist-tally','<div><b>'+fmt(p.n)+'</b><div class="meta">Updates</div></div><div><b>'+fmt(p.cases.sessions)+'</b><div class="meta">Sessions</div></div>');
  set('hbars',['load','walk','indexed','all_seeds','live'].map(k=>{
    const q=M[k], ok=q[score], wrong=p.n-q.absent-ok;
    return bar(methods[k],'<span class="compact">'+fmt(ok)+' / '+fmt(wrong)+' / '+fmt(q.absent)+'</span><b>'+pct(100*ok/p.n,1)+'</b>',
      part(ok,p.n,'good')+part(wrong,p.n,'bad')+part(q.absent,p.n,'miss'));
  }).join(''));
  txt('hcap','Each label lists matches, mismatches and withheld updates in that order. Percentages use all '+fmt(p.n)+' updates. Immediate assumes access to a separate, fresh checkout for every edit.');
  set('hmessage','<div class="stamp">Using the final checkout</div><h3 class="gap">'+fmt(matching)+' of '+fmt(base.wrong)+' wrong pairs still show the right changed rows.</h3>'+
    '<div class="facts">'+stat(fmt(base.exact),'exact pairs from final')+stat(fmt(v.exact),'verified by index')+stat(fmt(e.exact),'with extra passes')+'</div>'+
    '<p class="note">The version index recovers '+fmt(v.exact-base.exact)+' more whole comparisons than the fixed checkout. It relies on accurate version identifiers and reversible changes captured at edit time.</p>'+
    '<p class="note">The two experimental passes add '+fmt(e.exact-v.exact)+' more. Their design followed inspection of the results. All '+fmt(e.absent)+' unverified pairs stay hidden.</p>'+
    '<p class="note rule">'+(score==='signed'?'This chart now accepts the correct added and removed strings even when the surrounding source is wrong.':'Both original and resulting files must be exact. A mismatch in replay does not show that a write failed.')+'</p>');
  txt('hpopulation',fmt(p.series)+' series · '+fmt(p.current)+' current results');
  set('hmethods',Object.entries(methods).map(([k,v])=>row(v,['exact','wrong','absent','signed'].map(name=>fmt(M[k][name])))).join(''));
  const w=p.volume, terminal=id('anchor').value==='end';
  const costs=terminal?[['Row dictionary',w.final_rows_z,''],['Checked components',w.final_min_deflate,'b1'],['Checked backward stream',w.final_verified_z,'b2']]:
    [['All file pairs',w.plain_deflate,''],['Generic splices',w.generic_deflate,''],['Row dictionary',w.none_rows_z,'b1'],['Checked forward stream',w.stream_splice_deflate,'b2']];
  set('costs',bars(costs,v=>fmt(v)+' B'));
  const bytes=costs.at(-1)[1];
  txt('cost-note','Compressed bytes to recover all '+fmt(p.n)+' pairs. The checked stream adds '+fmt(bytes/p.n)+' bytes per pair on average, '+rel(bytes,terminal?w.final_rows_z:w.none_rows_z)+' vs the row dictionary. The checked formats reuse existing displays. The generic controls stand alone'+(terminal?' given the same terminal checkout.':'.')+' These supplements can contain source code.');
}
toggle('panel',historyPanel);toggle('hmetric',historyPanel);toggle('anchor',historyPanel);
historyPanel();
const showReplay=group('history-demo','replay',which=>{
  const final=which==='fixed';
  const col=proposal=>'<div><p class="note">'+(proposal?'Replayed pair':'Actual pair')+'</p><div class="comparebox">'+
    '<div class="rowdemo drop"><em>−</em><code>mode=slow</code></div><div class="rowdemo keep"><em>+</em><code>mode=fast</code></div>'+
    '<div class="separator">… 12 unchanged lines …</div><div class="rowdemo '+(proposal&&final?'drop':'')+'"><em> </em><code>port='+(proposal&&final?'9000':'8000')+'</code></div></div></div>';
  set('hrows',col(false)+col(true));
  txt('hrow-note',final?'Both versions of the replay contain port 9000. The recorded mode change looks correct, yet neither file matches the first edit.':'Undo the port change first. Replaying the mode change now matches both files. This works when no intervening change is missing.');
});
showReplay('fixed');
const pub=T[64].public;
txt('public-replay','Split '+fmt(pub.files)+' public file changes from '+fmt(pub.issues)+' SWE-bench Multilingual issues into '+fmt(pub.operations)+' edits. Using just the final file gave '+fmt(pub.exact)+' exact pairs, '+fmt(pub.wrong)+' wrong ones and '+fmt(pub.omitted)+' omissions. All mismatches preserved the changed rows, and '+fmt(pub.wrong_same_hunks)+' even reproduced the full hunks. With an uninterrupted sequence, walking backward already recovered all '+fmt(pub.operations)+'.');

function workload(){
  const r=T[51].samples[id('workload').value];
  set('open-numbers',metric(fmt(r.sessions),'parent sessions')+metric(fmt(r.decisions),'assistant decisions')+metric(ratio(r.opening_pure_next,r.entries),'entry points with only lookups and a follow-up'));
  txt('opening-detail',fmt(r.initial_pure_next)+' occurred at session start. The remaining '+fmt(r.opening_pure_next-r.initial_pure_next)+' came after later user messages. Together they represent '+pct(100*r.opening_pure_next/r.decisions)+' of all decisions in this sample.');
}
toggle('workload',workload);workload();
const boundary=group('boundary','cut',key=>{
  const r=T[54], b=r.before, e=r.by_edit,early=key==='early';
  const s=early?b.stock_rows:e.stock_edit_rows,g=early?b.anchored_rows:e.anchored_edit_rows;
  const vis=[['Standard excerpt',s,''],['Guided excerpt',g,'b2'],[early?'Last lines':'Full original read',early?b.last_rows:e.uncut_edit_rows,'b1']];
  set('cut-chart',bars(vis,v=>fmt(v),b.lines));
  txt('cut-detail','Guided minus standard gives '+mag(g-s,0)+' lines out of '+fmt(b.lines)+'. '+(early?'This first screen compares what the retained long reads alone would contain. Every bar uses the full line count as its scale.':'This broader follow-up credits additional evidence before the edit, including short reads, searches and subsequent lookups. The same line may have returned through a different tool.'));
});
boundary('early');
function radius(){
  const k=[0,5,10,20,40,80,-1][Number(id('radius').value)];
  const r=T[60].profiles[k];
  txt('range-number',k<0?'Entire file':'±'+k);
  set('expansion','<div class="facts">'+stat(mb(r.extra),'additional text')+stat(fmt(r.complete),'covered reads')+stat(fmt(r.whole),'whole decisions')+'</div>'+
  bars([['Extra preview bytes',r.extra,'b1'],['Read bytes covered',r.credit,'b2']],mb)+
  '<p class="note rule">'+ratio(r.whole,T[62].all.decisions)+' decisions would have every action covered. These are possible substitutions in the logged sequence. We did not observe the model skipping the reads.</p>');
}
id('radius').addEventListener('input',radius);radius();
set('models',[['Claude Opus 5.6','opus_56'],['Claude Sonnet 5.6','sonnet_56'],['GPT-6.3 Astra','astra_63']].map(([name,k])=>{
  const r=T[53][k];return row(name,[fmt(r.sessions),pct(r.naive),pct(r.net)]);
}).join(''));
set('pause',stat(fmt(T[51].paused.fresh/1e6,2)+'M','fresh input tokens')+stat(pct(T[51].pause_share),'of all fresh input')+stat(fmt(T[51].paused.sessions),'sessions'));
let versionCount;
function warm(){
  const r=T[51].warm[id('warm-group').value],v=r[versionCount];
  set('warm-numbers',metric(fmt(r.n),'adjacent decisions')+metric(fmt(v),'fresh tokens beyond growth')+metric(pct(100*v/r.fresh),'of fresh input in these pairs'));
  txt('warm-note','We count only positive differences between fresh input and nonnegative growth. '+
    (versionCount==='residual'?'Just '+fmt(r.over_512)+' differences exceeded 512 tokens. ':'Including previous output raises the comparison length and lowers measured growth. ')+
    'The input, output and reasoning counters have different meanings. No prompt strings were compared. This follow-up cannot establish a cache loss or saving.');
}
group('previous','prior',x=>{versionCount=x;warm();})('residual');
toggle('warm-group',warm);
const classNames={patch:'Patch',read:'Read',grep:'Grep',glob:'Glob',shell:'Shell',other:'Other'};
const clockRows=T[62].classes;
let timeType;
function clocks(){
  const k=id('tool').value, r=clockRows[k], isMed=timeType==='median', v=isMed?r.median:r;
  const duration=x=>isMed?fmt(x,Number.isInteger(x)?0:1)+' ms':fmt(x/1000,3)+' s';
  set('time-bars',bars([['First input → finish',v.combined_ms,''],['First input → dispatch',v.input_ms,'b1'],['Dispatch → finish',v.called_ms,'b2']],duration));
  txt('time-note',isMed?'Each median uses the same '+fmt(r.n)+' events. The middle event can differ across intervals, so the two component medians need not sum to the first.':'The two component totals add up to the combined time. An interval can overlap another call or a model response.');
  set('time-outcome','<div class="stamp">'+esc(classNames[k])+' · '+fmt(r.n)+' completed events</div>'+
   '<h3 class="gap">'+pct(100*r.input_ms/r.combined_ms,3)+' of the summed interval elapsed before dispatch.</h3>'+
   '<div class="facts">'+stat(fmt(r.combined_gt_1000),'over 1 s from input')+stat(fmt(r.called_gt_1000),'over 1 s from dispatch')+'</div>'+
   '<p class="note">Counting from the first argument puts '+fmt(r.combined_gt_1000-r.called_gt_1000)+' more calls over the threshold. The earlier phase can include time spent generating the arguments.</p>'+
   '<p class="note rule">Showing '+(isMed?'medians':'totals')+' on the chart. The share above always uses summed intervals.</p>');
}
group('clock','clock',k=>{timeType=k;clocks();})('median');
toggle('tool',clocks);
set('clock-table',Object.entries(classNames).map(([k,label])=>{
  const r=clockRows[k];return row(label,[r.n,r.combined_gt_1000,r.called_gt_1000,r.combined_gt_1000-r.called_gt_1000].map(x=>fmt(x)));
}).join(''));
const batches=T[62].batches;
txt('batch-detail','Even moving every start to the first dispatch in each of '+fmt(batches.n)+' multi-tool decisions would trim just '+fmt(batches.first_ms/1000,3)+' summed seconds. That is '+pct(T[62].dispatch_pct,4)+' of recorded decision time if durations stay fixed and the last finish determines the wait.');


const post=T[62].residual;
txt('settle-detail','After both the stream and the last tool finished, '+pct(100*post.residual_ms/post.message_ms,3)+' of total time remained across '+fmt(post.n)+' fully timed tool-bearing decisions. The records cannot attribute that interval to any particular operation.');
const examples={
 ordered:['aab',[['a','x'],['ab','y']],'Choosing the second a would leave no room for the remaining ab. Only one ordered sequence is feasible.'],
 same:['aa',[['a','']],'Both deletions leave the same file. The surviving a has a different source position.'],
 different:['abab',[['a',''],['b','']],'Taking the earliest or latest complete placement leaves ab. Deleting the two outer letters instead leaves ba. Testing just the two extremes would miss this result.']
};
function placements(src,steps){
  const out=[];
  function visit(start,used,file){
    if(used.length===steps.length){out.push({used,file:file+src.slice(start)});return;}
    const [from,to]=steps[used.length];
    for(let i=start;i<=src.length-from.length;i++){
      if(src.startsWith(from,i))visit(i+from.length,[...used,i+1],file+src.slice(start,i)+to);
    }
  }
  visit(0,[],'');
  return out;
}
group('examples','example',k=>{
  const [src,ops,note]=examples[k], ways=placements(src,ops), distinct=new Set(ways.map(w=>w.file));
  txt('edit-steps','Source   '+src+'\n'+ops.map(([f,t],i)=>'Step '+(i+1)+'   '+(t?f+' → '+t:'delete '+f)).join('\n'));
  set('placements',ways.map(({used,file},i)=>row(used.join(', '),[file||'empty',ways.length===1?'Only':i===0?'Earliest':i===ways.length-1?'Latest':'Intermediate'])).join(''));
  set('placement-result','<div class="facts">'+stat(fmt(ways.length),'valid placements')+stat(fmt(distinct.size),'distinct outputs')+stat(distinct.size>1?'Yes':'No','different possible files')+'</div><p class="note">'+esc(note)+'</p>');
})('ordered');
const p59=T[59].patches;
set('warnings',bars([['Anywhere in file',p59.all_updates_whole_flag,''],['From the editing cursor',p59.all_updates_prefix_flag,''],['All edits in order',p59.all_updates_ordered_flag,'b1'],['Different file possible',p59.all_updates_effect_flag,'b2']],x=>ratio(x,p59.all_updates_audit)));
group('context-demo','context',k=>txt('context-out',(k==='source'?'····':'··')+'ready\nnew'))('patch');
const ph=T[58].history, pc=T[58].paired;
txt('context-facts','The change preserved all '+fmt(pc.accepted_context_rows)+' context rows on accepted synthetic inputs. Stock changed '+fmt(pc.stock_raw_context_rows)+'. Three newline differences remained. In the historical sample, '+fmt(ph.matched_replaced_indent)+' of '+fmt(ph.matched_context)+' rows changed indentation, in '+fmt(ph.matched_affected)+' files.');
const pm=T[61], disp=T[63].panels.validation;
set('pad-facts',stat(pct(pm.fixed.change*100,1),'smaller vs three lines per side')+stat(pct(pm.field.saved_8/pm.field.bytes*100),'smaller on recorded patches'));
txt('pad-detail','The first comparison uses '+fmt(pm.fixed.common)+' public file updates where both methods worked. The second uses '+fmt(pm.field.files)+' normalized historical updates. Reducing bytes after a patch has already been generated does not recover generation time.');
txt('display-facts','Common indentation was lost in '+ratio(disp.affected,disp.records)+' displayed edits. Trusting the row positions gave '+fmt(disp.forward_positions_wrong)+' wrong forward results. The recorded examples needed '+fmt(disp.both_wire)+' extra JSON bytes to restore whitespace for both directions, plus '+fmt(disp.integrity_wire)+' bytes for a separate integrity envelope.');
const summaries=[
 ['Opening lookups were rare across 72 long and short sessions. The paper also examines fresh input after long pauses.','aggregate/census.json'],
 ['Three hints scaled poorly on public SWE-bench Multilingual issues. Removing two size limits improved coverage but barely beat a simple ranking baseline.','bench/overview.json'],
 ['The net savings from reusing tool output were small in public Claude Code and Codex trajectories.','independent/public/findings.json'],
 ['Keeping different lines changes the checkpoint, but most of the difference vanishes by the time of the next edit.','aggregate/retention.json'],
 ['All 69 attempts reopened source. Guided excerpts cut a few decisions without a clear time benefit.','aggregate/continuations-summary.json'],
 ['A check attached to an edit reduced decisions on fictional tasks with required verification. Fresh input increased.','aggregate/verification-summary.json'],
 ['On public Python tasks, fewer decisions were a poor predictor of elapsed time. Includes independent extra behavioral probes.','aggregate/code-verification-summary.json'],
 ['OpenCode can rewrite indentation on context rows. Includes controls for a proposed repair and its effect on reverse application.','aggregate/context-copy.json'],
 ['An exact linear-time test detects different possible outputs. A second match alone would flag some harmless choices.','aggregate/placement-views.json'],
 ['Extra lines around search matches covered several reads but almost no complete decisions.','aggregate/search-context.json'],
 ['Compute the smallest unambiguous patch under bounded context. Includes a read-only compiler and checks against the native parser.','aggregate/field-margins.json'],
 ['Separate argument generation from the interval after dispatch. Includes a local OpenCode export inspector.','aggregate/tool-clocks.json'],
 ['Display diffs can erase indentation. A compact reversible annotation restores the original text under explicit checks.','aggregate/display-replay.json'],
 ['Loading an earlier edit from a final checkout can show the right changes against the wrong file. Compares reverse traversal, version checks and storage.','aggregate/acp-replay.json']
];
function library(){
  const q=id('find-paper').value.trim().toLocaleLowerCase('en-GB').split(/\s+/);
  const list=books.filter(b=>{
    const hay=(b.n+' '+b.title+' '+summaries[b.n-51][0]).toLocaleLowerCase('en-GB');
    return q.every(k=>hay.includes(k));
  });
  txt('found',list.length+' of '+books.length+' papers');
  set('book-rows',list.length?list.map(b=>{
    const [brief,evidence]=summaries[b.n-51];
    return '<div class="book"><div class="serial">'+b.n+'</div><div><a class="title" href="'+esc(b.pdf)+'">'+esc(b.title)+'</a><p class="note">'+esc(brief)+'</p></div>'+
    '<div class="links">'+b.pages+' pp.<br>'+a(evidence,'Evidence')+'</div></div>';
  }).join(''):'<p class="note" style="padding:20px 0">No matches. Try a single term such as “edit”.</p>');
}
id('find-paper').addEventListener('input',library);library();
function selectPane(heading=false){
  const panes=qa('main > section');
  const chosen=panes.find(k=>'#'+k.id===location.hash)||panes[0];
  for(const e of panes)e.hidden=e!==chosen;
  for(const e of qa('nav a')){
    if(e.hash==='#'+chosen.id)e.setAttribute('aria-current','page');
    else e.removeAttribute('aria-current');
  }
  if(heading){
    const h=chosen.querySelector('h2');
    h.tabIndex=-1;h.focus({preventScroll:true});
    window.scrollTo(0,0);
  }
}
for(const link of qa('a[href^="#"]'))link.addEventListener('click',e=>{
  if(e.metaKey||e.altKey||e.ctrlKey||e.shiftKey||e.button!==0)return;
  e.preventDefault();
  if(link.dataset.jump)studySwitch(link.dataset.jump);
  if(location.hash!==link.hash){
    try{window.history.pushState({},'',link.hash);}catch(_){location.hash=link.hash;}
  }
  selectPane(true);
});
window.addEventListener('popstate',()=>selectPane(false));
window.addEventListener('hashchange',()=>selectPane(false));
selectPane();
})();
