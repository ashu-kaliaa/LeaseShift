"use strict";
const $ = id => document.getElementById(id);
const model = JSON.parse($("data").textContent);
const escapeText = text => String(text).replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);
const signed = n => (n > 0 ? "+" : "") + n / 1e6 + " s";
const range = ([a,b]) => a===b ? signed(a) : signed(a) + " to " + signed(b);
const tag = status => '<span class="tag '+status+'">'+status[0].toUpperCase()+status.slice(1)+'</span>';
const fmtTime = time => time.slice(11,19);
const names = (c, ids) => new Set(ids.map(i => c.records[i].name));
const pageSize = 60;
let selected = model.cases[0].id, filter = "all", page = 0, current = null;
let results = [], visible = [], bounds = null;
const guide = {
  stable:"Check an independent source such as endpoint logs before associating the event with a user.",
  handover:"Compare a shared timestamp on both systems or review access point logs around the handover.",
  partial:"Check for missing renewal or release records before relying on the single candidate.",
  conflict:"Review the overlapping rows and verify network scope, lease releases and duplicate DHCP sources.",
  unmatched:"Confirm the network scope and check for missing leases, static addresses or address translation."
};

function assess(c, interval) {
  const [lo,hi] = interval;
  const candidates = new Set(), lines = new Set();
  let gap = false, conflict = false;
  for (const [a,b,ids] of c.spans) {
    if (b < lo || a > hi) continue;
    const set = names(c, ids);
    if (set.size===0) gap = true;
    if (set.size>1) conflict = true;
    set.forEach(name => candidates.add(name));
    ids.forEach(i => lines.add(i));
  }
  const verdict = !candidates.size ? "unmatched" : conflict ? "conflict" :
      candidates.size>1 ? "handover" : gap ? "partial" : "stable";
  return {verdict,devices:[...candidates],gap,conflict,lines:[...lines]};
}

