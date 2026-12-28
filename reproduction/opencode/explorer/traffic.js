const originalTitle=el('pageTitle').textContent,originalDesc=el('pageDesc').textContent
function switchView(titles){
 el('traffic').hidden=!titles
 el('repairs').hidden=el('repairToggles').hidden=titles
 el('wire').setAttribute('aria-pressed',String(titles))
 el('pageTitle').textContent=titles?'Which requests can a title save?':originalTitle
 el('pageDesc').textContent=titles?'Compare requests from real OpenCode clients to a scripted local endpoint. Each row covers eight new sessions. Change the test or add a follow-up to see when title traffic repeats.':originalDesc
 if(titles){
   for(const id of ['guide','excerpts','transfer'])el(id).setAttribute('aria-pressed','false')
   showTraffic()
 }
}
function showTraffic(){
 const id=el('scenario').value, follow=el('follow').checked
 const which=follow?1:0, delay=['slow','fast'].includes(id)
 const selected=wireData.scenarios[id]
 const vals=Object.values(selected).map(a=>a[which])
 const max=Math.max(...vals.map(r=>r[0]+r[1]))
 const all=a=>a[0]+a[1]
 const pairedA=vals[0],pairedB=vals[1]
 const scenarioText={
  fast:'Both launch paths recorded the automatic name. No second title request arrived.',
  slow:'The receiver finished its reply after the first CLI returned. The retained server saved the name. The standalone session remained unnamed.',
  direct:'The script answered in one coding decision. A title added a separate request in every automatic session.',
  edit:'OpenCode read and edited a fabricated source file. Supplying a title changed none of those coding calls.'
 }
 const summary=delay?(id==='slow'&&follow?'The receiver saw 8 duplicate title requests on standalone follow-ups and none with the server kept alive.':(id==='slow'?'Both launch paths sent 8 title requests. Only the retained server saved the names.':'Both launch paths sent 8 title requests and saved all 8 names.')):
    'Supplying the name reduced requests from '+all(pairedA)+' to '+all(pairedB)+' across 8 sessions. '+num(100*(1-all(pairedB)/all(pairedA)),1)+'% fewer in this test.'
 el('outcome').textContent=summary
 el('wireScope').textContent='Eight sessions per row · '+(follow?'Initial prompt and one follow-up':'Initial prompt only')+' · '+(delay?'Direct answers':'Standalone mode')
 el('wireNote').textContent=scenarioText[id]+(delay?' The delay applies to title responses. Coding replies used a 320 ms delay.':' Once the automatic name had been saved, the follow-up needed only a coding request.')
 const labels={auto:'Automatic',standalone:'Standalone · automatic',keep:'Retained · automatic',supplied:delay?'Retained · supplied':'Supplied',hook:'Retained · local hook'}
 el('wireRows').innerHTML=Object.keys(selected).map((key,i)=>{
   const [coding,title,bytes,named]=vals[i]
   const bar='<div class="wirebar" aria-hidden="true"><span style="width:'+100*coding/max+'%"></span><span style="width:'+100*title/max+'%"></span></div>'
   return '<tr><td>'+labels[key]+'</td><td>'+bar+'</td><td>'+coding+'</td><td>'+title+'</td><td><b>'+(coding+title)+'</b></td><td>'+num(bytes)+'</td><td>'+named+' / 8</td></tr>'
 }).join('')
 const rows={plain:['Plain prompt','Ticket text'],long:['Long prompt','Final marker'],note:['Text file via CLI','Entire note'],source:['Source file via CLI','Source line'],labels:['Appended location','Line range'],native:['Native file part','Source line']}
 el('wireInputs').innerHTML=Object.keys(rows).map(key=>{
   const [coding,title,included]=wireData.markers[key]
   return '<tr class="'+(key==='native'?'picked':'')+'"><td>'+rows[key][0]+'</td><td>'+rows[key][1]+'</td><td>'+num(coding)+'</td><td>'+num(title)+'</td><td>'+(included?'Yes':'No')+'</td></tr>'
 }).join('')
}
el('wire').addEventListener('click',()=>switchView(true))
el('scenario').addEventListener('change',showTraffic)
el('follow').addEventListener('change',showTraffic)
