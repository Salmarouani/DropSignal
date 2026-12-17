// DOM/canvas stub: verifies dashboard code consumes real API payloads, not browser layout.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const fixture=JSON.parse(fs.readFileSync(process.argv[2],"utf8"));
const html=fs.readFileSync("static/index.html","utf8");
const code=fs.readFileSync("static/app.js","utf8");
const canvas=new Proxy({createLinearGradient:()=>({addColorStop(){}})},{get:(o,k)=>k in o?o[k]:()=>{}});
function el(id){return {id,textContent:"",innerHTML:"",value:"",className:"",disabled:false,style:{},classList:{add(){},remove(){},toggle(){}},getContext(){return canvas},querySelectorAll(){return []},scrollIntoView(){},focus(){},addEventListener(){}}}
const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(x=>[x[1],el(x[1])]));
Object.assign(elements.days,{value:"7"});elements.hours.value="8";elements.tariff.value="6";elements.chartScope.value="total";elements.scenarioZone.value="B";elements.faultType.value="leak";elements.severity.value="85";
let response=fixture.normal;
const context={document:{getElementById:id=>{assert(elements[id],"Unknown id "+id);return elements[id]},querySelectorAll:()=>[],querySelector:()=>el("mock")},window:{scrollTo(){},addEventListener(){}},localStorage:{getItem:()=>null,setItem(){}},crypto:require("node:crypto").webcrypto,location:{hash:"",assign(){}},fetch:async(path)=>({ok:true,json:async()=>path==="/api/model"?fixture.metrics:response}),setInterval(){return 1},clearInterval(){},console};
vm.createContext(context);vm.runInContext(code,context);
(async()=>{await new Promise(r=>setImmediate(r));assert.notEqual(elements.totalFlow.textContent,"—");assert.ok(elements.diagnosis.innerHTML.includes("Normal"));
 response=fixture.leak;await elements.inject.onclick();assert.ok(elements.diagnosis.innerHTML.includes("Pipe leakage"));assert.equal(elements.activeAlerts.textContent,fixture.leak.alerts);assert.ok(elements.priorityList.innerHTML.includes("Zone B"));assert.ok(Number(elements.saving.textContent.replaceAll(",",""))>0);
 elements.days.value="15";elements.days.oninput();assert.equal(elements.daysVal.textContent,"15 days");
 response=fixture.repaired;await elements.repair.onclick();assert.ok(elements.scenarioTruth.textContent.includes("No injected faults"));assert.ok(elements.incidentList.innerHTML.includes("Pipe leakage"));
 await vm.runInContext("loadModel()",context);assert.ok(elements.confusion.innerHTML.includes("matrix"));assert.ok(elements.modelMetrics.innerHTML.includes("Held-out macro F1"));console.log("Frontend logic smoke test passed (DOM/canvas stub; not visual browser QA).");
})().catch(e=>{console.error(e);process.exitCode=1});