function plot(c, interval) {
  const width = Math.max(220, $("detail").clientWidth - (window.innerWidth<=560?56:94));
  const compact = width < 410, left = compact?17:28, right = width-left;
  const far = Math.max(Math.abs(interval[0]),Math.abs(interval[1]),Math.abs(c.change||0));
  const scale = (far<=15e6?20:far<=50e6?60:120)*1e6;
  const x = n => left+(right-left)*(n+scale)/(2*scale);
  const [lo,hi] = interval;
  const entries = Object.entries(c.records).filter(([line]) =>
    c.spans.some(([a,b,ids]) => a<=scale && b>=-scale && ids.includes(+line)));
  const all = [...new Set(entries.map(([,v]) => v.name))];
  const palette = ["#90ebcc","#ffc466","#a4bbff","#fbaca7","#d9b4fa","#c5e89f"];
  const rows = all.slice(0,6);
  const bottom = 30+Math.max(rows.length,2)*32;
  let svg = '<svg role="img" aria-label="Lease intervals by device, in seconds relative to the event" viewBox="0 0 '+width+' '+(bottom+29)+'">';
  const line = (xx,y1,y2,colour,style="") => '<line x1="'+xx+'" x2="'+xx+'" y1="'+y1+'" y2="'+y2+'" stroke="'+colour+'" '+style+'/>';
  const label = (xx,y,t,colour,anchor="middle",size=11) => '<text x="'+xx+'" y="'+y+'" fill="'+colour+'" font-family="monospace" font-size="'+size+'" text-anchor="'+anchor+'">'+escapeText(t)+'</text>';
  for(let j=-2;j<=2;j++){
    const n = j*scale/2;
    svg+=line(x(n),23,bottom,"#365267");
    svg+=label(x(n),bottom+17,(n>0?"+":"")+n/1e6,"#c3d3dd");
  }
  const l=x(lo),r=x(hi);
  svg+='<rect x="'+l+'" y="23" width="'+Math.max(1,r-l)+'" height="'+(bottom-23)+'" fill="#b7d9f6" fill-opacity=".15"/>';
  svg+=line(l,23,bottom,"#adcae1")+line(r,23,bottom,"#adcae1");
  rows.forEach((name,i) => {
    const y = 33 + i*32;
    svg+='<rect x="'+left+'" y="'+y+'" width="'+(right-left)+'" height="21" rx="4" fill="#ffffff" fill-opacity=".045"/>';
    let spans = [];
    for(const [a,b,ids] of c.spans){
      if (a>scale || b< -scale || !names(c,ids).has(name)) continue;
      const start = Math.max(a,-scale), end = Math.min(b+1,scale);
      if(spans.length && spans[spans.length-1][1]===start) spans[spans.length-1][1]=end;
      else spans.push([start,end]);
    }
    for(const [a,b] of spans) {
      const len = x(b)-x(a);
      svg+='<rect x="'+x(a)+'" y="'+y+'" width="'+Math.max(1,len)+'" height="21" rx="4" fill="'+palette[i]+'"><title>'+escapeText(name)+'</title></rect>';
      if (len>name.length*7+24 && name.length<29) svg+=label(x(a)+10,y+14,name,"#10283a","start",12);
    }
  });
  if (!rows.length) svg+=label(width/2,65,"No lease in view","#d5e5ed");
  svg+=line(x(0),22,bottom,"white",'stroke-dasharray="3 3" stroke-width="1.7"');
  svg+=label(x(0),14,"EVENT","#fff");
  if(c.change!==null && Math.abs(x(c.change)-width/2)>72 && width>300){
    const xx=x(c.change);
    svg+=line(xx,21,bottom,"#ffd280",'stroke-dasharray="2 3"');
    svg+=label(Math.max(54,Math.min(width-54,xx)),14,signed(c.change),"#ffcf86");
  }
  svg+='</svg>';
  const legend = rows.map((n,i) => '<span><i class="swatch" style="background:'+palette[i]+'"></i>'+escapeText(n)+'</span>').join("");
  return '<div class="row"><h3>Lease timeline</h3><span class="mono">Offset in seconds</span></div>'+svg+
    '<div class="legend">'+legend+'<span><i class="swatch" style="background:#436178;border:1px solid #adcae1"></i>Possible time</span>'+
    (all.length>6?'<span>Showing 6 of '+all.length+' devices. All count in the result.</span>':'')+'</div>';
}

function describe(c, result) {
  const amount = result.devices.length, first = result.devices[0];
  const list = amount<3 ? result.devices.join(" and ") : amount+" devices";
  const extra = result.gap ? " Some times also lack a lease." : "";
  switch(result.verdict) {
    case "stable": return [first+" fits the entire window",
      "Every possible event time falls within a lease for this device alone."];
    case "handover": return [amount===2?"Two devices fit the time window":amount+" devices fit the time window",
      list+" held the same address at different possible event times."+extra];
    case "conflict": return ["Lease records overlap",
      list+" appear in this window. At least two leases for different devices overlap."+extra];
    case "partial": return ["Part of the window has no lease",
      first+" is the only candidate, but the records leave some possible event times uncovered."];
    default: return ["No matching lease found","The supplied records do not cover this address in the selected time window."];
  }
}

