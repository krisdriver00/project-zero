const $=id=>document.getElementById(id), money=n=>'£'+((n||0)/100).toFixed(2);let lastTabKey='',state=null, tab='Business',selected='CEO',angle=.65,zoom=1,people=new Map(),hit=[],drag=null,dragged=false;
const names={CEO:'Town Hall',Finance:'Bank',Research:'Research Lab',Development:'Workshop',Marketing:'Media Studio',Sales:'Market Office',Operations:'Operations Centre','@advice':"Dave's Advisory Office",'@tools':'Tool Workshop','@clinic':'Performance Clinic'},colors={CEO:'#b76d50',Finance:'#a6aeb4',Research:'#a8c9d7',Development:'#ba9d77',Marketing:'#d4a1b4',Sales:'#d6bd80',Operations:'#a4b896','@advice':'#a8b6f0','@tools':'#e2af63','@clinic':'#8bc6bb'};
function make(p,tag,txt,cls){let e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;p.append(e);return e}
function btn(p,txt,fn){let b=make(p,'button',txt);b.onclick=fn;return b}
async function post(path,data={},onSaved=null){try{let r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Zero':'1'},body:JSON.stringify(data)});let j=await r.json();$('msg').textContent=r.ok?(path==='cycle'?'Turn requested — check Activity':path==='provider-test'?j.result:'Saved'):(j.detail||'Request failed');if(r.ok&&onSaved)onSaved();await refresh()}catch(e){$('msg').textContent='Connection failed'}}
async function refresh(){try{let r=await fetch('/api/state');if(!r.ok)throw Error();state=await r.json();drawUI()}catch(e){$('msg').textContent='Server waking or unavailable'}}
function item(p,title,body){let d=make(p,'div',null,'item');make(d,'h3',title);if(body)make(d,'div',body);return d}
function motion(){return state?.motions.find(x=>x.status==='open')}
function drawUI(){let s=state;$('status').textContent=s.running?'Enabled':'Paused';$('status').className='badge '+(s.running?'online':'');$('toggle').textContent=s.running?'Pause company':'Start company';$('toggle').className=s.running?'danger':'primary';$('turn').disabled=!s.running||s.busy;$('auto').textContent='Auto: '+(s.auto?'on':'off');$('stats').replaceChildren();for(let [k,v] of [['Cleared revenue',money(s.revenue)+' / £25'],['Available funds',money(s.balance-s.reserve)],['Residents',s.agents.length],['AI calls · rolling 24h',s.daily+' / '+s.limit]]){let d=make($('stats'),'div',k,'stat');make(d,'b',v);if(k==='AI calls · rolling 24h'&&s.providers){let p=s.providers;make(d,'small','Routing: '+(p.routing||p.primary||'Gemini')+' · Groq: '+(p.groq.enabled?p.groq.daily+' / '+p.groq.limit:'off')+' · Gemini: '+p.gemini.daily+' / '+p.gemini.limit+(p.last?' · Last: '+p.last:''));if(p.openrouter?.enabled){make(d,'small','OpenRouter: '+p.openrouter.daily+' / '+p.openrouter.limit+' · '+(p.openrouter.cost_blocked?'Cost check blocked':p.openrouter.cooldown?'Cooldown '+p.openrouter.cooldown+'s':'Available for eligible tasks'));if(p.last==='OpenRouter')make(d,'small','Model: '+p.openrouter.model)}if(p.groq.enabled)make(d,'small','Groq combined model budgets · '+Number(p.groq.estimated_tokens||0).toLocaleString()+' / '+Number(p.groq.token_limit||0).toLocaleString()+' (includes estimates)');if(p.last==='Groq')make(d,'small','Model: '+p.groq.model);if(p.gemini.cooldown)make(d,'small','Gemini cooldown: '+p.gemini.cooldown+'s');if(p.groq.enabled&&p.groq.cooldown)make(d,'small','Groq cooldown: '+p.groq.cooldown+'s')}if(k==='Cleared revenue'){let p=make(d,'div',null,'progress');make(p,'i').style.width=Math.min(100,s.revenue/25)+'%'}}
let a=s.activity[0]||{};$('sceneState').textContent=s.running?(s.busy?a.role+' · '+a.phase+' · '+a.detail:s.cooldown?'Provider cooling down · '+s.cooldown+'s':(a.detail?.startsWith('Waiting for meaningful')||a.detail?.includes('budget')||a.detail?.includes('cooling down')||a.detail?.startsWith('Turn failed')||a.detail?.startsWith('No eligible AI'))?a.detail:motion()?'Town Hall meeting pending next turn':'Waiting for next turn'):'Company paused';$('selectedTitle').textContent=displayName(selected);$('selected').replaceChildren();let agent=s.agents.find(x=>x.role===selected);if(agent)make($('selected'),'p',agent.name+' · '+agent.role+(people.get(agent.role)?.indoor?' · At home':''),'muted');if(selected==='CEO'&&motion())make($('selected'),'p','Meeting: '+(motion().kind==='division'?'open ':motion().kind==='strategy'?'discuss ':'hire ')+motion().role,'chat');s.logs.filter(x=>x.role===selected).slice(0,3).forEach(x=>item($('selected'),x.created,x.body));if(!$('selected').children.length)make($('selected'),'p','No activity recorded yet.');$('live').replaceChildren();let m=motion();if(m){let all=[...s.debate.filter(x=>x.motion===m.id).map(x=>[x.role,x.argument]),...s.votes.filter(x=>x.motion===m.id).map(x=>[x.role,(x.agree?'Agreed: ':'Disagreed: ')+x.reason])];all.slice(-5).reverse().forEach(x=>item($('live'),x[0],x[1]));if(!all.length)make($('live'),'p','Meeting awaiting first debate contribution.')}else{s.logs.slice(0,3).forEach(x=>item($('live'),x.role,x.body.slice(0,420)));}
drawTab()}
const tabs=['Business','CEO Inbox','Management','Clinic','Knowledge','Public Guides','Quality','Town Hall','Divisions','Shop','Advisory','Tools','Tasks','Files','Research','Memory','Approvals','Payments','Ledger','Activity','Constitution'];
tabs.forEach(t=>btn($('tabs'),t,()=>{tab=t;lastTabKey='';drawTab()}));
function approvalCard(p,x,archived){let d=item(p,'#'+x.id+' · '+x.kind+' · '+x.status,x.role+': '+x.detail);let history=(state.approval_history||[]).filter(h=>h.approval_id===x.id);let updates=(state.approval_updates||[]).filter(u=>u.approval_id===x.id);if(updates.length){make(d,'h3','Supporting evidence');updates.forEach(u=>make(d,'p',u.role+' · '+u.created+' · '+u.body))}if(history.length){make(d,'h3','Decision history');history.forEach(h=>make(d,'p',h.created+' · '+h.previous+' → '+h.status+' · '+(h.reason||'No reason supplied')))}else if(archived)make(d,'p','Historical decision · no reason recorded');let a=make(d,'textarea');a.placeholder=archived?'Reason for reopening (optional)':'Reason for your decision (optional)';a.maxLength=2000;let options=archived?[['Return to pending','pending']]:[['Approve','approved'],['Reject','rejected'],['Keep pending','pending']];for(let [label,status] of options)btn(d,label,()=>{let reason=a.value.trim();post('approval/'+x.id,{status,reason},()=>{a.value='';p.querySelectorAll('button').forEach(b=>b.blur?.());a.blur?.()})})}
let histEntries=[],histBefore=0,histMore=true,histQuery='',histLoaded=false,histLoading=false;
async function loadHistory(reset=false){
 if(histLoading)return;histLoading=true;
 if(reset){histEntries=[];histBefore=0;histMore=true}
 try{let r=await fetch('/api/history?before='+histBefore+'&query='+encodeURIComponent(histQuery)+'&limit=50');if(!r.ok)throw Error();let j=await r.json();histEntries.push(...j.entries);histBefore=j.entries.at(-1)?.id||histBefore;histMore=j.more;histLoaded=true;lastTabKey='';if(tab==='Activity')drawTab()}catch(e){$('msg').textContent='Could not load activity history'}finally{histLoading=false}
}
function drawTab(){if(!state)return;let s=state,p=$('content');if(p.dataset.tab===tab&&p.contains(document.activeElement)&&['INPUT','TEXTAREA'].includes(document.activeElement.tagName))return;if(['CEO Inbox','Approvals','Advisory','Memory'].includes(tab)&&p.dataset.tab===tab&&[...p.querySelectorAll('textarea')].some(x=>x.value.trim()))return;if(tab==='Shop'&&p.dataset.tab===tab&&p.querySelector('.product-editor[data-dirty="1"]'))return;if(tab==='Ledger'&&p.dataset.tab==='Ledger'&&p.querySelector('input')&&[...p.querySelectorAll('input')].some(x=>x.type==='checkbox'?x.checked:x.value))return;let key=JSON.stringify([tab,tab==='Business'?[s.business,s.orders,s.order_events,s.products,s.revenue,s.balance]:tab==='CEO Inbox'?s.ceo_inbox:tab==='Quality'?s.quality:tab==='Management'?[s.focus,s.objectives,s.work_reviews,s.revenue,s.web,s.quality,s.role_waits,s.providers,s.auto,s.running,s.busy,s.daily,s.limit]:tab==='Clinic'?[s.clinic_cases,s.focus]:tab==='Knowledge'?[s.facts,s.fact_candidates]:tab==='Public Guides'?s.guides:tab==='Shop'?[s.products,s.store_public,s.auto,s.busy,s.focus?.active_products]:tab==='Advisory'?s.advice:tab==='Tools'?s.tools:tab==='Divisions'?s.divisions:tab==='Town Hall'?[s.motions,s.votes,s.debate,s.electorate,s.motion_amendments,s.motion_revisions]:tab==='Tasks'?[s.tasks,s.task_plan,s.focus]:tab==='Files'?[s.files,s.quality]:tab==='Research'?[s.research,s.research_reviews,s.web]:tab==='Memory'?[s.memory,s.approvals,s.approval_history,s.approval_updates]:tab==='Approvals'?[s.approvals,s.approval_history,s.approval_updates]:tab==='Payments'?[s.payment_drafts,s.payment_connected]:tab==='Ledger'?[s.ledger,s.reserve]:tab==='Activity'?[s.logs,s.log_total,histEntries.length,histQuery]:[]]);if(lastTabKey===key)return;lastTabKey=key;p.dataset.tab=tab;p.replaceChildren();[...$('tabs').children].forEach(b=>b.classList.toggle('active',b.textContent===tab));make(p,'h2',tab);
if(tab==='Business'){let b=s.business||{},counts=b.counts||{},orders=s.orders||[];make(p,'p','Actual customer records and payment evidence. Enquiries are not sales; confirmed gross payments are distinct from separately reconciled cleared funds.');for(let [k,v] of [['Enquiries',counts.enquiry||0],['Awaiting payment',counts['awaiting payment']||0],['Paid orders',b.paid_orders||0],['Ready for release',counts.ready||0],['Delivered',counts.delivered||0],['Verified gross orders',money(b.gross_paid)],['Cleared available balance',money(s.balance)],['Accepted QA reviews',b.accepted_reviews||0]])item(p,k,String(v));make(p,'h3','Public enquiry settings');let pub=make(p,'a','Open public shop');pub.href='/shop';pub.target='_blank';pub.rel='noopener';make(p,'p',b.order_payments?'Stripe order webhook and reconciliation configured (live validation still required).':'Live order payments disconnected. No customer can pay via the order portal until explicitly configured.');let seller=make(p,'textarea');seller.placeholder='Seller identity and contact details';seller.value=b.seller||'';let terms=make(p,'textarea');terms.placeholder='Customer terms, price/scope, delivery, privacy, cancellation and refunds';terms.value=b.terms||'';btn(p,b.intake?'Disable public enquiries':'Enable public enquiries',()=>{let enabled=!b.intake;if(enabled&&!confirm('Confirm seller information, privacy, service scope and terms are accurate. This opens public enquiries only, not payments.'))return;post('business',{enabled,seller:seller.value,terms:terms.value,confirmed:true},()=>{seller.value='';terms.value=''})});make(p,'h3','Customer orders');if(!orders.length)make(p,'p','No genuine customer enquiries yet. Publish a reviewed offer and enable the shop and intake when ready.');orders.forEach(o=>{let d=item(p,'#'+o.id+' · '+o.title+' · '+money(o.price)+' · '+o.status,'Customer brief (untrusted): '+o.brief);make(d,'p',o.note||'Awaiting action');if(o.file_id){let a=make(d,'a','Review actual deliverable');a.href='/api/file/'+o.file_id}if(o.status==='enquiry'){let link=make(d,'input');link.placeholder='Verified fixed-price Stripe Payment Link URL';let plink=make(d,'input');plink.placeholder='Payment Link ID (plink_…)';let n=make(d,'textarea');n.placeholder='Quote note or reason for declining';let q=btn(d,'Approve exact quote',()=>{if(confirm('Confirm fixed GBP price, one completed purchase limit, dedicated single-use link, correct link ID, seller terms, refund handling and fulfilment readiness.'))post('order/'+o.id,{action:'quote',payment_url:link.value,payment_link:plink.value,note:n.value,confirmed:true},()=>{n.value='';link.value='';plink.value=''})});q.disabled=!b.order_payments;btn(d,'Decline enquiry',()=>post('order/'+o.id,{action:'decline',note:n.value},()=>{n.value=''}))}if(o.status==='ready'){btn(d,'Release reviewed deliverable',()=>{if(confirm('Confirm the reviewed paid deliverable is appropriate for this customer.'))post('order/'+o.id,{action:'release',confirmed:true})})}});make(p,'h3','Payment event evidence');(s.order_events||[]).forEach(e=>item(p,e.kind+' · '+e.result,e.reference||'Unmatched or unrelated event'))}
if(tab==='CEO Inbox'){make(p,'p','Ask Alex a question or give him a business direction. He answers on the next available work turn; Town Hall votes, pauses and provider limits still apply. Owner messages do not override the constitution.');let a=make(p,'textarea');a.placeholder='Message Alex (CEO)…';a.maxLength=3000;btn(p,'Send to Alex',()=>{let body=a.value.trim();if(body){a.value='';post('ceo',{body})}});(s.ceo_inbox||[]).forEach(x=>{let d=item(p,'#'+x.id+' · '+x.source+' · '+x.status,x.body);if(x.response)make(d,'div',(x.response.startsWith('Alex’s explanation (unverified narrative):')||x.response.startsWith('System-confirmed action results:')||x.response.startsWith('System-confirmed product action results:')||x.response.startsWith('CEO response (unverified narrative;')?'':'Alex (historical report, not verified): ')+x.response,'chat');if(x.status==='pending')btn(d,'Cancel message',()=>post('ceo/'+x.id+'/cancel'))})}
if(tab==='Quality'){let qs=s.quality||[];make(p,'p',qs.filter(x=>x.status==='accepted').length+' accepted · '+qs.filter(x=>x.status==='revision required').length+' need revision · '+qs.filter(x=>x.status==='pending').length+' pending (recent reviews). Independent AI reviews check actual content, not external truth or legal compliance.');qs.forEach(x=>{let d=item(p,'Review #'+x.id+' · '+x.kind+' #'+x.artifact_id+' · '+x.status,x.author+' → '+x.reviewer+(x.parent_id?' · Revision of #'+x.parent_id:''));if(x.feedback)make(d,'p',x.feedback);if(x.kind==='file'||x.kind==='task'){let a=make(d,'a','Read actual file');a.href='/api/file/'+(x.kind==='task'?x.file_id:x.artifact_id)}else{let a=make(d,'a','Download product');a.href='/api/product/'+x.artifact_id+'/download'}})}
if(tab==='Knowledge'){make(p,'p','Checked facts take precedence over agent memory. Only the owner can edit them; verify sources before saving.');(s.facts||[]).forEach(x=>{let d=item(p,x.key+' · checked '+x.checked,x.statement);if(x.source){let a=make(d,'a','Official source');a.href=x.source;a.target='_blank';a.rel='noopener noreferrer'}});make(p,'h3','Agent-suggested facts');(s.fact_candidates||[]).forEach(x=>{let d=item(p,x.key+' · '+x.status,x.role+' · Research #'+x.research_id+' · '+x.statement);let a=make(d,'a','Check actual source');a.href=x.source;a.target='_blank';a.rel='noopener noreferrer';if(x.status==='pending'){btn(d,'Accept checked fact',()=>{if(confirm('I have checked that this exact fact is supported by the source.'))post('fact-candidate/'+x.id,{status:'accepted',confirmed:true})});btn(d,'Reject claim',()=>post('fact-candidate/'+x.id,{status:'rejected',confirmed:true}))}});let k=make(p,'input');k.placeholder='Fact key (e.g. stripe-standard-uk)';let t=make(p,'textarea');t.placeholder='Verified fact';let u=make(p,'input');u.placeholder='Official source URL';btn(p,'Save checked fact',()=>{if(confirm('I have checked this fact and source.'))post('fact',{key:k.value,statement:t.value,source:u.value,confirmed:true})})}
if(tab==='Public Guides'){make(p,'p','Original guides created by agents, independently reviewed, and published only after owner confirmation. They appear on your own /shop page; no posting to external platforms.');(s.guides||[]).forEach(x=>{let d=item(p,x.title+' · '+x.status,x.role+' · File #'+x.file_id);let detail=make(d,'details');make(detail,'summary','Read full guide');make(detail,'pre',x.body);let b=btn(d,x.status==='published'?'Unpublish':'Approve public guide',()=>{if(x.status==='published'||confirm('I have checked this exact content is accurate, original and safe for public release.'))post('guide/'+x.id,{status:x.status==='published'?'review':'published',version:x.version,confirmed:true})});b.disabled=!['published','review'].includes(x.status)})}
if(tab==='Management'&&s.focus?.enabled){let f=s.focus,d=item(p,'Commercial focus — first £25 genuine revenue','Idle residents do not consume AI calls. Alex wakes on actual commercial changes, then delegates.');make(d,'p',f.active_tasks.length+' / '+(f.lean?2:3)+' active assignments · '+f.active_products.length+' / 2 focused products · '+f.parked_tasks+' parked historical tasks · '+f.parked_reviews+' parked reviews');if(f.lean)make(d,'p','Lean pilot: Alex (CEO), Sales (commercial), Development (delivery). Other residents remain available for essential independent QA and votes.','chat');let pilot=btn(d,f.lean?'End lean pilot':'Start lean pilot',()=>{if(confirm(f.lean?'Allow Alex to assign work to all residents again?':'Limit ordinary work to Alex, Sales and Development? Existing surplus tasks will be parked.'))post('lean-pilot',{enabled:!f.lean})});pilot.disabled=s.auto||s.busy;f.roles.forEach(r=>make(d,'div',r.role+' · '+r.status+(r.tasks.length?' · tasks '+r.tasks.map(x=>'#'+x).join(', '):'')+(r.products.length?' · products '+r.products.map(x=>'#'+x).join(', '):'')+(r.reviews?' · '+r.reviews+' essential review(s)':'')));btn(d,'Request focused reassessment',()=>post('wake'))}
if(tab==='Management'){let providers=s.providers||{};let budget=item(p,'Combined rolling 24-hour AI budget',s.daily+' / '+s.limit+' requests used. Provider-specific limits, free-plan requirements and cooldowns still apply. Changing the budget never resets usage.');let label=make(budget,'label','Overall maximum (1–'+s.max_daily_budget+')');let input=make(budget,'input');input.type='number';input.min=1;input.max=s.max_daily_budget;input.step=1;input.value=s.limit;input.disabled=s.auto||s.busy;label.htmlFor=input.id='ai-budget';let save=btn(budget,'Save AI budget',()=>{let n=Number(input.value);if(!Number.isInteger(n)||n<1||n>s.max_daily_budget){$('msg').textContent='Enter a whole number within the permitted range';return}save.disabled=true;post('ai-budget',{limit:n})});save.disabled=s.auto||s.busy;make(budget,'p',s.auto?'Turn Auto off to change the budget.':'Gemini has a local 220-call ceiling; actual free-provider quotas may be lower.','muted');make(p,'h3','AI provider routing');make(p,'p','Test a provider directly from this server using only a fixed harmless prompt. Turn Auto off first. Tests count towards normal quotas and respect cooldowns; they do not run a resident or use company/customer data.');for(let name of ['Gemini','Groq','OpenRouter']){let info=providers[name.toLowerCase()]||{},diag=providers.diagnostics?.[name]||{};let card=item(p,name,info.cooldown?'Cooling down: '+info.cooldown+'s':info.cost_blocked?'Cost check blocked':'Connection status: ready to test if quota permits');if(diag.last_error)make(card,'p',diag.last_error,'muted');if(diag.last_test)make(card,'p','Last test: '+diag.last_test);let b=btn(card,'Test '+name,()=>{b.disabled=true;post('provider-test',{provider:name})});b.disabled=s.auto||!s.running||s.busy||Boolean(info.cooldown)||Boolean(info.cost_blocked)||(name!=='Gemini'&&!info.enabled)}make(p,'h3','Groq model allowances');make(p,'p','Separate conservative rolling 24h model budgets. Existing usage remains assigned to GPT-OSS 120B; all models share the overall company call cap; each model is limited to one request per rolling minute. Auto attempts a turn every 20 seconds when eligible.');(providers.groq?.models||[]).forEach(m=>{let d=item(p,m.model,m.daily+' / '+m.limit+' requests · '+Number(m.tokens).toLocaleString()+' / '+Number(m.token_limit).toLocaleString()+' tokens · '+(m.cooldown?'Cooling down '+m.cooldown+'s':m.minute_busy?'Waiting for model minute window':m.eligible?'Available if full turn fits':'Quota reached')+' · '+m.successes+' / '+m.attempts+' valid replies');let b=btn(d,'Test this model',()=>{b.disabled=true;post('provider-test',{provider:'Groq',model:m.model})});b.disabled=s.auto||!s.running||s.busy||!providers.groq.enabled||Boolean(providers.groq.cooldown)||!m.eligible});make(p,'h3','OpenRouter model selection');make(p,'p','Explicit free models only. Shared quota and account cooldowns still apply. Model statistics include connection tests; they measure valid replies, not factual accuracy.');if(providers.openrouter?.next_model)make(p,'p','Preferred eligible model: '+providers.openrouter.next_model);(providers.openrouter?.models||[]).forEach(m=>item(p,m.model,m.successes+' / '+m.attempts+' valid replies · '+(m.cooldown?'Cooling down '+m.cooldown+'s':'Eligible subject to shared limits')));make(p,'p','Task preferences and recorded successful structured responses. This measures response reliability, not correctness or profit.');(providers.reliability||[]).forEach(r=>item(p,r.provider+' · '+r.task,r.successes+' / '+r.attempts+' responses successful'));if(s.focus?.enabled){let history=make(p,'details');make(history,'summary','Historical performance and legacy objectives');p=history}let waits=s.role_waits||[];make(p,'p','Outcome-based scheduling: agents with no commercial state change back off instead of producing repetitive reports.');btn(p,'Reassess all roles',()=>post('wake'));waits.forEach(x=>item(p,x.role+' · '+(x.until_ts>Date.now()/1000?'waiting until '+new Date(x.until_ts*1000).toLocaleString():'ready to retry'),x.reason));let objectives=s.objectives||[];make(p,'p','First genuine revenue milestone: '+money(s.revenue)+' / £25. Saved artifacts and permission requests are not sales.');let stalled=objectives.filter(x=>x.streak>=2).length;make(p,'p',objectives.length+' role objectives · '+stalled+' requiring a change of approach');objectives.forEach(x=>{let d=item(p,x.role+' · '+x.status,x.title);make(d,'p','Evidence standard: '+x.acceptance);if(x.connector_blocker)make(d,'p',x.connector_blocker,'chat');if(x.next_step)make(d,'p','Next step: '+x.next_step);if(x.evidence_id){make(d,'p','Evidence: '+x.evidence_kind+' #'+x.evidence_id+(x.evidence_status?' · '+x.evidence_status:''));if(x.evidence_kind==='file'){let a=make(d,'a','Inspect saved file');a.href='/api/file/'+x.evidence_id}}make(d,'p',x.progress_turns+' / '+x.turns+' turns with recorded activity · '+x.streak+' consecutive without');make(d,'p',(x.quality_accepted||0)+' QA accepted · '+(x.quality_rejected||0)+' revisions required · '+(x.quality_pending||0)+' pending');make(d,'p','Outcome streak: '+(s.outcome_streaks?.[x.role]||0)+' turns without a commercial state change');make(d,'p',x.last_result)});make(p,'h3','Management reviews');(s.work_reviews||[]).forEach(x=>item(p,x.role+' · '+x.created,x.body));}
if(tab==='Town Hall'){make(p,'p','Every eligible resident first assesses the proposal independently, then considers other assessments and casts one vote. A strict majority of all eligible voters is required.');s.motions.forEach(m=>{let v=s.votes.filter(x=>x.motion===m.id),n=s.electorate.filter(x=>x.motion===m.id).length;let d=item(p,'#'+m.id+' · '+(m.kind==='division'?'Open division: ':m.kind==='strategy'?'Strategy: ':'Hire ')+m.role+' · '+m.status,m.proposer+': '+m.reason);make(d,'p',v.filter(x=>x.agree).length+' agree · '+v.filter(x=>!x.agree).length+' disagree · '+(n-v.length)+' pending');s.debate.filter(x=>x.motion===m.id).forEach(x=>make(d,'div',x.role+': '+x.argument,'chat'));(s.motion_amendments||[]).filter(x=>x.motion===m.id).forEach(x=>make(d,'p',x.role+' proposed amendment: '+x.proposal));let revision=(s.motion_revisions||[]).find(x=>x.motion===m.id);if(revision)make(d,'p','Ballot amendment: '+(revision.proposal||'None selected'));v.forEach(x=>make(d,'div',x.role+' — '+(x.agree?'AGREE':'DISAGREE')+': '+x.reason,x.agree?'vote-yes':'vote-no'))});}
if(tab==='Divisions'){make(p,'p','New divisions are established by a majority vote after every eligible resident has voted.');s.divisions.forEach(x=>item(p,x.name+' · '+x.template,x.owner_role+' · '+x.detail))}
if(tab==='Shop'){make(p,'p','The CEO assigns resident responsibility for products; the responsible resident maintains the draft. Owner reviews public releases, and enables the store separately. Public enquiries and reviewed orders are managed in Business. Payment links are only offered after owner quote approval and connector configuration.');let link=make(p,'a','Open public storefront');link.href='/shop';link.target='_blank';link.rel='noopener';btn(p,s.store_public?'Close public store':'Enable public store',()=>{if(s.store_public||confirm('Enable public access to reviewed products?'))post('store',{enabled:!s.store_public})});s.products.forEach(x=>{let d=item(p,'#'+x.id+' · '+x.title+' · '+money(x.price)+' · '+x.status,x.description);make(d,'p','Responsible resident: '+x.role+' · Content author: '+(x.content_author||x.role)+' · Revision '+(x.revision||0),'muted');if(x.assignment_note)make(d,'p','CEO assignment: '+x.assignment_note,'chat');let details=make(d,'details');make(details,'summary','Inspect complete digital product');make(details,'pre',x.body);
let edit=make(d,'details',null,'product-editor');make(edit,'summary','Edit actual product as owner');
make(edit,'p','Saving changed content returns the product to draft, clears its checkout link and requires a fresh independent review. The resident owner stays the same. Turn Auto off before saving.','muted');
function field(label,tag,value,max){let l=make(edit,'label',label);let f=make(l,tag);f.value=value;if(max)f.maxLength=max;f.style.display='block';f.style.width='min(100%,720px)';f.addEventListener('input',()=>edit.dataset.dirty='1');return f}
let title=field('Title','input',x.title,120),description=field('Public description','textarea',x.description,6000),body=field('Complete product content','textarea',x.body,16000),price=field('Price in pence','input',x.price);price.type='number';price.min=100;price.max=100000;price.step=1;
let save=btn(edit,'Save revised draft',()=>{if(state.auto||state.busy){$('msg').textContent='Turn Auto off and wait for the current turn to finish.';return}if(!title.value.trim()||!description.value.trim()||!body.value.trim()||!Number.isInteger(Number(price.value))||Number(price.value)<100||Number(price.value)>100000){$('msg').textContent='Complete all fields and enter a valid price in pence.';return}if(confirm('Save these changes to the actual product? It will require new independent QA before publication.'))post('product/'+x.id+'/edit',{title:title.value,description:description.value,body:body.value,price_pence:Number(price.value),version:x.version,confirmed:true},()=>{edit.dataset.dirty='0';lastTabKey='';if(document.activeElement)document.activeElement.blur()})});
btn(edit,'Discard edits',()=>{edit.dataset.dirty='0';lastTabKey='';if(document.activeElement)document.activeElement.blur();drawTab()});
let dl=make(d,'a','Download product file');dl.href='/api/product/'+x.id+'/download';let l=make(d,'input');l.placeholder='Verified Stripe Payment Link (optional)';l.value=x.checkout||'';let approveBtn=btn(d,'Approve listing',()=>{if(confirm('I have reviewed the public product. If a checkout link is set, I have verified price, seller details, refund terms and delivery.'))post('product/'+x.id,{status:'published',checkout:l.value,confirmed:true,version:x.version})});approveBtn.disabled=!x.qa_accepted||!!s.focus?.active_products?.find(y=>y.id===x.id&&y.needs_edit);make(d,'p',s.focus?.active_products?.find(y=>y.id===x.id&&y.needs_edit)?'Current correction outstanding — edit and review before release':x.qa_accepted?'Independent QA accepted':'Independent QA required for this version');btn(d,'Unpublish',()=>post('product/'+x.id,{status:'draft'}))})}
if(tab==='Clinic'){if(s.focus?.enabled)make(p,'p','Commercial Focus supersedes old clinic cycles. Residents pause after three unchanged assignment turns or an explicit blocker. View current status in Management.','chat');let cases=s.clinic_cases||[];make(p,'p','Automatic performance recovery uses recorded outcomes and action failures, not agent claims. No additional AI calls, resident hires or external permissions.');let active=cases.filter(x=>x.status==='trial'||x.status==='blocked');make(p,'h3',active.length+' active recovery cases');btn(p,'Reassess all roles',()=>post('wake'));if(!cases.length)make(p,'p','No referrals yet. The clinic automatically evaluates residents after three ordinary turns without a material outcome.');for(let x of cases){let d=item(p,'#'+x.id+' · '+x.role+' · '+x.status,x.diagnosis);make(d,'p',x.plan);make(d,'small',x.tries+' / 2 corrective turns · '+x.result);if(x.status==='blocked')make(d,'p','Ordinary work waits for relevant changes or owner reassessment. Urgent work and independent QA remain eligible.','muted')}}
if(tab==='Advisory'){make(p,'p','Copy a question into ChatGPT, then paste Dave’s actual response. Advice is non-binding and saved in company memory.');s.advice.forEach(x=>{let d=item(p,'#'+x.id+' · '+x.role+' · '+x.status,x.question+'\n\n'+x.context);if(x.status==='open'){btn(d,'Copy question',async()=>{try{await navigator.clipboard.writeText('Project Zero — '+x.role+' asks: '+x.question+'\nContext: '+x.context);$('msg').textContent='Question copied'}catch{ $('msg').textContent='Select and copy the question manually'}});let a=make(d,'textarea');a.placeholder='Paste Dave’s response here';btn(d,'Save response',()=>post('advice/'+x.id,{response:a.value}))}else make(d,'div',x.response,'chat')})}
if(tab==='Tools'){make(p,'p','Agents can create and run bounded text and CSV tools. Other tools require explicit owner permission and a secure connector.');s.tools.forEach(x=>item(p,x.name+' · '+x.status,x.role+' · '+x.operation+'\n'+x.detail))}
if(tab==='Tasks')s.tasks.forEach(x=>{let focused=s.focus?.enabled&&(s.focus.active_tasks||[]).some(t=>t.id===x.id);let d=item(p,'#'+x.id+' · '+x.title+' · '+x.status+(s.focus?.enabled&&['open','awaiting review'].includes(x.status)?focused?' · active assignment':(s.orders||[]).some(o=>o.task_id===x.id)?' · customer order':' · parked historical task':''),x.role+' · '+x.detail);let plan=(s.task_plan||[]).find(y=>y.task_id===x.id);if(plan)make(d,'p','Priority '+plan.priority+' · Due '+new Date(plan.due_ts*1000).toLocaleDateString()+(plan.depends_on?' · Depends on #'+plan.depends_on:''));});
if(tab==='Files')s.files.forEach(x=>{let d=item(p,x.name,x.role+' · '+x.created);let a=make(d,'a','Download');a.href='/api/file/'+x.id;let q=(s.quality||[]).find(q=>(q.kind==='file'&&q.artifact_id===x.id)||(q.kind==='order'&&q.file_id===x.id));make(d,'p',q?'Quality: '+q.status:'Not yet reviewed');if(!q)btn(d,'Request quality review',()=>post('quality/file/'+x.id));if(q?.feedback)make(d,'p',q.feedback)});
if(tab==='Memory'){let archived=(s.approvals||[]).filter(x=>x.status==='approved'||x.status==='rejected');make(p,'h3','Owner decision archive');make(p,'p',archived.length+' resolved request(s). Decisions and reasons remain saved; returning a request to pending does not undo external actions.');if(!archived.length)make(p,'p','No resolved requests yet.');archived.forEach(x=>approvalCard(p,x,true));make(p,'h3','Shared memory');s.memory.forEach(x=>item(p,x.role,x.body));}
if(tab==='Research'){let w=s.web||{};make(p,'p',w.connected?'Public web search connected · '+w.daily+' / '+w.daily_limit+' requests (24h) · '+w.monthly+' / '+w.monthly_limit+' (30 days)'+(w.cooldown?' · Provider cooling down':''):'Web research not connected. Agents can request a free search account in Approvals.');make(p,'p','Sources are unverified excerpts until reviewed. Older Wikipedia and Hacker News results are retained.');s.research.forEach(x=>{let d=item(p,'#'+x.id+' · '+x.query,x.role+' · '+x.created);try{JSON.parse(x.result).forEach(src=>{make(d,'h3',src.source);if(src.error)make(d,'p',src.error);(src.hits||[]).forEach(h=>{let a=make(d,'a',h.title||'Source');try{let u=new URL(h.url);if(['https:','http:'].includes(u.protocol)&&!u.username&&!u.password){a.href=u.href;a.target='_blank';a.rel='noopener noreferrer'}}catch{}make(d,'p',h.snippet||'')})})}catch{make(d,'p','Legacy source data could not be decoded.')} (s.research_reviews||[]).filter(r=>r.research_id===x.id).forEach(r=>make(d,'div',r.role+' · '+r.verdict+': '+r.reason,'chat'))})}
if(tab==='Approvals'){let pending=(s.approvals||[]).filter(x=>x.status==='pending');make(p,'p',pending.length+' pending request(s). Approve or reject to clear a request from this inbox; the decision and your reason remain in Memory and are sent to Alex.');if(!pending.length)make(p,'p','All caught up — no outstanding approvals.');pending.forEach(x=>approvalCard(p,x,false));btn(p,'View decision archive',()=>{tab='Memory';lastTabKey='';drawTab()})}
if(tab==='Payments'){make(p,'p','Checkout drafts and provider reconciliation. '+(s.payment_connected?'Read-only Stripe reconciliation configured.':'Stripe reconciliation disconnected.')+' No payment links or charges are created by this version.');s.payment_drafts.forEach(x=>item(p,x.title+' · '+money(x.price)+' · '+x.status,x.role+': '+x.detail));}
if(tab==='Ledger'){make(p,'p','Verified Stripe receipts can sync automatically when connected. Manual entries are an optional owner-only fallback. No autonomous payments. Reserved funds: '+money(s.reserve));let r=make(p,'div',null,'row'),a=make(r,'input'),n=make(r,'input'),check=make(r,'input');a.type='number';a.step='.01';a.placeholder='Amount £ (negative expense)';n.placeholder='Receipt / reference';check.type='checkbox';make(r,'span','Actual cleared transaction');btn(r,'Record',()=>post('ledger',{amount:Math.round(Number(a.value)*100),note:n.value,confirmed:check.checked}));let rr=make(p,'div',null,'row'),res=make(rr,'input');res.type='number';res.step='.01';res.placeholder='Reserve £';btn(rr,'Set reserve',()=>post('reserve',{amount:Math.round(Number(res.value)*100)}));s.ledger.forEach(x=>item(p,money(x.amount),x.note+' · '+x.created));}
if(tab==='Activity'){make(p,'p',(s.log_total||0)+' saved log entries. Live view is the latest 30; browse older records below.');let controls=make(p,'div',null,'row'),search=make(controls,'input');search.placeholder='Search all activity';search.value=histQuery;btn(controls,'Search',()=>{histQuery=search.value;loadHistory(true)});btn(controls,'Newest / refresh',()=>{histQuery='';loadHistory(true)});if(!histLoaded)btn(controls,'Browse full history',()=>loadHistory(true));let records=histLoaded?histEntries:s.logs;records.forEach(x=>item(p,'#'+x.id+' · '+x.role+' · '+x.created,x.body));if(histLoaded&&histMore)btn(p,'Load 50 older entries',()=>loadHistory());if(histLoaded&&!histMore)make(p,'p','End of matching history.')}
if(tab==='Constitution')make(p,'p','£0 starting capital. No outside funding, borrowing, deception, spam or simulated revenue. First genuine revenue milestone £25. Reinvest only cleared unreserved funds. Hiring and new divisions require a Town Hall majority. Advisory replies are owner-relayed. Tools are limited to validated operations. Owner controls external permissions and emergency pause. Public web search and page excerpts require an owner-configured free connector; an independent research quota applies; public listing versions require independent quality review plus owner review; no autonomous expenditure or checkout creation. Auto turns occur every 60 seconds only while the server is awake, subject to 10 total calls/minute and 300 total calls/rolling 24h; Groq is capped at 80 calls and 180,000 tokens daily per confirmed model and OpenRouter at 40 when explicitly enabled, each 1 per minute. Intelligent routing uses task categories and observed response reliability; no paid models, no customer or owner-message context sent to OpenRouter.');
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
function tree(x,y){box(x-.025,y-.025,.05,.05,.45,'#775640');let [a,b]=project(x,y,.59),r=scale*.19;for(let [dx,dy,k,c] of [[-.10,0,.72,'#417b49'],[.10,0,.70,'#3c7143'],[0,-.12,.88,'#528e51'],[-.02,.045,.8,'#619c56']]){ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(a+dx*scale,b+dy*scale,r*k,r*k*.82,0,0,Math.PI*2);ctx.fill()}}
function lamp(x,y){box(x-.015,y-.015,.03,.03,.56,'#4c5553');box(x-.03,y-.03,.06,.06,.065,'#f4dd98',.56)}
function garden(x,y){tree(x-.38,y-.38);tree(x+.38,y+.38);box(x-.42,y+.34,.3,.11,.07,'#9e7953');box(x+.15,y-.44,.33,.1,.07,'#9e7953')}

// A civic centre, high street, two residential streets, and room for southward growth.
const villageLots={
 0:[0,0],1:[2.1,0],
 2:[-2.1,0],3:[-2.31,-2.73],4:[0,-2.73],5:[2.31,-2.52],
 6:[3.99,.21],7:[0,2.52],8:[-2.31,2.52],9:[2.31,2.73],
 10:[-4.62,1.68],11:[4.62,2.94],12:[-4.62,-4.83],13:[-2.52,-4.83],
 14:[0,4.83],15:[2.31,5.04],16:[4.62,5.25],17:[6.72,2.94],
 18:[6.72,5.25],19:[-6.72,2.1],20:[-6.72,4.41],
 21:[-4.62,4.2],22:[-2.52,4.83],23:[-.42,-5.25],24:[1.68,-4.83],
 25:[3.78,-4.62],26:[6.09,-3.78],27:[6.09,-1.68],
 28:[-6.72,-4.83],29:[-6.72,-2.52],30:[-4.62,-2.52]
};
function lot(i){let q=villageLots[i];if(!q){let n=i-31;q=[-6.72+(n%7)*2.31,7.56+Math.floor(n/7)*2.52]}return q.map(v=>Math.round(v/GRID)*GRID)}
function displayName(role){if(role.startsWith('@home:'))return (state?.agents?.find(a=>a.role===role.slice(6))?.name||role.slice(6))+"'s cottage";return names[role]||state?.divisions?.find(d=>'@division:'+d.id===role)?.name||role}
function places(){let fixed=['CEO','Finance','Research','Development','Marketing','Sales','Operations'];let agents=[...state.agents].sort((a,b)=>{let i=fixed.indexOf(a.role),j=fixed.indexOf(b.role);return (i<0?99:i)-(j<0?99:j)||a.name.localeCompare(b.name,undefined,{numeric:true})});return [...agents.map(a=>({...a,person:true})),{role:'@advice',person:false},{role:'@tools',person:false},{role:'@clinic',person:false,template:'clinic'},...state.divisions.map(d=>({role:'@division:'+d.id,person:false,template:d.template})),...agents.map(a=>({role:'@home:'+a.role,person:false,template:'home',owner:a.role}))]}
function curvedRoad(points,width,color,dashes=false){ctx.beginPath();points.forEach((p,i)=>{let q=project(p[0],p[1],0);i?ctx.lineTo(...q):ctx.moveTo(...q)});ctx.strokeStyle=color;ctx.lineWidth=scale*width;ctx.lineCap='round';ctx.lineJoin='round';ctx.setLineDash(dashes?[scale*.18,scale*.22]:[]);ctx.stroke();ctx.setLineDash([])}
// Village lanes follow the frontage of buildings, not concentric motorways.
function villageStreets(coords){
 let main=[
 [[-5.65,-1.4],[-4.3,-1.4],[-3.25,-1.38],[-1.6,-1.28],[.5,-1.35],[2.4,-1.28],[3.5,-1.15],[4.95,-.95]],
 [[-3.5,-1.4],[-3.55,.45],[-3.45,1.40],[-2.35,1.45],[-.7,1.40],[1.3,1.48],[3.15,1.5],[4.95,1.35]],
 [[4.95,-.95],[4.95,.1],[4.95,1.35],[4.1,1.8],[3.7,2.12]],
 ];
 let lanes=[
 [[-5.55,-3.73],[-4.65,-3.75],[-3.6,-3.79],[-2.45,-3.78],[-1.0,-3.92],[.6,-3.9],[2.2,-3.73],[3.8,-3.62],[4.75,-3.35],[4.95,-2.25],[4.95,-.95]],
 [[-3.55,-3.78],[-3.45,-2.6],[-3.5,-1.40]],
 [[-3.45,1.40],[-3.6,2.7],[-3.55,4.0],[-3.6,5.65],[-2.52,5.82],[-1.35,5.82]],
 [[-3.55,4.0],[-4.1,5.13],[-5.45,5.13]],
 [[4.75,-3.35],[5.1,-2.85],[6.98,-2.65],[7.05,-.8],[5.9,-.65],[4.95,-.95]]
 ];
 // Extend a lane only where an occupied growth lot exists.
 for(let [role,xy] of coords){let i=slots.get(role);if(i>=10&&i<=20||i>=28){
   let [x,y]=xy,verts=main.concat(lanes).flat(),near=verts.reduce((a,b)=>Math.hypot(b[0]-x,b[1]-y)<Math.hypot(a[0]-x,a[1]-y)?b:a,verts[0]);
   if(y>=3.5)lanes.push([[x,y+.98],[x,y+1.10],[x>0?3.6:-3.55,y+1.10],[x>0?3.6:-3.55,1.5]]);
   else if(i>=28&&i<=30)lanes.push([[x,y+.95],[-5.55,y+.95],[-5.55,-1.4]]);
   else lanes.push([[x,y+.95],[near[0],y+.95],near]);
 }}
 return {main,lanes}
}
function townRoads(coords){
 let {main,lanes}=villageStreets(coords);
 for(let r of main)curvedRoad(r,.66,'#dad5c5');for(let r of lanes)curvedRoad(r,.48,'#d9cfb8');
 for(let r of main)curvedRoad(r,.48,'#697776');for(let r of lanes)curvedRoad(r,.32,'#87908b');
 for(let r of main)curvedRoad(r,.014,'#e4dfce',true);
}
// Pedestrians navigate an orthogonal grid. At 0.21 units the grid aligns
// exactly with streets (2.1 units apart) and allows room for two walkers.
const GRID=.21, GAP=.22, slots=new Map();let planningState=null,planningSecond=-1,cachedPlans=new Map();
const gridPoint=(x,y)=>[Math.round(x/GRID),Math.round(y/GRID)];
const worldPoint=(x,y)=>[x*GRID,y*GRID];
const gkey=(x,y)=>x+','+y;
function stableCoords(sites){
 if(!slots.has('CEO'))slots.set('CEO',0);if(!slots.has('@plaza'))slots.set('@plaza',1);
 for(const a of sites)if(!slots.has(a.role)&&a.template!=='home'){let i=2,used=new Set(slots.values());while(used.has(i))i++;slots.set(a.role,i)}
 for(const a of sites)if(!slots.has(a.role)&&a.template==='home'){let i=21,used=new Set(slots.values());while(used.has(i))i++;slots.set(a.role,i)}
 return new Map(sites.map(a=>[a.role,lot(slots.get(a.role))]));
}
function walkable(gx,gy,coords,extra=[]){
 let [x,y]=worldPoint(gx,gy);
 for(let [bx,by] of coords.values()){
  if(Math.abs(x-bx)<.78&&Math.abs(y-by)<.65)return false;
  if(Math.hypot(x-bx-.82,y-by+.68)<.27)return false;
 }
 return !extra.some(p=>Math.hypot(x-p.x,y-p.y)<GAP);
}
function nearestFree(x,y,coords,reserved=new Set(),exclude=[]){
 let [gx,gy]=gridPoint(x,y);
 for(let r=0;r<18;r++){
  let candidates=[];
  for(let dx=-r;dx<=r;dx++)for(let dy=-r;dy<=r;dy++){
   if(Math.max(Math.abs(dx),Math.abs(dy))!==r)continue;
   let a=gx+dx,b=gy+dy,k=gkey(a,b);
   if(!reserved.has(k)&&walkable(a,b,coords,exclude))candidates.push([a,b]);
  }
  if(candidates.length){
   candidates.sort((a,b)=>Math.hypot(a[0]-gx,a[1]-gy)-Math.hypot(b[0]-gx,b[1]-gy));
   return candidates[0]
  }
 }
 return null;
}
function pathTo(p,goal,coords,extra=[]){
 // A* with a Manhattan heuristic; static obstacles plus temporary blocked cells.
 const start=nearestFree(p.x,p.y,coords,new Set(),extra);if(!goal||!start)return [];
 const sk=gkey(...start),gk=gkey(...goal);
 if(sk===gk)return [worldPoint(...goal)];
 const open=[{pos:start,k:sk,g:0,f:0}],cost=new Map([[sk,0]]),prev=new Map(),closed=new Set();
 const margin=18,minX=Math.min(start[0],goal[0])-margin,maxX=Math.max(start[0],goal[0])+margin,minY=Math.min(start[1],goal[1])-margin,maxY=Math.max(start[1],goal[1])+margin;
 for(let count=0;open.length&&count<14000;count++){
  let j=0;for(let i=1;i<open.length;i++)if(open[i].f<open[j].f)j=i;
  const q=open.splice(j,1)[0];if(closed.has(q.k))continue;closed.add(q.k);
  if(q.k===gk){let path=[],k=gk;while(k!==sk){path.push(worldPoint(...k.split(',').map(Number)));k=prev.get(k);if(k==null)return []}path.reverse();return [worldPoint(...start),...path]}
  for(let [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]){
   let x=q.pos[0]+dx,y=q.pos[1]+dy,k=gkey(x,y);if(x<minX||x>maxX||y<minY||y>maxY||closed.has(k)||!walkable(x,y,coords,k===gk?[]:extra))continue;
   let g=q.g+1;if(g>=(cost.get(k)??Infinity))continue;
   cost.set(k,g);prev.set(k,q.k);open.push({pos:[x,y],k,g,f:g+Math.abs(x-goal[0])+Math.abs(y-goal[1])});
  }
 }
 return [];
}
function reserveGoal(x,y,coords,reserved){
 let q=nearestFree(x,y,coords,reserved);if(q){reserved.add(gkey(...q)); // one grid square of minimum separation
 for(let [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]])reserved.add(gkey(q[0]+dx,q[1]+dy));}
 return q;
}
function makePlans(sites,coords,meeting,eligible,now){
 const agents=sites.filter(a=>a.person),plans=new Map(),reserved=new Set();
 const plan=(role,dest,x,y,key,reason='')=>{let q=reserveGoal(x,y,coords,reserved);if(q)plans.set(role,{destination:dest,q,key:key+':'+gkey(...q),reason})};
 if(meeting){
  let n=0;let slots=[[1.26,-.84],[2.1,-.84],[2.94,-.84],[1.26,0],[2.94,0],[1.26,.84],[2.1,.84],[2.94,.84]];
  // Stable, nearest-office assignments reduce opposing routes through the square.
  for(let a of agents.filter(a=>eligible.has(a.role))){
   let [x,y]=coords.get(a.role);let j=slots.reduce((best,q,i)=>Math.hypot(q[0]-x,q[1]-y)<Math.hypot(slots[best][0]-x,slots[best][1]-y)?i:best,0);
   let q=slots.length?slots.splice(j,1)[0]:[1.26+(n%5)*.42,-.84+Math.floor(n/5)*.42];
   plan(a.role,'CEO',q[0],q[1],'meeting:'+motion()?.id);n++;
  }
 }else if(state.running){
  let visits=state.visits.filter(v=>Date.now()/1000-v.ts<100).sort((a,b)=>b.ts-a.ts);
  for(let v of visits){
   if(plans.has(v.role)||!coords.has(v.destination)||!coords.has(v.role))continue;
   let [x,y]=coords.get(v.destination),target=agents.find(a=>a.role===v.destination);
   let key='visit:'+v.role+':'+v.ts;
   if(target&&target.role!==v.role&&!plans.has(target.role)){
    // Both participants intentionally approach the same frontage, not the same coordinate.
    plan(target.role,target.role,x-.21,y+.84,key+':listen','Meeting '+v.role);
    plan(v.role,target.role,x+.21,y+.84,key+':speak',v.detail);
   }else if(!target){plan(v.role,v.destination,x+.21,y+.84,key,v.detail)}
  }
 }
 for(let a of agents){
  if(plans.has(a.role))continue;
  let [x,y]=coords.get(a.role),p=people.get(a.role),activity=state.activity?.[0],active=state.running&&activity?.role===a.role&&state.busy;
  // Idle residents can take a small walk to the pavement or neighbouring open space.
  // This is decorative, not a claim that work occurred.
  let slot=state.running?Math.floor((now/1000+(p?.n||0)*7)/45)%4:0;
  if(!active&&slot===3&&coords.has('@home:'+a.role)){let [hx,hy]=coords.get('@home:'+a.role);plan(a.role,'@home:'+a.role,hx,hy+.84,'home:'+slot,'At home');continue}
  let offsets=[[0,.84],[-.84,.84],[-.84,0],[.84,.84]],o=active?offsets[0]:offsets[slot];
  plan(a.role,a.role,x+o[0],y+o[1],active?'working':'idle:'+slot);
 }
 return plans;
}
function movePerson(a,p,plan,coords,now){
 if(!plan)return;
 if(p.plan!==plan.key){p.plan=plan.key;p.indoor=false;p.dest=plan.destination;p.goal=plan.q;p.route=pathTo(p,p.goal,coords);p.stuck=0;p.arrived=false;}
 if(!p.route.length){p.walking=false;p.arrived=Math.hypot(p.x-plan.q[0]*GRID,p.y-plan.q[1]*GRID)<.08;p.indoor=p.arrived&&plan.destination.startsWith('@home:');if(!p.arrived&&(!p.retry||now-p.retry>1800)){p.retry=now;p.route=pathTo(p,p.goal,coords,[...people.entries()].filter(([role])=>role!==a.role).map(([,o])=>o))}return}
 let [tx,ty]=p.route[0],dx=tx-p.x,dy=ty-p.y,d=Math.hypot(dx,dy);
 if(d<.025){p.x=tx;p.y=ty;p.route.shift();p.walking=false;return}
 let step=Math.min(d,dt*1.05),nx=p.x+dx/d*step,ny=p.y+dy/d*step;
 let blockers=[...people.entries()].filter(([role,o])=>role!==a.role&&coords.has(role)&&Math.hypot(nx-o.x,ny-o.y)<GAP).map(([,o])=>o);
 if(blockers.length){
  p.walking=false;p.stuck=(p.stuck||0)+dt;
  if(p.stuck>1.1&&(!p.retry||now-p.retry>1200)){p.retry=now;p.stuck=0;
   let occupied=[...people.entries()].filter(([role])=>role!==a.role).map(([,o])=>o);
   let route=pathTo(p,p.goal,coords,occupied);if(route.length)p.route=route;
  }
  return;
 }
 // Never cross a building footprint; waypoints themselves were checked by A*.
 if([...coords.values()].some(([x,y])=>Math.abs(nx-x)<.70&&Math.abs(ny-y)<.57)){p.walking=false;p.route=pathTo(p,p.goal,coords);return}
 p.x=nx;p.y=ny;p.walking=true;p.stuck=0;
}
// All four facades are modelled. Decals are drawn on their own visible wall
// before roofs and trim, rather than on top of the completed building.
function wall(x,y,h,side,color,style,occupant){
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
  rect(u,z,ww,hh,style==='home'?'#e9be79':'#a7cecf','#456764');
  if(style==='home'){rect(u+.015,z,ww*.17,hh,'#9e655e');rect(u+ww*.82,z,ww*.15,hh,'#9e655e');if(occupant){rect(u+ww*.37,z+.012,ww*.27,hh*.40,'#536c83');rect(u+ww*.40,z+hh*.40,ww*.20,hh*.22,'#e4b28a');rect(u+ww*.38,z+hh*.59,ww*.25,hh*.10,'#5c4940')}}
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

 let home=a.template==='home',occupant=home&&people.get(a.owner)?.indoor;let c=home?['#d4b795','#c6c58d','#c5a6a0','#a9c3b2'][i%4]:colors[a.role]||(a.template==='shop'?'#d3a05e':'#b7a3d6'),h=i===0?.95:home?.58:.52+(i%3)*.13;
 // Draw exposed wall faces only. Their details can never appear through the roof.
 for(let side=0;side<4;side++)wall(x,y,h,side,c,a.template,occupant);
 if(i===0){
   box(x-.64,y-.5,1.28,1.0,.11,'#b9674d',h);
   box(x-.3,y-.25,.6,.5,.36,'#ad5e47',h+.11);
   box(x-.08,y-.08,.16,.16,.28,'#e2d7b1',h+.47);
 }else if(home){box(x-.65,y-.51,1.3,1.02,.08,c,h);pitchedRoof(x,y,h);box(x+.38,y-.20,.16,.16,.45,'#97735d',h+.08);box(x-.44,y+.50,.28,.09,.055,'#c17a68');box(x+.15,y+.50,.28,.09,.055,'#c17a68')}else if(i%3===1){box(x-.65,y-.51,1.3,1.02,.08,c,h);pitchedRoof(x,y,h)}
 else{box(x-.65,y-.51,1.3,1.02,.10,c,h);if(i%3===0)box(x-.27,y-.22,.54,.44,.22,'#687e89',h+.10);else box(x-.45,y-.34,.14,.18,.12,'#767a75',h+.10)}
 // Front steps and awning geometry are exterior, and only drawn from the front.
 if(faceVisible(0,1)){
   box(x-.16,y+.48,.32,.17,.035,'#9a9d91');
   if(a.template==='shop'){
     for(let k=0;k<6;k++)poly([[x-.60+k*.20,y+.49,.5],[x-.40+k*.20,y+.49,.5],[x-.40+k*.20,y+.73,.4],[x-.60+k*.20,y+.73,.4]],k%2?'#f4e9d6':'#ad5c49')
   }
 }
 let l=label(x,y,h+(i===0?.98:.45),displayName(a.role)+(occupant?' · home':''));hit.push({rect:l,role:a.role});let q=project(x,y,h*.5);hit.push({rect:[q[0]-scale*.5,q[1]-scale*.5,scale,scale],role:a.role})
}
// Camera-facing character silhouette: two independently animated legs remain
// separated even at side-on and rear camera angles, instead of overlapping cubes.
function resident(a,p,t){
 const x=p.x,y=p.y,[sx,sy]=project(x,y),u=scale,walking=p.walking;
 const stride=walking?Math.sin(t*8+p.phase):0,bob=walking?Math.abs(stride)*.018:0;
 const c=['#d27956','#4c829a','#bd9250','#866baa'][p.n%4],skin=['#e0b092','#b77f58','#ecc3a1','#946449'][p.n%4];
 const draw=(points,fill)=>{ctx.beginPath();for(let i=0;i<points.length;i++){let [px,py]=points[i];if(i)ctx.lineTo(sx+px*u,sy+py*u);else ctx.moveTo(sx+px*u,sy+py*u)}ctx.closePath();ctx.fillStyle=fill;ctx.fill()};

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
 ctx.globalAlpha=1;let l=label(x,y,.60,a.name);hit.push({rect:l,role:a.role});hit.push({rect:[sx-u*.13,sy-u*.49,u*.26,u*.49],role:a.role})
}
function frame(now){requestAnimationFrame(frame);if(!state)return;let r=canvas.getBoundingClientRect(),dpr=Math.min(2,devicePixelRatio||1);if(canvas.width!==Math.round(r.width*dpr)||canvas.height!==Math.round(r.height*dpr)){canvas.width=Math.round(r.width*dpr);canvas.height=Math.round(r.height*dpr)}ctx.setTransform(dpr,0,0,dpr,0,0);W=r.width;H=r.height;dt=Math.min(.05,(now-last)/1000||.016);last=now;let sites=places(),coords=stableCoords(sites),extent=Math.max(4,...[...coords.values()].map(([x,y])=>Math.max(Math.abs(x),Math.abs(y))+1.6));scale=Math.min(W/(extent*2.7),H/(extent*1.5))*zoom;ctx.clearRect(0,0,W,H);ctx.fillStyle='#9fc596';ctx.fillRect(0,0,W,H);ground(-extent,-extent,extent*2,extent*2,'#90b982');townRoads(coords);ground(-.95,-.92,1.9,1.84,'#d5d6b9');hit=[];let objects=[];let m=motion(),meeting=!!m&&state.running,eligible=new Set(state.electorate.filter(v=>v.motion===m?.id).map(v=>v.role));let occupied=new Set([...coords.values()].map(q=>q.join(',')));ground(1.20,-.91,1.80,1.82,'#d9d4bf');ground(1.28,-.83,1.64,1.66,'#c9d0c1');for(let k=1.34;k<2.98;k+=.21){ground(k,-.83,.013,1.66,'#b9c1b3')}for(let k=-.81;k<.83;k+=.21){ground(1.28,k,1.64,.013,'#b9c1b3')}for(let i of [10,11,14,15]){let [x,y]=lot(i);if(!occupied.has([x,y].join(','))){ground(x-.79,y-.70,1.58,1.4,'#91b77f');ground(x-.10,y-.6,.20,1.2,'#c9bc9e');objects.push({x,y,draw:()=>garden(x,y)})}}for(let q of [[1.38,1.38],[-1.38,1.38],[1.38,-1.38],[-1.38,-1.38]])objects.push({x:q[0],y:q[1],draw:()=>lamp(...q)});

// All surfaces and shadows first: later paving can no longer paint over legs.
sites.forEach((a,i)=>{
 let [x,y]=coords.get(a.role);
 ground(x-.89,y-.82,1.78,1.64,a.template==='home'?'#729867':'#c5c8b6');ground(x-.78,y-.70,1.56,1.40,a.template==='home'?'#a9c48d':'#d6d3bf');ground(x-.12,y+.48,.24,.38,'#ddd4bd');shadow(x-.62,y-.48,1.24,.96,.85);shadow(x+.65,y-.85,.34,.34,.6);
 objects.push({x,y,draw:()=>building(a,i,x,y)});objects.push({x:x+.82,y:y-.68,draw:()=>tree(x+.82,y-.68)});
 if(!a.person)return;
 if(!people.has(a.role)){let q=nearestFree(x,y+.84,coords);let [px,py]=q?worldPoint(...q):[x,y+.84];people.set(a.role,{x:px,y:py,n:i,phase:i*1.7,dest:a.role,route:[],walking:false})}
});
if(planningState!==state||planningSecond!==Math.floor(now/1000)){planningState=state;planningSecond=Math.floor(now/1000);cachedPlans=makePlans(sites,coords,meeting,eligible,now)}
let plans=cachedPlans,activePeople=[];
for(let a of sites.filter(a=>a.person)){
 let p=people.get(a.role);
 if(state.running)movePerson(a,p,plans.get(a.role),coords,now);else p.walking=false;
 if(p.indoor)continue;
 let [sx,sy]=project(p.x,p.y);
 ctx.fillStyle='rgba(26,51,43,.18)';ctx.beginPath();ctx.ellipse(sx,sy+scale*.014,scale*.115,scale*.041,0,0,Math.PI*2);ctx.fill();
 objects.push({x:p.x,y:p.y,draw:()=>resident(a,p,now/1000)});
 activePeople.push({a,p})
}
objects.sort((a,b)=>project(a.x,a.y)[1]-project(b.x,b.y)[1]).forEach(o=>o.draw());

 if(meeting){label(2.1,-.78,.08,'Town Hall plaza')} 
let act=state.activity[0]||{},speaker=people.get(act.role);if(!meeting){let v=state.visits.filter(v=>Date.now()/1000-v.ts<150).sort((a,b)=>b.ts-a.ts)[0];if(v){speaker=people.get(v.role);if(speaker&&((people.has(v.destination)&&Math.hypot(speaker.x-people.get(v.destination).x,speaker.y-people.get(v.destination).y)<.85&&speaker.arrived&&people.get(v.destination).arrived)||(!people.has(v.destination)&&speaker.arrived))){let [sx,sy]=project(speaker.x,speaker.y,.8);ctx.font='12px system-ui';let text=v.detail.slice(0,40),w=ctx.measureText(text).width+16;ctx.fillStyle='#f6f3dd';ctx.fillRect(sx-w/2,sy-19,w,19);ctx.textAlign='center';ctx.fillStyle='#233c31';ctx.fillText(text,sx,sy-5)}}}if(meeting&&speaker&&speaker.arrived&&['debate','vote'].includes(act.phase)){let v=state.debate.filter(x=>x.motion===m.id&&x.role===act.role).at(-1),vote=state.votes.find(x=>x.motion===m.id&&x.role===act.role);let msg=vote?(vote.agree?'AGREE: ':'DISAGREE: ')+vote.reason:v?.argument|| (state.busy?'Thinking about the motion…':'Awaiting next turn');let [sx,sy]=project(speaker.x,speaker.y,.8);let lines=msg.match(/.{1,36}(?:\s|$)|.{1,36}/g)?.slice(0,3)||[];ctx.font='12px system-ui';ctx.textAlign='left';let bw=Math.min(250,Math.max(90,...lines.map(x=>ctx.measureText(x).width))+18),bx=Math.max(4,Math.min(W-bw-4,sx-bw/2)),by=Math.max(4,sy-lines.length*15-18);ctx.fillStyle='#f6f3dd';ctx.fillRect(bx,by,bw,lines.length*15+12);ctx.fillStyle='#233c31';lines.forEach((l,i)=>ctx.fillText(l,bx+8,by+15+15*i))}
}
canvas.addEventListener('pointerdown',e=>{drag={x:e.clientX,angle};dragged=false;canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointermove',e=>{if(drag&&Math.abs(e.clientX-drag.x)>4){dragged=true;angle=drag.angle+(e.clientX-drag.x)/180}});canvas.addEventListener('pointerup',e=>{if(!dragged){let r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,h=hit.slice().reverse().find(a=>x>=a.rect[0]&&x<=a.rect[0]+a.rect[2]&&y>=a.rect[1]&&y<=a.rect[1]+a.rect[3]);if(h){selected=h.role.startsWith('@home:')?h.role.slice(6):h.role;if(selected==='CEO')tab='CEO Inbox';else if(selected==='@advice')tab='Advisory';else if(selected==='@tools')tab='Tools';else if(selected==='@clinic')tab='Clinic';else if(selected.startsWith('@division:'))tab='Divisions';lastTabKey='';drawUI()}}drag=null});canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(.45,Math.min(2.3,zoom-e.deltaY*.001))},{passive:false});refresh();setInterval(refresh,4000);requestAnimationFrame(frame);
