"use strict";
const $=id=>document.getElementById(id);
const fmt=(n,d=1)=>Number(n).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names={normal:"Normal",leak:"Pipe leakage",blockage:"Restricted flow",stuck_valve:"Stuck-open valve",overwatering:"Excess irrigation",uncertain:"Needs inspection"};
const classFor=l=>l==="normal"?"normal":l==="uncertain"?"uncertain":"issue";
const colors={normal:"#4e875c",issue:"#bb5b37",uncertain:"#b38b35"};
const makeId=()=>typeof crypto.randomUUID==="function"?crypto.randomUUID():("10000000-1000-4000-8000-100000000000").replace(/[018]/g,c=>(Number(c)^crypto.getRandomValues(new Uint8Array(1))[0]&15>>Number(c)/4).toString(16));
let sid;
try{sid=localStorage.getItem("dropsignal-session");if(!/^[0-9a-f-]{36}$/i.test(sid||"")){sid=makeId();localStorage.setItem("dropsignal-session",sid)}}catch{sid=makeId()}
let state=null,selected="B",playing=false,timer=null,busy=false,model=null,currentPage="overview";
const root="/api/session/"+sid;
async function call(path="",body=null){
  const options=body===null?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};
  const res=await fetch(root+path,options);
  if(!res.ok)throw new Error("Service returned "+res.status);
  return res.json();
}
function setOnline(ok){$("connection").className="status "+(ok?"online":"offline");$("connection").innerHTML="<i></i>"+(ok?"Service online":"Service unavailable")}
function showError(e){$("error").textContent="Unable to update the simulation: "+e.message+". Check that the Python service is running.";$("error").classList.remove("hidden");setOnline(false);pause()}
function pause(){playing=false;clearInterval(timer);timer=null;$("play").textContent="▶ Run simulation"}
async function update(path="",body=null){
  if(busy)return false;
  busy=true;for(const id of ["inject","step","reset","repair"])$(id).disabled=true;
  try{state=await call(path,body);$("error").classList.add("hidden");setOnline(true);render();return true}
  catch(e){showError(e);return false}
  finally{busy=false;for(const id of ["inject","step","reset"])$(id).disabled=false;$("repair").disabled=!state?.scenario[selected]}
}
function page(name){if(!["overview","incidents","model","guide"].includes(name))name="overview";currentPage=name;
 for(const el of document.querySelectorAll(".page"))el.classList.toggle("hidden",el.id!==name);
 document.querySelectorAll(".nav").forEach(el=>el.classList.toggle("active",el.dataset.page===name));
 $("pageName").textContent={overview:"Overview",incidents:"Incident log",model:"Model lab",guide:"Data & architecture"}[name];
 if(name==="model")loadModel();else if(name==="incidents")renderIncidents();else if(name==="overview"&&state)render();
 window.scrollTo({top:0,behavior:"instant"});
}
document.querySelectorAll(".nav").forEach(el=>el.addEventListener("click",()=>{location.hash=el.dataset.page;page(el.dataset.page)}));
window.addEventListener("hashchange",()=>page(location.hash.slice(1)||"overview"));
function setSelected(z){selected=z;$("scenarioZone").value=z;renderDetails();drawMap();renderZoneButtons()}
function render(){
 if(!state)return;
 $("clock").textContent="Virtual "+state.time.slice(11);
 $("totalFlow").textContent=fmt(state.total_flow_lpm);
 $("excessFlow").textContent=fmt(state.total_excess_lpm);
 $("activeAlerts").textContent=state.alerts;$("navAlerts").textContent=state.alerts;
 $("healthLine").textContent=state.alerts===0?"All zones classified normal":state.alerts+" zone"+(state.alerts===1?"":"s")+" need attention";
 $("excessSubtitle").textContent=state.total_excess_lpm>0?"Estimated from sensor residuals":"No predicted avoidable flow";
 renderDetails();renderZoneButtons();drawMap();drawChart();renderSavings();renderIncidents();
 const faults=Object.entries(state.scenario);
 $("scenarioTruth").textContent=faults.length?"Injected ground truth (simulator only): "+faults.map(([z,f])=>"Zone "+z+" · "+names[f.fault]+" · "+Math.round(f.severity*100)+"% severity").join(" | "):"No injected faults. Select a scenario to test detection.";
}
function renderZoneButtons(){if(!state)return;$("zoneSelector").innerHTML=state.zones.map(r=>'<button data-zone="'+r.zone+'" aria-pressed="'+(selected===r.zone)+'" class="'+(selected===r.zone?"selected":"")+'"> <span style="color:'+colors[classFor(r.label)]+'">●</span> Zone '+r.zone+'</button>').join("");$("zoneSelector").querySelectorAll("button").forEach(b=>b.onclick=()=>setSelected(b.dataset.zone))}
function renderDetails(){if(!state)return;const r=state.zones.find(z=>z.zone===selected),cfg=state.farm.zones.find(z=>z.id===selected);if(!r)return;
 $("detailZone").textContent="Zone "+selected;
 $("diagnosis").className="diagnosis "+classFor(r.label);
 $("diagnosis").innerHTML='<span class="diag-dot"></span><div><small>'+esc(cfg.crop.toUpperCase())+' · AI DIAGNOSIS</small><h3>'+esc(r.diagnosis)+'</h3><div class="confidence">'+Math.round(r.confidence*100)+'% top class score · '+(r.anomaly?"Unusual pattern":"Within anomaly threshold")+'</div></div>';
 const cards=[["Metered flow",fmt(r.flow_lpm),"L/min"],["Branch pressure",fmt(r.pressure_bar,2),"bar"],["Soil moisture",fmt(r.moisture_pct),"%"],["Valve feedback",fmt(100*r.valve_feedback,0),"%"],["Scheduled flow",fmt(r.scheduled_flow_lpm),"L/min"],["Estimated excess",fmt(r.excess_lpm),"L/min"]];
 $("sensorGrid").innerHTML=cards.map(([l,v,u])=>'<div class="sensor"><small>'+esc(l)+'</small><strong>'+esc(v)+' <span>'+esc(u)+'</span></strong></div>').join("");
 $("evidence").innerHTML=r.evidence.map(e=>"<li>"+esc(e)+"</li>").join("");
 $("action").textContent=r.action+(r.shortage_lpm>0?" Estimated unmet flow: "+fmt(r.shortage_lpm)+" L/min.":"");
 $("repair").disabled=busy||!state.scenario[selected];
}
const map=$("farmCanvas"),ctx=map.getContext("2d");
const plots={A:{x:34,y:190,w:383,h:184},B:{x:583,y:190,w:383,h:184},C:{x:34,y:418,w:383,h:184},D:{x:583,y:418,w:383,h:184}};
function rounded(c,x,y,w,h,r,fill,stroke=null,width=1){c.beginPath();c.roundRect(x,y,w,h,r);if(fill){c.fillStyle=fill;c.fill()}if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke()}}
function txt(c,t,x,y,size=18,color="#385440",weight="500",align="left"){c.fillStyle=color;c.textAlign=align;c.textBaseline="middle";c.font=weight+" "+size+"px system-ui, sans-serif";c.fillText(t,x,y)}
function pipe(c,pts,color,width=10,dash=[]){c.save();c.strokeStyle=color;c.lineWidth=width;c.lineCap="round";c.lineJoin="round";c.setLineDash(dash);c.beginPath();pts.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.stroke();c.restore()}
function circle(c,x,y,r,fill,stroke=null){c.beginPath();c.arc(x,y,r,0,2*Math.PI);c.fillStyle=fill;c.fill();if(stroke){c.strokeStyle=stroke;c.lineWidth=2;c.stroke()}}
function drawMap(){if(!state)return;const c=ctx;c.clearRect(0,0,1000,640);c.fillStyle="#eaf0df";c.fillRect(0,0,1000,640);
 // field context: tracks, fine terrain grid and irrigation components
 c.strokeStyle="#dce5d0";c.lineWidth=1;for(let i=0;i<1000;i+=26){c.beginPath();c.moveTo(i,0);c.lineTo(i,640);c.stroke()}for(let i=0;i<640;i+=26){c.beginPath();c.moveTo(0,i);c.lineTo(1000,i);c.stroke()}
 rounded(c,448,156,104,470,16,"#e3dfca",null);rounded(c,20,382,960,28,10,"#e3dfca");
 // main reservoir & plumbing
 rounded(c,36,27,190,117,16,"#d4e8ea","#97bdc3",2);
 c.save();c.beginPath();c.roundRect(44,67,174,69,9);c.clip();for(let i=0;i<6;i++){c.beginPath();for(let x=35;x<230;x++){const y=75+i*12+3*Math.sin(x/10+i);x===35?c.moveTo(x,y):c.lineTo(x,y)}c.strokeStyle=i%2?"#8bbbc8":"#bddde4";c.lineWidth=3;c.stroke()}c.restore();
 txt(c,"Reservoir",131,45,20,"#24566a","700","center");txt(c,"Water source",131,126,12,"#416b75","650","center");
 pipe(c,[[226,88],[271,88]],"#3487a4",11);pipe(c,[[338,88],[378,88]],"#3487a4",11);pipe(c,[[446,88],[500,88],[500,577]],"#347f9e",11);
 circle(c,305,88,33,"#fff","#478ca0");circle(c,305,88,17,"#c2e1e6","#478ca0");pipe(c,[[295,88],[306,78],[316,88],[306,98],[295,88]],"#3b7c8e",3);
 rounded(c,380,56,66,64,10,"#fff","#478ca0",2);for(let i=0;i<4;i++)pipe(c,[[392+i*13,68],[392+i*13,108]],"#91bdc9",4);
 txt(c,"Pump",305,132,16,"#3c6559","700","center");txt(c,"Filter",413,132,16,"#3c6559","700","center");
 circle(c,500,153,13,"#fbfdf8","#347f9e");txt(c,"M",500,153,14,"#347f9e","800","center");txt(c,"Main manifold",522,153,15,"#426650","650");
 rounded(c,700,36,264,100,11,"#f9fcf5","#d4e1d0",1);
 txt(c,"Source pressure",719,55,14,"#64806b","600");txt(c,fmt(state.zones[0].source_pressure_bar,2)+" bar",719,81,26,"#244b3d","750");
 txt(c,"Flow meters · valve feedback",719,113,13,"#6b806e","500");
 // Zones: per-branch sensor and irrigation field
 for(const [z,b] of Object.entries(plots)){
  const r=state.zones.find(o=>o.zone===z),cfg=state.farm.zones.find(o=>o.id===z),k=classFor(r.label),col=colors[k],left=b.x<500, cy=b.y+106;
  rounded(c,b.x,b.y,b.w,b.h,14,z==="D"?"#e5eae0":"#dce8c8",selected===z?"#2f6d4c":"#adbf99",selected===z?4:1.5);
  // real topology: main to zone flow sensor and lateral line
  pipe(c,[[500,cy],[left?b.x+b.w:b.x,cy]],k==="normal"?"#347f9e":col,10,k==="normal"?[]:[15,8]);
  const sx=left?458:542;circle(c,sx,cy,12,"#fdfdf9",col);circle(c,sx,cy,5,col);
  txt(c,"F/P",sx,cy-23,12,"#3b5e4d","700","center");
  const innerStart=left?b.x+24:b.x+21,innerEnd=b.x+b.w-22;
  pipe(c,[[left?b.x+b.w:b.x,cy],[left?innerEnd:innerStart,cy]],"#46859a",6);
  // symbolic crop rows, drip lines and emitter patterns
  c.save();c.globalAlpha=.95;
  for(let row=0;row<3;row++){
    const y=b.y+72+row*24;
    pipe(c,[[innerStart,y],[innerEnd,y]],"#8ba57d",2);
    for(let x=innerStart+9;x<innerEnd;x+=28){
      if(z==="A"||z==="C"){circle(c,x,y,7,z==="A"?"#78985f":"#6c965e");circle(c,x-2,y-2,3,"#acc48d")}
      else if(z==="D"){rounded(c,x-7,y-5,14,10,3,"#92b28a","#7ca175",.7)}
      else {pipe(c,[[x,y+6],[x,y-5]],"#5e935b",2);circle(c,x-3,y-3,3,"#709e64");circle(c,x+3,y-4,3,"#709e64")}
    }
  }c.restore();
  txt(c,"ZONE "+z,b.x+16,b.y+19,12,"#456951","800");txt(c,cfg.crop,b.x+16,b.y+43,23,"#234b37","700");
  rounded(c,b.x+b.w-100,b.y+13,84,28,8,k==="normal"?"#eff6e6":k==="issue"?"#fff0de":"#fff6d7",col,1);
  txt(c,k==="normal"?"NORMAL":k==="issue"?"ALERT":"REVIEW",b.x+b.w-58,b.y+27,12,col,"800","center");
  rounded(c,b.x+12,b.y+b.h-38,b.w-24,28,7,"#f5f8ee");
  txt(c,fmt(r.flow_lpm)+" L/min",b.x+22,b.y+b.h-24,17,"#214b3c","750");
  txt(c,fmt(r.pressure_bar,2)+" bar",b.x+b.w-20,b.y+b.h-24,15,"#476b57","600","right");
 }
 txt(c,"N",977,619,12,"#78907b","700","center");pipe(c,[[977,607],[977,592]],"#78907b",2);pipe(c,[[972,599],[977,592],[982,599]],"#78907b",2);
}
map.onclick=e=>{const box=map.getBoundingClientRect(),x=(e.clientX-box.left)*1000/box.width,y=(e.clientY-box.top)*640/box.height;for(const [z,p] of Object.entries(plots))if(x>=p.x&&x<=p.x+p.w&&y>=p.y&&y<=p.y+p.h){setSelected(z);return}};
const chart=$("chartCanvas"),cc=chart.getContext("2d");
function drawChart(){if(!state)return;const series=state.history,scope=$("chartScope").value,vals=series.map(h=>scope==="total"?[h.flow_lpm,h.scheduled_lpm]:[h.zones[scope].flow_lpm,h.zones[scope].scheduled_lpm]);const c=cc,w=800,h=270,l=48,r=17,t=22,b=37,P=w-l-r,H=h-t-b;
 c.clearRect(0,0,w,h);if(!vals.length)return;const top=Math.max(10,Math.ceil(Math.max(...vals.flat())/10)*10);for(let i=0;i<=4;i++){const y=t+i*H/4;c.strokeStyle="#e4eae2";c.lineWidth=1;c.beginPath();c.moveTo(l,y);c.lineTo(w-r,y);c.stroke();txt(c,fmt(top*(1-i/4),0),l-8,y,12,"#718273","500","right")}
 txt(c,"L/min",l,8,12,"#718273");
 const xx=i=>l+(vals.length===1?0:i/(vals.length-1))*P,yy=v=>t+H-v/top*H;
 for(const [j,color] of [[1,"#a0b2a0"],[0,"#287557"]]){c.beginPath();vals.forEach((v,i)=>i?c.lineTo(xx(i),yy(v[j])):c.moveTo(xx(i),yy(v[j])));if(j===0){c.lineTo(xx(vals.length-1),t+H);c.lineTo(xx(0),t+H);c.closePath();const grad=c.createLinearGradient(0,t,0,t+H);grad.addColorStop(0,"#dceee1");grad.addColorStop(1,"#f9fbf8");c.fillStyle=grad;c.fill();c.beginPath();vals.forEach((v,i)=>i?c.lineTo(xx(i),yy(v[j])):c.moveTo(xx(i),yy(v[j])))}c.strokeStyle=color;c.lineWidth=j===0?3:2;c.setLineDash(j===1?[6,5]:[]);c.stroke();c.setLineDash([])}
 // redraw the planned line above the actual fill
 c.beginPath();vals.forEach((v,i)=>i?c.lineTo(xx(i),yy(v[1])):c.moveTo(xx(i),yy(v[1])));c.strokeStyle="#8c9e8e";c.lineWidth=2;c.setLineDash([6,5]);c.stroke();c.setLineDash([]);
 for(const i of [...new Set([0,Math.floor((vals.length-1)/3),Math.floor(2*(vals.length-1)/3),vals.length-1])])txt(c,series[i].time.slice(11),xx(i),h-17,12,"#7a897c","500","center");
 circle(c,xx(vals.length-1),yy(vals[vals.length-1][0]),4,"#287557","#fff")
}
function bounded(id,min,max,defaultValue){const n=Number($(id).value);return Number.isFinite(n)&&$(id).value!==""?Math.min(max,Math.max(min,n)):defaultValue}
function renderSavings(){const d=bounded("days",1,30,7),hr=bounded("hours",0,24,8),p=bounded("tariff",0,1000,6),q=state?.total_excess_lpm||0,daily=q*60*hr/1000;
 $("daysVal").textContent=d+" day"+(d===1?"":"s");$("dailyLoss").textContent=fmt(daily,2);$("dailyLabel").textContent="At "+hr+" operating hours/day";$("saving").textContent=fmt(daily*d,2);$("money").textContent=fmt(daily*d*p,2);
 const priority=(state?.zones||[]).filter(z=>z.excess_lpm>0).sort((a,b)=>b.excess_lpm-a.excess_lpm);
 $("priorityList").innerHTML=priority.length?'<div class="section-label">WATER-SAVING PRIORITIES</div>'+priority.map(z=>'<button class="priority" data-zone="'+z.zone+'"><span>Zone '+z.zone+' · '+esc(z.diagnosis)+'</span><strong>'+fmt(z.excess_lpm*60*hr*d/1000,2)+' m³</strong></button>').join(""):'<p class="fine">No predicted water-saving interventions. Restrictions and uncertain diagnoses still require inspection.</p>';
 $("priorityList").querySelectorAll("button").forEach(b=>b.onclick=()=>{setSelected(b.dataset.zone);document.querySelector(".details-panel").scrollIntoView({behavior:"smooth",block:"start"})})
}
for(const id of ["days","hours","tariff"])$(id).oninput=renderSavings;
$("chartScope").onchange=drawChart;$("severity").oninput=()=>$("severityVal").textContent=$("severity").value+"%";
$("scenarioZone").onchange=()=>setSelected($("scenarioZone").value);
$("play").onclick=()=>{if(playing){pause();return}playing=true;$("play").textContent="❚❚ Pause simulation";update("/step",{steps:1});timer=setInterval(()=>update("/step",{steps:1}),1250)};
$("step").onclick=()=>update("/step",{steps:1});
$("jumpScenario").onclick=()=>{$("scenarioPanel").scrollIntoView({behavior:"smooth",block:"start"});$("scenarioZone").focus({preventScroll:true})};
$("inject").onclick=async()=>{selected=$("scenarioZone").value;if(await update("/incident",{zone:selected,fault:$("faultType").value,severity:Number($("severity").value)/100})){document.querySelector(".farm-panel").scrollIntoView({behavior:"smooth",block:"start"})}};
$("repair").onclick=()=>update("/repair",{zone:selected});
$("reset").onclick=()=>{pause();update("/reset",{})};
$("download").onclick=$("exportIncidents").onclick=()=>window.location.assign(root+"/export.csv");
function renderIncidents(){if(!state)return;const counts=[["Active zones",state.alerts],["State changes",state.events.length],["Recoveries",state.events.filter(e=>e.label==="normal").length]];
 $("incidentSummary").innerHTML=counts.map(([l,v])=>'<div class="metric"><div class="metric-label">'+esc(l)+'</div><div class="metric-value">'+v+'</div></div>').join("");
 $("incidentList").innerHTML=state.events.length?state.events.map(e=>'<div class="event"><time>'+esc(e.time.replace("T"," "))+'</time><b>Zone '+esc(e.zone)+'</b><p><strong class="tag-'+classFor(e.label)+'">'+esc(names[e.label])+'</strong> — '+esc(e.message)+'</p></div>').join(""):'<div class="empty">No diagnosis transitions recorded yet. Inject an incident in Overview to test the system.</div>';
}
async function loadModel(){try{if(!model){const res=await fetch("/api/model");if(!res.ok)throw Error("Could not load metrics");model=await res.json()}const m=model;
 $("modelMetrics").innerHTML=[["Held-out macro F1",fmt(m.macro_f1*100,1)+"%","Raw Random Forest"],["Balanced accuracy",fmt(m.balanced_accuracy*100,1)+"%","Average recall across classes"],["Test scenario groups",m.test_episodes,"Entire episodes held out"],["Training observations",m.train_rows.toLocaleString(),"Telemetry samples"]].map(([l,v,s])=>'<article class="metric"><div class="metric-label">'+esc(l)+'</div><div class="metric-value">'+esc(v)+'</div><div class="metric-sub">'+esc(s)+'</div></article>').join("");
 const short={normal:"Normal",leak:"Leak",blockage:"Block",stuck_valve:"Valve",overwatering:"Overwater"};
 const matrix=m.confusion_matrix;let html='<table class="matrix"><thead><tr><th>Actual ↓ / Pred →</th>'+m.labels.map(l=>'<th>'+esc(short[l])+'</th>').join("")+"</tr></thead><tbody>";
 matrix.forEach((row,i)=>{const max=Math.max(...row,1);html+="<tr><th>"+esc(short[m.labels[i]])+"</th>"+row.map((v,j)=>'<td style="background:'+(i===j?"rgba(49,116,72,":"rgba(191,91,58,")+(.06+v/max*.68)+');color:'+(v/max>.6?"white":"#34513d")+'">'+v+"</td>").join("")+"</tr>"});$("confusion").innerHTML=html+"</tbody></table>";
 $("features").innerHTML=Object.entries(m.feature_importance).map(([k,v])=>'<div class="feature-row"><span>'+esc(k.replaceAll("_"," "))+'</span><div class="bar"><span style="width:'+Math.min(100,v*100)+'%"></span></div><b>'+fmt(v*100,1)+'%</b></div>').join("");
 $("provenance").textContent=m.provenance;
 $("modelInfo").innerHTML='<ul><li>'+m.rows.toLocaleString()+' rows across '+m.episodes+' independently randomized episodes; '+m.train_episodes+' train / '+m.test_episodes+' test.</li><li>Random Forest: 120 trees. Isolation Forest: normal training samples only; binary anomaly F1 '+fmt(m.anomaly_binary_f1*100,1)+'%.</li><li>Simple threshold baseline macro F1 '+fmt(m.baseline_macro_f1*100,1)+'%. Both measured on the same held-out split.</li><li>Live policy abstains at low confidence; metrics above are raw classifier scores, not calibrated confidence or field performance.</li><li>Training and evaluation use the same simulator family. Real-world transfer, false-alarm calibration, and operational reliability remain unverified.</li></ul>';
 }catch(e){$("modelInfo").textContent=e.message}}
page(location.hash.slice(1)||"overview");
update();
