// Minimal canvas/DOM harness: checks the render loop and routes, not pixel output.
const vm=require('vm'),fs=require('fs'),assert=require('assert');
const ctx=new Proxy({}, {get:(o,k)=>k==='measureText'?t=>({width:t.length*6}):()=>{},set:()=>true});
class El{constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.style={};this.classList={toggle(){}};this.textContent='';this.value='';this.width=0;this.height=0}append(e){this.children.push(e)}replaceChildren(){this.children=[]}contains(){return false}querySelector(){return null}querySelectorAll(){return []}getContext(){return ctx}getBoundingClientRect(){return {width:1000,height:550,left:0,top:0}}addEventListener(){}}
const els=new Map(),document={getElementById:id=>{if(!els.has(id))els.set(id,new El());return els.get(id)},createElement:t=>new El(t),activeElement:null};
const sandbox={document,console,devicePixelRatio:1,requestAnimationFrame(){},setInterval(){},fetch:()=>new Promise(()=>{}),Date,Math,Map,Set,JSON,Array};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync('town.js','utf8'),sandbox);
vm.runInContext(`state={agents:[{role:'CEO',name:'Alex'},{role:'Sales',name:'Casey'}],divisions:[{id:1,name:'Shop',template:'shop'}],visits:[],motions:[],electorate:[],activity:[],running:true};frame(1000);state.visits=[{role:'Sales',destination:'@division:1',ts:Date.now()/1000,detail:'Create product'}];frame(1050);`,sandbox);
assert(vm.runInContext("people.get('Sales').route.length>0",sandbox));assert(vm.runInContext("people.get('Sales').dest==='@division:1'",sandbox));
vm.runInContext("for(let t=1100;t<18000;t+=50)frame(t)",sandbox);
assert(vm.runInContext("people.get('Sales').route.length===0",sandbox));
console.log('Canvas frame and work destination navigation passed (mock DOM).');
