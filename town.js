const $=id=>document.getElementById(id), money=n=>'£'+((n||0)/100).toFixed(2);let lastTabKey='',state=null, tab='Town Hall',selected='CEO',angle=.65,zoom=1,people=new Map(),hit=[],drag=null,dragged=false;
const names={CEO:'Town Hall',Finance:'Bank',Research:'Research Lab',Development:'Workshop',Marketing:'Media Studio',Sales:'Market Office',Operations:'Operations Centre','@advice':"Dave's Advisory Office",'@tools':'Tool Workshop'},colors={CEO:'#b76d50',Finance:'#a6aeb4',Research:'#a8c9d7',Development:'#ba9d77',Marketing:'#d4a1b4',Sales:'#d6bd80',Operations:'#a4b896','@advice':'#a8b6f0','@tools':'#e2af63'};
function make(p,tag,txt,cls){let e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;p.append(e);return e}
function btn(p,txt,fn){let b=make(p,'button',txt);b.onclick=fn;return b}
async function post(path,data={}){try{let r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Zero':'1'},body:JSON.stringify(data)});let j=await r.json();$('msg').textContent=r.ok?'Saved':(j.detail||'Request failed');await refresh()}catch(e){$('msg').textContent='Connection failed'}}
async function refresh(){try{let r=await fetch('/api/state');if(!r.ok)throw Error();state=await r.json();drawUI()}catch(e){$('msg').textContent='Server waking or unavailable'}}
function item(p,title,body){let d=make(p,'div',null,'item');make(d,'h3',title);if(body)make(d,'div',body);return d}
function motion(){return state?.motions.find(x=>x.status==='open')}
function drawUI(){let s=state;$('status').textContent=s.running?'Enabled':'Paused';$('status').className='badge '+(s.running?'online':'');$('toggle').textContent=s.running?'Pause company':'Start company';$('toggle').className=s.running?'danger':'primary';$('turn').disabled=!s.running||s.busy;$('auto').textContent='Auto: '+(s.auto?'on':'off');$('stats').replaceChildren();for(let [k,v] of [['Cleared revenue',money(s.revenue)+' / £25'],['Available funds',money(s.balance-s.reserve)],['Residents',s.agents.length],['AI calls · rolling 24h',s.daily+' / '+s.limit]]){let d=make($('stats'),'div',k,'stat');make(d,'b',v);if(k==='Cleared revenue'){let p=make(d,'div',null,'progress');make(p,'i').style.width=Math.min(100,s.revenue/25)+'%'}}
let a=s.activity[0]||{};$('sceneState').textContent=s.running?(s.busy?a.role+' · '+a.phase+' · '+a.detail:motion()?'Town Hall meeting pending next turn':'Waiting for next turn'):'Company paused';$('selectedTitle').textContent=displayName(selected);$('selected').replaceChildren();let agent=s.agents.find(x=>x.role===selected);if(agent)make($('selected'),'p',agent.name+' · '+agent.role,'muted');if(selected==='CEO'&&motion())make($('selected'),'p','Meeting: '+(motion().kind==='division'?'open ':'hire ')+motion().role,'chat');s.logs.filter(x=>x.role===selected).slice(0,3).forEach(x=>item($('selected'),x.created,x.body));if(!$('selected').children.length)make($('selected'),'p','No activity recorded yet.');$('live').replaceChildren();let m=motion();if(m){let all=[...s.debate.filter(x=>x.motion===m.id).map(x=>[x.role,x.argument]),...s.votes.filter(x=>x.motion===m.id).map(x=>[x.role,(x.agree?'Agreed: ':'Disagreed: ')+x.reason])];all.slice(-5).reverse().forEach(x=>item($('live'),x[0],x[1]));if(!all.length)make($('live'),'p','Meeting awaiting first debate contribution.')}else{s.logs.slice(0,3).forEach(x=>item($('live'),x.role,x.body.slice(0,420)));}
drawTab()}
const tabs=['Town Hall','Divisions','Shop','Advisory','Tools','Tasks','Files','Research','Memory','Approvals','Payments','Ledger','Activity','Constitution'];
tabs.forEach(t=>btn($('tabs'),t,()=>{tab=t;lastTabKey='';drawTab()}));
function drawTab(){if(!state)return;let s=state,p=$('content');if(p.dataset.tab===tab&&p.contains(document.activeElement)&&['INPUT','TEXTAREA'].includes(document.activeElement.tagName))return;if(tab==='Ledger'&&p.dataset.tab==='Ledger'&&p.querySelector('input')&&[...p.querySelectorAll('input')].some(x=>x.type==='checkbox'?x.checked:x.value))return;let key=JSON.stringify([tab,tab==='Shop'?[s.products,s.store_public]:tab==='Advisory'?s.advice:tab==='Tools'?s.tools:tab==='Divisions'?s.divisions:tab==='Town Hall'?[s.motions,s.votes,s.debate,s.electorate]:tab==='Tasks'?s.tasks:tab==='Files'?s.files:tab==='Research'?s.research:tab==='Memory'?s.memory:tab==='Approvals'?s.approvals:tab==='Payments'?[s.payment_drafts,s.payment_connected]:tab==='Ledger'?[s.ledger,s.reserve]:tab==='Activity'?s.logs:[]]);if(lastTabKey===key)return;lastTabKey=key;p.dataset.tab=tab;p.replaceChildren();[...$('tabs').children].forEach(b=>b.classList.toggle('active',b.textContent===tab));make(p,'h2',tab);
if(tab==='Town Hall'){make(p,'p','Every eligible resident debates and casts one independent vote. A strict majority of all eligible voters is required.');s.motions.forEach(m=>{let v=s.votes.filter(x=>x.motion===m.id),n=s.electorate.filter(x=>x.motion===m.id).length;let d=item(p,'#'+m.id+' · '+(m.kind==='division'?'Open division: ':'Hire ')+m.role+' · '+m.status,m.proposer+': '+m.reason);make(d,'p',v.filter(x=>x.agree).length+' agree · '+v.filter(x=>!x.agree).length+' disagree · '+(n-v.length)+' pending');s.debate.filter(x=>x.motion===m.id).forEach(x=>make(d,'div',x.role+': '+x.argument,'chat'));v.forEach(x=>make(d,'div',x.role+' — '+(x.agree?'AGREE':'DISAGREE')+': '+x.reason,x.agree?'vote-yes':'vote-no'))});}
if(tab==='Divisions'){make(p,'p','New divisions are established by a majority vote after every eligible resident has voted.');s.divisions.forEach(x=>item(p,x.name+' · '+x.template,x.owner_role+' · '+x.detail))}
if(tab==='Shop'){make(p,'p','The agents create products and manage drafts. Owner reviews public releases, and enables the store separately. Checkout requires an owner-verified payment link; delivery is not automatic.');let link=make(p,'a','Open public storefront');link.href='/shop';link.target='_blank';link.rel='noopener';btn(p,s.store_public?'Close public store':'Enable public store',()=>{if(s.store_public||confirm('Enable public access to reviewed products?'))post('store',{enabled:!s.store_public})});s.products.forEach(x=>{let d=item(p,x.title+' · '+money(x.price)+' · '+x.status,x.description);let details=make(d,'details');make(details,'summary','Inspect complete digital product');make(details,'pre',x.body);let dl=make(d,'a','Download product file');dl.href='/api/product/'+x.id+'/download';let l=make(d,'input');l.placeholder='Verified Stripe Payment Link (optional)';l.value=x.checkout||'';btn(d,'Approve listing',()=>{if(confirm('I have reviewed the public product. If a checkout link is set, I have verified price, seller details, refund terms and delivery.'))post('product/'+x.id,{status:'published',checkout:l.value,confirmed:true,version:x.version})});btn(d,'Unpublish',()=>post('product/'+x.id,{status:'draft'}))})}
if(tab==='Advisory'){make(p,'p','Copy a question into ChatGPT, then paste Dave’s actual response. Advice is non-binding and saved in company memory.');s.advice.forEach(x=>{let d=item(p,'#'+x.id+' · '+x.role+' · '+x.status,x.question+'\n\n'+x.context);if(x.status==='open'){btn(d,'Copy question',async()=>{try{await navigator.clipboard.writeText('Project Zero — '+x.role+' asks: '+x.question+'\nContext: '+x.context);$('msg').textContent='Question copied'}catch{ $('msg').textContent='Select and copy the question manually'}});let a=make(d,'textarea');a.placeholder='Paste Dave’s response here';btn(d,'Save response',()=>post('advice/'+x.id,{response:a.value}))}else make(d,'div',x.response,'chat')})}
if(tab==='Tools'){make(p,'p','Agents can create and run bounded text and CSV tools. Other tools require explicit owner permission and a secure connector.');s.tools.forEach(x=>item(p,x.name+' · '+x.status,x.role+' · '+x.operation+'\n'+x.detail))}
if(tab==='Tasks')s.tasks.forEach(x=>item(p,'#'+x.id+' · '+x.title+' · '+x.status,x.role+' · '+x.detail));
if(tab==='Files')s.files.forEach(x=>{let d=item(p,x.name,x.role+' · '+x.created);let a=make(d,'a','Download');a.href='/api/file/'+x.id});
if(tab==='Memory')s.memory.forEach(x=>item(p,x.role,x.body));
if(tab==='Research')s.research.forEach(x=>{let d=item(p,x.query,x.role);try{JSON.parse(x.result).forEach(src=>{make(d,'h3',src.source);if(src.error)make(d,'p',src.error);(src.hits||[]).forEach(h=>{let a=make(d,'a',h.title||'Source');if(/^https:\/\/(en\.wikipedia\.org|news\.ycombinator\.com)\//.test(h.url)){a.href=h.url;a.target='_blank';a.rel='noopener noreferrer'}make(d,'p',h.snippet||'')})})}catch{}});
if(tab==='Approvals'){make(p,'p','Approval records your decision only. No external posting, payments or purchases are connected.');s.approvals.forEach(x=>{let d=item(p,x.kind+' · '+x.status,x.role+': '+x.detail);if(x.status==='pending'){btn(d,'Approve',()=>post('approval/'+x.id,{status:'approved'}));btn(d,'Reject',()=>post('approval/'+x.id,{status:'rejected'}))}})}
if(tab==='Payments'){make(p,'p','Checkout drafts and provider reconciliation. '+(s.payment_connected?'Read-only Stripe reconciliation configured.':'Stripe reconciliation disconnected.')+' No payment links or charges are created by this version.');s.payment_drafts.forEach(x=>item(p,x.title+' · '+money(x.price)+' · '+x.status,x.role+': '+x.detail));}
if(tab==='Ledger'){make(p,'p','Verified Stripe receipts can sync automatically when connected. Manual entries are an optional owner-only fallback. No autonomous payments. Reserved funds: '+money(s.reserve));let r=make(p,'div',null,'row'),a=make(r,'input'),n=make(r,'input'),check=make(r,'input');a.type='number';a.step='.01';a.placeholder='Amount £ (negative expense)';n.placeholder='Receipt / reference';check.type='checkbox';make(r,'span','Actual cleared transaction');btn(r,'Record',()=>post('ledger',{amount:Math.round(Number(a.value)*100),note:n.value,confirmed:check.checked}));let rr=make(p,'div',null,'row'),res=make(rr,'input');res.type='number';res.step='.01';res.placeholder='Reserve £';btn(rr,'Set reserve',()=>post('reserve',{amount:Math.round(Number(res.value)*100)}));s.ledger.forEach(x=>item(p,money(x.amount),x.note+' · '+x.created));}
if(tab==='Activity')s.logs.forEach(x=>item(p,x.role+' · '+x.created,x.body));
if(tab==='Constitution')make(p,'p','£0 starting capital. No outside funding, borrowing, deception, spam or simulated revenue. First genuine revenue milestone £25. Reinvest only cleared unreserved funds. Hiring and new divisions require a Town Hall majority. Advisory replies are owner-relayed. Tools are limited to validated operations. Owner controls external permissions and emergency pause. Research is limited to public Wikipedia and Hacker News search; public listing versions require owner review; no autonomous expenditure or checkout creation. Auto turns occur every 60 seconds only while the server is awake, subject to 10 calls/minute and 300 calls/rolling 24h.');
if(p.children.length===1)make(p,'p','Nothing recorded yet.','muted')}
$('toggle').onclick=()=>post('toggle',{running:!state?.running});$('auto').onclick=()=>post('auto',{enabled:!state?.auto});$('turn').onclick=()=>post('cycle');$('left').onclick=()=>angle-=.35;$('right').onclick=()=>angle+=.35;$('zoomout').onclick=()=>zoom=Math.max(.45,zoom-.15);$('zoomin').onclick=()=>zoom=Math.min(2.3,zoom+.15);
// Original 3D geometry, projected in real time onto a canvas. No external assets.
const canvas=$('town'),ctx=canvas.getContext('2d');let W,H,scale,dt,last=0;
function project(x,y,z=0){let c=Math.cos(angle),s=Math.sin(angle);return [W/2+(x*c-y*s)*scale,H*.53+(x*s+y*c)*scale*.52-z*scale]}
function poly(points,color,stroke){ctx.beginPath();points.forEach((v,i)=>{let p=project(...v);i?ctx.lineTo(...p):ctx.moveTo(...p)});ctx.closePath();ctx.fillStyle=color;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=.8;ctx.stroke()}}
function shade(hex,k){if(!/^#[0-9a-f]{6}$/i.test(hex))return hex;return '#'+[1,3,5].map(i=>Math.round(Math.min(255,parseInt(hex.slice(i,i+2),16)*k)).toString(16).padStart(2,'0')).join('')}
function shadow(x,y,w,d,h){poly([[x+.1,y+.1,0],[x+w+.1,y+.1,0],[x+w+h*.45,y+d+h*.32,0],[x+h*.45,y+d+h*.32,0]],'rgba(35,60,40,.19)')}
// Orthographic camera: positive depth faces the viewer. Cull back-facing planes.
function faceVisible(nx,ny,nz=0,cameraAngle=angle){return nx*Math.sin(cameraAngle)+ny*Math.cos(cameraAngle)+nz*.52>1e-7}
function depthOf(points){return points.reduce((sum,p)=>sum+p[0]*Math.sin(angle)+p[1]*Math.cos(angle)+(p[2]||0)*.52,0)/points.length}
function faceNormal(points){let [a,b,c]=points,u=b.map((v,i)=>v-a[i]),v=c.map((v,i)=>v-a[i]);return [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]}
function mesh(faces){return faces.filter(f=>faceVisible(...faceNormal(f.points))).sort((a,b)=>depthOf(a.points)-depthOf(b.points)).forEach(f=>poly(f.points,f.color,f.stroke))}
function box(x,y,w,d,h,color,z=0){
 let top=[[x,y,z+h],[x+w,y,z+h],[x+w,y+d,z+h],[x,y+d,z+h]],base=top.map(p=>[p[0],p[1],z]);
 let faces=[0,1,2,3].map(i=>({points:[base[i],base[(i+1)%4],top[(i+1)%4],top[i]],color:shade(color,[.72,.59,.88,.77][i]),stroke:shade(color,.62)}));
 faces.push({points:top,color:shade(color,1.07),stroke:shade(color,.65)});mesh(faces)
}
function ground(x,y,w,d,col){poly([[x,y,0],[x+w,y,0],[x+w,y+d,0],[x,y+d,0]],col)}
function label(x,y,z,text,color='#19332d'){let [a,b]=project(x,y,z);ctx.font='600 11px system-ui';ctx.textAlign='center';let w=ctx.measureText(text).width+12;ctx.fillStyle='rgba(241,249,232,.95)';ctx.fillRect(a-w/2,b-12,w,17);ctx.fillStyle=color;ctx.fillText(text,a,b);return [a-w/2,b-12,w,17]}
function tree(x,y){shadow(x-.17,y-.17,.34,.34,.6);box(x-.025,y-.025,.05,.05,.45,'#775640');let [a,b]=project(x,y,.59),r=scale*.19;for(let [dx,dy,k,c] of [[-.10,0,.72,'#417b49'],[.10,0,.70,'#3c7143'],[0,-.12,.88,'#528e51'],[-.02,.045,.8,'#619c56']]){ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(a+dx*scale,b+dy*scale,r*k,r*k*.82,0,0,Math.PI*2);ctx.fill()}}
function lamp(x,y){box(x-.015,y-.015,.03,.03,.56,'#4c5553');box(x-.03,y-.03,.06,.06,.065,'#f4dd98',.56)}
function garden(x,y){ground(x-.7,y-.7,1.4,1.4,'#a5bb83');ground(x-.08,y-.7,.16,1.4,'#d5cbbb');ground(x-.7,y-.08,1.4,.16,'#d5cbbb');tree(x-.38,y-.38);tree(x+.38,y+.38);box(x-.42,y+.34,.3,.11,.07,'#9e7953');box(x+.15,y-.44,.33,.1,.07,'#9e7953')}

function lot(i){if(i===0)return [0,0];let j=i-1,r=1+Math.floor(j/8),a=(j%8)*Math.PI/4;return [Math.round(Math.cos(a))*r*2.1,Math.round(Math.sin(a))*r*2.1]}
function displayName(role){return names[role]||state?.divisions?.find(d=>'@division:'+d.id===role)?.name||role}
function places(){let fixed=['CEO','Finance','Research','Development','Marketing','Sales','Operations'];let agents=[...state.agents].sort((a,b)=>{let i=fixed.indexOf(a.role),j=fixed.indexOf(b.role);return (i<0?99:i)-(j<0?99:j)||a.name.localeCompare(b.name,undefined,{numeric:true})});return [...agents.map(a=>({...a,person:true})),{role:'@advice',person:false},{role:'@tools',person:false},...state.divisions.map(d=>({role:'@division:'+d.id,person:false,template:d.template}))]}
function routeTo(p,x,y,tx,ty){ // navigate via the nearest horizontal and vertical street, then the destination frontage
 let ry=Math.round((p.y-1.05)/2.1)*2.1+1.05,dy=ty+1.05,rx=Math.round((p.x-1.05)/2.1)*2.1+1.05,dx=tx+1.05;
 return [[p.x,ry],[rx,ry],[rx,dy],[dx,dy],[tx+.67,dy],[tx+.67,ty+.72]]
}
// All four facades are modelled. Decals are drawn on their own visible wall
// before roofs and trim, rather than on top of the completed building.
function wall(x,y,h,side,color,style){
 const w=1.24,d=.96,l=x-w/2,r=x+w/2,b=y-d/2,f=y+d/2;
 const walls=[
  {n:[0,-1],len:w,at:(u,z)=>[l+u,b,z]},
  {n:[1,0],len:d,at:(u,z)=>[r,b+u,z]},
  {n:[0,1],len:w,at:(u,z)=>[r-u,f,z]},
  {n:[-1,0],len:d,at:(u,z)=>[l,f-u,z]}
 ];
 let wall=walls[side];if(!faceVisible(...wall.n))return;
 const rect=(u,z,width,height,fill,edge)=>poly([wall.at(u,z),wall.at(u+width,z),wall.at(u+width,z+height),wall.at(u,z+height)],fill,edge);
 let base=shade(color,[.72,.59,.88,.77][side]);rect(0,0,wall.len,h,base,shade(color,.56));
 // Horizontal foundation and cornice stay on the plane.
 rect(0,0,wall.len,.07,shade(color,.57));rect(0,h-.055,wall.len,.055,shade(color,.94));
 const door=side===2||side===0,windowH=Math.min(.18,h-.23),z0=h>.82?.49:.21;
 const win=(u,z,ww,hh)=>{
  rect(u-.015,z-.014,ww+.03,hh+.028,'#e4dfce');
  rect(u,z,ww,hh,'#a7cecf','#456764');
  rect(u+ww*.48,z,.012,hh,'#e4dfce');
  rect(u,z+hh*.48,ww,.010,'#e4dfce');
 };
 // Repeated side/rear windows; front and back have grounded doors.
 if(door){let center=wall.len/2;rect(center-.10,.07,.20,.30,'#485953','#d1c9b5');rect(center+.057,.19,.024,.025,'#b3a685');win(.15,z0,.21,windowH);win(wall.len-.36,z0,.21,windowH);
   if(h>.82){win(.15,.23,.21,.16);win(wall.len-.36,.23,.21,.16);win(center-.10,.49,.20,.20)}
 }else{let count=3;for(let k=0;k<count;k++){let mid=wall.len*(k+.5)/count;win(mid-.087,z0,.174,windowH);if(h>.82)win(mid-.087,.22,.174,.16)}}
 if(style==='shop'&&side===2){for(let k=0;k<6;k++){let u=.02+k*.20;rect(u,h-.11,.19,.055,k%2?'#f5ebd7':'#ae614b')}}
}
function pitchedRoof(x,y,h){
 const l=x-.65,r=x+.65,b=y-.51,f=y+.51,m=y,z=h+.08,ridge=z+.28;
 // Gable and two sloping planes, consistently outward-wound.
 mesh([
 {points:[[l,b,z],[r,b,z],[r,m,ridge],[l,m,ridge]],color:'#a36f53',stroke:'#725342'},
 {points:[[l,m,ridge],[r,m,ridge],[r,f,z],[l,f,z]],color:'#84543e',stroke:'#725342'},
 {points:[[r,b,z],[r,f,z],[r,m,ridge]],color:'#bd987e',stroke:'#725342'},
 {points:[[l,f,z],[l,b,z],[l,m,ridge]],color:'#ac826d',stroke:'#725342'}
 ]);
}
function building(a,i,x,y){
 ground(x-.89,y-.82,1.78,1.64,'#c5c8b6');ground(x-.78,y-.70,1.56,1.40,'#d6d3bf');shadow(x-.62,y-.48,1.24,.96,.85);
 let c=colors[a.role]||(a.template==='shop'?'#d3a05e':'#b7a3d6'),h=i===0?.95:.52+(i%3)*.13;
 // Draw exposed wall faces only. Their details can never appear through the roof.
 for(let side=0;side<4;side++)wall(x,y,h,side,c,a.template);
 if(i===0){
   box(x-.64,y-.5,1.28,1.0,.11,'#b9674d',h);
   box(x-.3,y-.25,.6,.5,.36,'#ad5e47',h+.11);
   box(x-.08,y-.08,.16,.16,.28,'#e2d7b1',h+.47);
 }else if(i%3===1){box(x-.65,y-.51,1.3,1.02,.08,c,h);pitchedRoof(x,y,h)}
 else{box(x-.65,y-.51,1.3,1.02,.10,c,h);if(i%3===0)box(x-.27,y-.22,.54,.44,.22,'#687e89',h+.10);else box(x-.45,y-.34,.14,.18,.12,'#767a75',h+.10)}
 // Front steps and awning geometry are exterior, and only drawn from the front.
 if(faceVisible(0,1)){
   box(x-.16,y+.48,.32,.17,.035,'#9a9d91');
   if(a.template==='shop'){
     for(let k=0;k<6;k++)poly([[x-.60+k*.20,y+.49,.5],[x-.40+k*.20,y+.49,.5],[x-.40+k*.20,y+.73,.4],[x-.60+k*.20,y+.73,.4]],k%2?'#f4e9d6':'#ad5c49')
   }
 }
 let l=label(x,y,h+(i===0?.98:.45),displayName(a.role));hit.push({rect:l,role:a.role});let q=project(x,y,h*.5);hit.push({rect:[q[0]-scale*.5,q[1]-scale*.5,scale,scale],role:a.role})
}
// Camera-facing character silhouette: two independently animated legs remain
// separated even at side-on and rear camera angles, instead of overlapping cubes.
function resident(a,p,t){
 const x=p.x,y=p.y,[sx,sy]=project(x,y),u=scale,walking=p.walking;
 const stride=walking?Math.sin(t*8+p.phase):0,bob=walking?Math.abs(stride)*.018:0;
 const c=['#d27956','#4c829a','#bd9250','#866baa'][p.n%4],skin=['#e0b092','#b77f58','#ecc3a1','#946449'][p.n%4];
 const draw=(points,fill)=>{ctx.beginPath();for(let i=0;i<points.length;i++){let [px,py]=points[i];if(i)ctx.lineTo(sx+px*u,sy+py*u);else ctx.moveTo(sx+px*u,sy+py*u)}ctx.closePath();ctx.fillStyle=fill;ctx.fill()};
 ctx.fillStyle='rgba(26,51,43,.19)';ctx.beginPath();ctx.ellipse(sx,sy+u*.014,u*.115,u*.041,0,0,Math.PI*2);ctx.fill();
 // Back/front limbs have contrasting trousers and shoes.
 for(let side of [-1,1]){
   const lift=Math.max(0,side*stride)*.040,offset=side*.047,foot=offset+side*stride*.027;
   draw([[offset-.026,-.17-bob],[offset+.026,-.17-bob],[foot+.027,-.035-lift],[foot-.027,-.035-lift]],side<0?'#344754':'#536875');
   draw([[foot-.033,-.044-lift],[foot+.040,-.044-lift],[foot+.045,-.010-lift],[foot-.038,-.010-lift]],'#2b353a');
 }
 // Natural swinging arms and a slightly tapered jacket.
 for(let side of [-1,1]){
   const hand=side*.113+stride*side*.028;
   draw([[side*.075,-.31-bob],[side*.113,-.29-bob],[hand+.023,-.18-bob],[hand-.023,-.18-bob]],shade(c,.8));
   draw([[hand-.02,-.184-bob],[hand+.02,-.184-bob],[hand+.02,-.15-bob],[hand-.02,-.15-bob]],skin);
 }
 draw([[-.078,-.33-bob],[.078,-.33-bob],[.069,-.157-bob],[-.069,-.157-bob]],c);
 draw([[.037,-.33-bob],[.078,-.33-bob],[.069,-.157-bob],[.034,-.157-bob]],shade(c,.82));
 draw([[-.027,-.36-bob],[.027,-.36-bob],[.027,-.32-bob],[-.027,-.32-bob]],skin);
 draw([[-.061,-.45-bob],[.061,-.45-bob],[.057,-.349-bob],[-.057,-.349-bob]],skin);
 draw([[-.067,-.47-bob],[.067,-.47-bob],[.067,-.419-bob],[-.066,-.419-bob]],'#534a40');
 ctx.fillStyle='#26333a';ctx.fillRect(sx-u*.031,sy-u*(.396+bob),u*.012,u*.012);ctx.fillRect(sx+u*.019,sy-u*(.396+bob),u*.012,u*.012);
 let l=label(x,y,.60,a.name);hit.push({rect:l,role:a.role});hit.push({rect:[sx-u*.13,sy-u*.49,u*.26,u*.49],role:a.role})
}
function frame(now){requestAnimationFrame(frame);if(!state)return;let r=canvas.getBoundingClientRect(),dpr=Math.min(2,devicePixelRatio||1);if(canvas.width!==Math.round(r.width*dpr)||canvas.height!==Math.round(r.height*dpr)){canvas.width=Math.round(r.width*dpr);canvas.height=Math.round(r.height*dpr)}ctx.setTransform(dpr,0,0,dpr,0,0);W=r.width;H=r.height;dt=Math.min(.05,(now-last)/1000||.016);last=now;let sites=places(),extent=Math.max(4,Math.ceil((sites.length-1)/8)*2.1+1.6);scale=Math.min(W/(extent*2.7),H/(extent*1.5))*zoom;ctx.clearRect(0,0,W,H);ctx.fillStyle='#91b58d';ctx.fillRect(0,0,W,H);ground(-extent,-extent,extent*2,extent*2,'#82ad77');for(let i=-extent;i<=extent;i+=.5){ground(i,-extent,.009,extent*2,'#84b07b');ground(-extent,i,extent*2,.009,'#84b07b')}for(let k=-Math.ceil(extent/2.1);k<=Math.ceil(extent/2.1);k++){let n=k*2.1+1.05;ground(n-.34,-extent,.68,extent*2,'#c5c9bc');ground(-extent,n-.34,extent*2,.68,'#c5c9bc');ground(n-.24,-extent,.48,extent*2,'#626f70');ground(-extent,n-.24,extent*2,.48,'#626f70');for(let j=-extent;j<extent;j+=.65){ground(n-.018,j,.036,.28,'#e1e0c5');ground(j,n-.018,.28,.036,'#e1e0c5')}}ground(-.95,-.92,1.9,1.84,'#d5d6b9');for(let gx=-1;gx<=1;gx++)for(let gy=-1;gy<=1;gy++){let xx=gx*2.1+1.05,yy=gy*2.1+1.05;for(let j=-2;j<=2;j++){ground(xx-.18,yy+.29+j*.055,.36,.025,'#eee9dc');ground(xx+.29+j*.055,yy-.18,.025,.36,'#eee9dc')}}hit=[];let objects=[];let m=motion(),meeting=!!m&&state.running,eligible=new Set(state.electorate.filter(v=>v.motion===m?.id).map(v=>v.role));let coords=new Map(sites.map((a,i)=>[a.role,lot(i)]));let occupied=new Set([...coords.values()].map(q=>q.join(',')));for(let i=1;i<=(sites.length<=9?8:16);i++){let [x,y]=lot(i);if(!occupied.has([x,y].join(','))){objects.push({x,y,draw:()=>garden(x,y)})}}for(let q of [[1.38,1.38],[-1.38,1.38],[1.38,-1.38],[-1.38,-1.38]])objects.push({x:q[0],y:q[1],draw:()=>lamp(...q)});

sites.forEach((a,i)=>{let [x,y]=lot(i);objects.push({x,y,draw:()=>building(a,i,x,y)});objects.push({x:x+.82,y:y-.68,draw:()=>tree(x+.82,y-.68)});if(!a.person)return;
let p=people.get(a.role);if(!p){p={x:x+.67,y:y+.72,n:i,phase:i*1.7,dest:a.role,origin:[x,y],route:[]};people.set(a.role,p)}
let t=now/1000,gather=meeting&&eligible.has(a.role),recent=state.visits.find(v=>v.role===a.role&&Date.now()/1000-v.ts<150),destination=gather?'CEO':state.running&&recent&&coords.has(recent.destination)?recent.destination:a.role;
let [gx,gy]=coords.get(destination)||[x,y];let tx=gx+.67,ty=gy+.72;if(gather){tx=gx+Math.cos(i*2.4)*.8;ty=gy+1.05+Math.sin(i*2.4)*.33;}
if(p.dest!==destination||p.gather!==gather){p.route=routeTo(p,p.origin[0],p.origin[1],gx,gy);p.route[p.route.length-1]=[tx,ty];p.dest=destination;p.gather=gather;p.origin=[gx,gy]}
if(p.route?.length){[tx,ty]=p.route[0];if(Math.hypot(tx-p.x,ty-p.y)<.055){p.route.shift();if(p.route.length)[tx,ty]=p.route[0]}}
let dx=tx-p.x,dy=ty-p.y,dist=Math.hypot(dx,dy),step=Math.min(dist,dt*1.2);p.walking=dist>.03;if(dist>.01){p.x+=dx/dist*step;p.y+=dy/dist*step}objects.push({x:p.x,y:p.y,draw:()=>resident(a,p,t)})});objects.sort((a,b)=>project(a.x,a.y)[1]-project(b.x,b.y)[1]).forEach(o=>o.draw());let act=state.activity[0]||{},speaker=people.get(act.role);if(!meeting){let v=state.visits.filter(v=>Date.now()/1000-v.ts<150).sort((a,b)=>b.ts-a.ts)[0];if(v){speaker=people.get(v.role);if(speaker){let [sx,sy]=project(speaker.x,speaker.y,.8);ctx.font='12px system-ui';let text=v.detail.slice(0,40),w=ctx.measureText(text).width+16;ctx.fillStyle='#f6f3dd';ctx.fillRect(sx-w/2,sy-19,w,19);ctx.textAlign='center';ctx.fillStyle='#233c31';ctx.fillText(text,sx,sy-5)}}}if(meeting&&speaker&&['debate','vote'].includes(act.phase)){let v=state.debate.filter(x=>x.motion===m.id&&x.role===act.role).at(-1),vote=state.votes.find(x=>x.motion===m.id&&x.role===act.role);let msg=vote?(vote.agree?'AGREE: ':'DISAGREE: ')+vote.reason:v?.argument|| (state.busy?'Thinking about the motion…':'Awaiting next turn');let [sx,sy]=project(speaker.x,speaker.y,.8);let lines=msg.match(/.{1,36}(?:\s|$)|.{1,36}/g)?.slice(0,3)||[];ctx.font='12px system-ui';ctx.textAlign='left';let bw=Math.min(250,Math.max(90,...lines.map(x=>ctx.measureText(x).width))+18),bx=Math.max(4,Math.min(W-bw-4,sx-bw/2)),by=Math.max(4,sy-lines.length*15-18);ctx.fillStyle='#f6f3dd';ctx.fillRect(bx,by,bw,lines.length*15+12);ctx.fillStyle='#233c31';lines.forEach((l,i)=>ctx.fillText(l,bx+8,by+15+15*i))}
}
canvas.addEventListener('pointerdown',e=>{drag={x:e.clientX,angle};dragged=false;canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointermove',e=>{if(drag&&Math.abs(e.clientX-drag.x)>4){dragged=true;angle=drag.angle+(e.clientX-drag.x)/180}});canvas.addEventListener('pointerup',e=>{if(!dragged){let r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,h=hit.slice().reverse().find(a=>x>=a.rect[0]&&x<=a.rect[0]+a.rect[2]&&y>=a.rect[1]&&y<=a.rect[1]+a.rect[3]);if(h){selected=h.role;if(selected==='@advice')tab='Advisory';else if(selected==='@tools')tab='Tools';else if(selected.startsWith('@division:'))tab='Divisions';lastTabKey='';drawUI()}}drag=null});canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(.45,Math.min(2.3,zoom-e.deltaY*.001))},{passive:false});refresh();setInterval(refresh,4000);requestAnimationFrame(frame);