function showCase(){
  const entry=results.find(e=>e.c.id===selected);
  current = entry;
  $("save").disabled=!entry || !bounds;
  const detail=$("detail");
  if (!entry || !bounds) {
    detail.innerHTML='<p class="empty">'+(!bounds?"Resolve the clock range to continue.":"No matching events. Clear the search or change the filter.")+'</p>';
    return;
  }
  const {c,r}=entry, [heading,why]=describe(c,r);
  const open = detail.querySelector("details[open]")!==null;
  const e=escapeText;
  const lines = Object.keys(c.records);
  const checkText = model.checkRanges.length
    ? '<p><b>Reference checks</b> &nbsp;'+model.checkRanges.slice(0,6).map((pair,i)=>
      "Check "+(i+1)+" ("+range(pair)+")").join(" · ")+
      (model.checkCount>6?" · and "+(model.checkCount-6)+" more":"")+
      '. Common range '+range(model.bounds)+'. Checks are '+($("apply").checked?'on':'off')+'.</p>'
    : '';
  const rows=lines.map(i=>{
    const row=c.records[i];
    return '<tr><td>'+i+'</td><td>'+e(row.name)+'</td><td>'+e(row.start)+'</td><td>'+e(row.end)+'</td><td>'+(r.lines.includes(+i)?"Yes":"No")+'</td></tr>';
  }).join("");
  let change = "No change within ±120 s";
  if (c.change!==null){
    const next = assess(c,[c.change,c.change]).devices;
    change = signed(c.change)+" → "+(next.length ? next.join(", ") : "no lease");
  }
  detail.innerHTML='<div class="row"><span class="eyebrow">'+c.id+' · '+e(c.scope)+' · '+e(c.ip)+'</span>'+tag(r.verdict)+'</div>'+
    '<h2>'+e(heading)+'</h2><p>'+e(why)+'</p><div class="plot" id="plot"></div>'+
    '<div class="first"><b>First change from zero</b><span class="mono">'+e(change)+'</span>'+
    (c.change===null?'':'<button id="boundary">Test ±'+Math.ceil(Math.abs(c.change)/1e6)+' s without checks</button>')+'</div>'+
    '<div class="advice"><svg width="17" height="17" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="8" fill="#e1f5ee"/><path d="M5 9h8m-4-4 4 4-4 4" stroke="#036c60" fill="none" stroke-width="1.6"/></svg><p><b>Next check</b> &nbsp;'+guide[r.verdict]+'</p></div>'+
    '<details '+(open?"open":"")+'><summary>Source evidence &nbsp;·&nbsp; '+lines.length+' nearby lease '+(lines.length===1?"row":"rows")+'</summary>'+
    '<p>Event line '+c.line+' at '+e(c.time)+' · Effective correction '+range(bounds)+'.</p>'+
    checkText+(lines.length?'<table><thead><tr><th>Line</th><th>Device</th><th>Start (UTC)</th><th>End (UTC)</th><th>In range</th></tr></thead><tbody>'+rows+'</tbody></table>':'')+
    '<p>Rows refer to the original input files. The end time is exclusive. This table covers the full ±120 s search.</p></details>';
  $("plot").innerHTML=plot(c,bounds);
  if($("boundary")) $("boundary").onclick=()=>{
    $("apply").checked=false;
    $("tolerance").value=Math.ceil(Math.abs(c.change)/1e6);
    setFilter("all");
    $("tolerance").focus({preventScroll:true});
  };
}

function updateQueue(){
  const q=$("search").value.trim().toLowerCase();
  visible=results.filter(({c,r})=> (filter==="all" || (filter==="review"?r.verdict!=="stable":r.verdict==="stable")) &&
    [c.id,c.ip,c.scope].some(v=>v.toLowerCase().includes(q)));
  if(!visible.some(e=>e.c.id===selected)) {selected=visible[0]?.c.id;page=0;}
  const total=Math.max(1,Math.ceil(visible.length/pageSize));
  page=Math.max(0,Math.min(total-1,page));
  $("page").textContent=(page+1)+" / "+total;
  $("pager").hidden=total<=1;
  $("prev").disabled=page===0;
  $("next").disabled=page>=total-1;
  $("count").textContent=visible.length+" / "+model.cases.length;
  const block=visible.slice(page*pageSize,(page+1)*pageSize);
  $("queue").innerHTML=block.map(({c,r})=>'<button class="item" data-id="'+c.id+'" aria-current="'+(selected===c.id)+'">'+
    '<span class="row"><span class="mono">'+escapeText(c.ip)+'</span>'+tag(r.verdict)+'</span>'+
    '<span class="row"><span>'+c.id+' · '+escapeText(c.scope)+'</span><span>'+fmtTime(c.time)+' UTC</span></span></button>').join("") || '<div class="empty">No events in this view</div>';
  showCase();
}

