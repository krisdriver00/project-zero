// Minimal canvas/DOM harness: checks the render loop and routes, not pixel output.
const vm=require('vm'),fs=require('fs'),assert=require('assert');
const ctx=new Proxy({}, {get:(o,k)=>k==='measureText'?t=>({width:t.length*6}):()=>{},set:()=>true});
class El{constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.style={};this.classList={toggle(){}};this.textContent='';this.value='';this.width=0;this.height=0}append(e){this.children.push(e)}replaceChildren(){this.children=[]}contains(){return false}querySelector(){return null}querySelectorAll(){return []}getContext(){return ctx}getBoundingClientRect(){return {width:1000,height:550,left:0,top:0}}addEventListener(){}}
const els=new Map(),document={getElementById:id=>{if(!els.has(id))els.set(id,new El());return els.get(id)},createElement:t=>new El(t),activeElement:null};
const sandbox={document,console,devicePixelRatio:1,requestAnimationFrame(){},setInterval(){},fetch:()=>new Promise(()=>{}),Date,Math,Map,Set,JSON,Array};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync('town.js','utf8'),sandbox);
vm.runInContext(`state={agents:[{role:'CEO',name:'Alex'},{role:'Sales',name:'Casey'}],divisions:[{id:1,name:'Shop',template:'shop'}],visits:[],motions:[],electorate:[],activity:[],running:true};frame(1000);state={...state,visits:[{role:'Sales',destination:'@division:1',ts:Date.now()/1000,detail:'Create product'}]};frame(1050);`,sandbox);
assert(vm.runInContext("people.get('Sales').route.length>0",sandbox));assert(vm.runInContext("people.get('Sales').dest==='@division:1'",sandbox));
vm.runInContext("for(let t=1100;t<18000;t+=50)frame(t)",sandbox);
assert(vm.runInContext("people.get('Sales').route.length===0",sandbox));
console.log('Canvas frame and work destination navigation passed (mock DOM).');
// Seven residents, real paired handover + all-party meeting.
vm.runInContext(`
people.clear();slots.clear();
state.agents=['CEO','Finance','Research','Development','Marketing','Sales','Operations'].map(role=>({role,name:role}));
state.divisions=[];state.visits=[];frame(19000);
state={...state,visits:[{role:'Sales',destination:'Marketing',ts:Date.now()/1000,detail:'Talking to Marketing'}]};frame(19050);
`,sandbox);
assert(vm.runInContext("people.get('Sales').dest==='Marketing'&&people.get('Marketing').dest==='Marketing'",sandbox));
let violations=0;
for(let i=19100;i<52000;i+=50){
 vm.runInContext('frame('+i+')',sandbox);
 violations+=vm.runInContext(`[...people.values()].filter(p=>[...stableCoords(places()).values()].some(([x,y])=>Math.abs(p.x-x)<.70&&Math.abs(p.y-y)<.57)).length`,sandbox);
}
assert.equal(violations,0);
assert(vm.runInContext("Math.hypot(people.get('Sales').x-people.get('Marketing').x,people.get('Sales').y-people.get('Marketing').y)<.85",sandbox));
assert(vm.runInContext("Math.hypot(people.get('Sales').x-people.get('Marketing').x,people.get('Sales').y-people.get('Marketing').y)>=.20",sandbox));
vm.runInContext(`state={...state,motions:[{id:1,status:'open'}],electorate:state.agents.map(a=>({motion:1,role:a.role}))};frame(52000)`,sandbox);
for(let i=52050;i<97000;i+=50){
 vm.runInContext('frame('+i+')',sandbox);
 violations+=vm.runInContext(`[...people.values()].filter(p=>[...stableCoords(places()).values()].some(([x,y])=>Math.abs(p.x-x)<.70&&Math.abs(p.y-y)<.57)).length`,sandbox);
}
assert.equal(violations,0);
let m=vm.runInContext("[...people.values()].map(p=>({dest:p.dest,goal:p.goal,x:p.x,y:p.y,arrived:p.arrived}))",sandbox);
assert(m.every(x=>x.dest==='CEO'));assert(m.every(x=>x.arrived),JSON.stringify(m));assert.equal(new Set(m.map(x=>x.goal.join(','))).size,7);
console.log('Conversation pairs converge without overlap; all seven meeting slots are distinct; no building footprint intersections.');

// Cottage destinations and indoor state are visual only; no footprint crossing.
vm.runInContext(`state={...state,motions:[],electorate:[],visits:[],busy:false};frame(135000)`,sandbox);
for(let i=135050;i<178000;i+=50)vm.runInContext('frame('+i+')',sandbox);
assert(vm.runInContext("places().filter(x=>x.template==='home').length===7",sandbox));
assert(vm.runInContext("people.get('CEO').dest==='@home:CEO'&&people.get('CEO').indoor",sandbox));
assert(vm.runInContext("!people.get('CEO').walking",sandbox));
vm.runInContext(`state={...state,motions:[{id:2,status:'open',kind:'strategy'}],electorate:state.agents.map(a=>({motion:2,role:a.role}))};frame(178050)`,sandbox);
assert(vm.runInContext("!people.get('CEO').indoor&&people.get('CEO').dest==='CEO'",sandbox));
console.log('Residents reach private cottages and leave for a strategy meeting.');