function refresh(){
  const tolerance=Number($("tolerance").value);
  $("reading").textContent="±"+tolerance+" s";
  let lo=-tolerance*1e6,hi=tolerance*1e6;
  if($("apply").checked && model.bounds) {
    lo=Math.max(lo,model.bounds[0]); hi=Math.min(hi,model.bounds[1]);
  }
  bounds=lo<=hi?[lo,hi]:null;
  $("bad").hidden=!!bounds;
  $("checknote").textContent=!model.bounds?"No reference checks provided.":
    $("apply").checked?(bounds?"Effective correction "+range(bounds):"No common correction"):
    model.checkCount+" checks suggest "+range(model.bounds);
  results=model.cases.map(c=>({c,r:bounds?assess(c,bounds):{verdict:"invalid"}}));
  const stable=results.filter(e=>e.r.verdict==="stable").length;
  $("summary").innerHTML=[[results.length,"Events"],[bounds?results.length-stable:"–","Review"],[bounds?stable:"–","Stable"]]
    .map(([n,t])=>'<div class="stat"><b>'+n+'</b>'+t+'</div>').join("");
  updateQueue();
}

function setFilter(f){
  filter=f; page=0;
  document.querySelectorAll("[data-filter]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.filter===f)));
  refresh();
  $("queue").scrollTop=0;
}

$("queue").onclick=event=>{
  const b=event.target.closest("button");
  if (!b) return;
  selected=b.dataset.id;
  document.querySelectorAll(".item").forEach(i=>i.setAttribute("aria-current",String(i===b)));
  showCase();
};
$("search").oninput=()=>{page=0;updateQueue();$("queue").scrollTop=0;};
document.querySelectorAll("[data-filter]").forEach(b=>b.onclick=()=>setFilter(b.dataset.filter));
function turn(delta){
  page+=delta;
  selected=visible[page*pageSize].c.id;
  updateQueue();
  $("queue").scrollTop=0;
}
$("prev").onclick=()=>turn(-1);
$("next").onclick=()=>turn(1);
$("guide").onclick=()=>$("help").showModal();
$("close").onclick=()=>$("help").close();
$("save").onclick=()=>{
  if(!current || !bounds) return;
  const {c,r}=current;
  const record={tool:"LeaseShift "+model.version, synthetic:model.demo, identifiers:model.identifiers,
    units:"Signed microseconds added to sensor time. Both limits inclusive.",
    toleranceSeconds:Number($("tolerance").value), checksApplied:$("apply").checked,
    checkBounds:model.bounds,checkRanges:model.checkRanges,effectiveOffsets:bounds, event:c, assessment:r,
    nextCheck:guide[r.verdict],limit:"Lease evidence alone cannot establish a sender or person."};
  const url=URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:"application/json"}));
  const link=document.createElement("a"); link.download="LeaseShift-"+c.id+".json";link.href=url;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
};
$("tolerance").value=model.seconds;
$("apply").disabled=!model.bounds;
$("apply").checked=model.applied;
$("tolerance").oninput=refresh;
$("apply").onchange=refresh;
$("mode").textContent=model.demo?"Synthetic example  /  Campus Wi-Fi":model.identifiers?"Local analysis  /  Identifiers included":"Local analysis  /  Identifiers aliased";
$("try").textContent=model.demo?"Start with E-001 at ±30 s. Lower the slider to 17 s, then raise it to 18 s. Return to 30 s and turn on the clock checks. Compare E-002, where a conflict persists.":"Choose an event and vary the clock uncertainty. Use clock checks only if both sources used a common, stable time reference.";
$("foot").textContent="LeaseShift "+model.version+"  /  "+model.leaseCount+" lease records  /  Offline";
window.addEventListener("resize",()=>{if(current && bounds && $("plot")) $("plot").innerHTML=plot(current.c,bounds);});
refresh();
