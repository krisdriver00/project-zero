import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
tmp=tempfile.TemporaryDirectory()
os.environ['ZERO_TEST_DB']=tmp.name+'/test.db'
os.environ['OWNER_TOKEN']='test-only'
os.environ['AI_KEY']='mock'
os.environ['AI_MODEL']='mock-model'
import app as z

class TestZero(unittest.TestCase):
 def setUp(self):
  if os.path.exists(z.TEST_DB): os.remove(z.TEST_DB)
  self.client=TestClient(z.app);self.client.__enter__()
  self.h={'Authorization':'Basic YWRtaW46dGVzdC1vbmx5','X-Zero':'1'}
  # Legacy contract tests exercise the previous scheduler explicitly; focused tests enable the new mode.
  with z.db(True) as c:z.setval(c,'focus_mode','0');z.setval(c,'lean_mode','0')
 def tearDown(self): self.client.__exit__(None,None,None)
 def get(self): return self.client.get('/api/state',headers=self.h).json()
 def post(self,path,**data): return self.client.post('/api/'+path,json=data,headers=self.h)
 def test_postgres_percent_placeholders(self):
  self.assertEqual(z.postgres_sql("SELECT * FROM t WHERE role=? AND result NOT LIKE '%error%'"),"SELECT * FROM t WHERE role=%s AND result NOT LIKE '%%error%%'")
  self.assertEqual(z.postgres_sql("SELECT * FROM t WHERE role=? AND result NOT LIKE ?"),"SELECT * FROM t WHERE role=%s AND result NOT LIKE %s")
  with z.db(True) as c:
   c.execute("INSERT INTO zero_research(role,query,result) VALUES(?,?,?)",('CEO','valid','[{"hits":[{"snippet":"error handling"}]}]'))
   c.execute("INSERT INTO zero_research(role,query,result) VALUES(?,?,?)",('CEO','failed','[{"error":"unavailable"}]'))
   snapshot=z.outcome_snapshot(c,'CEO')
   self.assertEqual(len(snapshot[-1]),1)
 def test_full_activity_history_and_migration(self):
  with z.db(True) as c:
   for n in range(125):z.log(c,'Research','old evidence '+str(n))
   z.setval(c,'v10','0');z.setval(c,'auto','1')
  z.init()
  self.assertFalse(self.get()['auto'])
  self.assertEqual(len(self.get()['logs']),30)
  r=self.client.get('/api/history',headers=self.h).json()
  ids=[x['id'] for x in r['entries']]
  self.assertTrue(r['more'])
  while r['more']:
   r=self.client.get('/api/history',params={'before':ids[-1]},headers=self.h).json();ids.extend(x['id'] for x in r['entries'])
  self.assertEqual(len(ids),len(set(ids)));self.assertGreaterEqual(len(ids),125)
  result=self.client.get('/api/history',params={'query':'old evidence 0'},headers=self.h).json()
  self.assertEqual(result['entries'][0]['body'],'old evidence 0')
  self.assertEqual(self.client.get('/api/history').status_code,401)
 def test_checked_knowledge_and_qa(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   fid=z.save_file(c,'Finance','fee.txt','Standard UK Stripe card fees are 1.4% + 20p.')
   reviewer=z.one(c,"SELECT reviewer FROM zero_qa WHERE kind='file' AND artifact_id=?",(fid,))
  with patch.object(z,'ask',side_effect=AssertionError('Known contradiction should be deterministic')):
   self.assertTrue(z.qa_step(reviewer))
  self.assertEqual(next(x for x in self.get()['quality'] if x['artifact_id']==fid)['status'],'revision required')
  self.assertEqual(self.post('fact',key='new-fact',statement='Checked by owner',source='https://stripe.com/gb/pricing',confirmed=True).status_code,200)
  self.assertEqual(self.post('fact',key='bad-fact',statement='bad',source='http://localhost',confirmed=True).status_code,400)
 def test_scheduler_wait_and_wake(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   for r in z.ROLES:
    for i in range(3):z.outcome_wait(c,r,False)
   self.assertIsNone(z.select_ready(c))
  with patch.object(z,'ask',side_effect=AssertionError('Should not use AI when everyone waiting')):
   z.tick()
  self.assertIn('Waiting for meaningful',self.get()['activity'][0]['detail'])
  self.post('ceo',body='Please reassess')
  with z.db() as c:self.assertTrue(z.work_ready(c,'CEO'))
  self.post('wake')
  self.assertEqual(self.get()['role_waits'],[])
 def test_approval_supplement_does_not_open_duplicate(self):
  with z.db(True) as c:
   z.perform(c,'CEO',{'kind':'approval','title':'Payment','detail':'Original'})
   a=z.one(c,'SELECT id FROM zero_approvals')
   update={'kind':'approval_update','approval_id':a,'detail':'Official pricing source: https://stripe.com/gb/pricing'}
   self.assertTrue(z.extension_action(c,'Finance',update))
   self.assertFalse(z.extension_action(c,'Finance',update))
  self.assertEqual(len(self.get()['approvals']),1)
  self.assertEqual(len(self.get()['approval_updates']),1)
 def test_owner_reviewed_public_guide(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   fid=z.save_file(c,'Marketing','public-guide.txt','Original practical guide: revise each sentence for clarity, preserving meaning.')
   reviewer=z.one(c,"SELECT reviewer FROM zero_qa WHERE artifact_id=?",(fid,))
   self.assertFalse(z.extension_action(c,'Marketing',{'kind':'guide','file_id':fid,'title':'Writing guide'}))
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Usable original guide'}):z.qa_step(reviewer)
  with z.db(True) as c:self.assertTrue(z.extension_action(c,'Marketing',{'kind':'guide','file_id':fid,'title':'Writing guide'}))
  g=self.get()['guides'][0]
  self.post('store',enabled=True)
  self.assertNotIn('Original practical guide',self.client.get('/shop').text)
  self.assertEqual(self.post('guide/'+str(g['id']),status='published',version='wrong',confirmed=True).status_code,409)
  self.assertEqual(self.post('guide/'+str(g['id']),status='published',version=g['version'],confirmed=True).status_code,200)
  self.assertIn('Original practical guide',self.client.get('/shop').text)
  self.post('store',enabled=False)
  self.assertNotIn('Original practical guide',self.client.get('/shop').text)
 def test_independent_debate_and_task_dependencies(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.propose_strategy(c,'CEO','First sale','Choose channel','strategy')
  with patch.object(z,'ask',return_value={'argument':'Independent risk A'}) as ai:z.town_step()
  with patch.object(z,'ask',return_value={'argument':'Independent risk B'}) as ai:
   z.town_step();self.assertNotIn('Independent risk A',ai.call_args.args[0])
  with z.db(True) as c:
   z.perform(c,'CEO',{'kind':'task','title':'First','detail':'First','assignee':'Sales'})
   first=z.one(c,"SELECT id FROM zero_tasks WHERE title='First'")
   z.perform(c,'CEO',{'kind':'task','title':'Second','detail':'Second','assignee':'Sales','priority':1,'due_days':2,'depends_on':first})
   second=z.one(c,"SELECT id FROM zero_tasks WHERE title='Second'")
   fid=z.save_file(c,'Sales','sample.txt','Sample content')
   z.perform(c,'Sales',{'kind':'complete','task_id':second,'file_id':fid})
   self.assertEqual(z.one(c,'SELECT status FROM zero_tasks WHERE id=?',(second,)),'open')
 def test_bad_file_does_not_count_as_outcome(self):
  with z.db(True) as c:
   before=z.outcome_snapshot(c,'CEO');z.save_file(c,'CEO','another-report.txt','Another readiness document.')
   self.assertEqual(before,z.outcome_snapshot(c,'CEO'))
 def test_amendment_ballot_and_followup(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.propose_strategy(c,'CEO','First sale','Research permitted channels','strategy')
  with patch.object(z,'ask',side_effect=[{'argument':'Risk review','amendment':'Measure enquiries first'}]+[{'argument':'Alternative'}]*6):
   for _ in range(7):z.town_step()
  with patch.object(z,'ask',return_value={'selected_role':'CEO'}):z.town_step()
  with patch.object(z,'ask',return_value={'agree':True,'reason':'Measurable'}) as ai:
   for _ in range(7):z.town_step()
   self.assertIn('Measure enquiries first',ai.call_args.args[0])
  s=self.get()
  self.assertEqual(s['motions'][0]['status'],'passed')
  self.assertIn('Measure enquiries first',s['tasks'][0]['detail'])
  self.assertEqual(s['task_plan'][0]['priority'],1)
 def test_fact_candidate_source_validation_and_owner_review(self):
  with z.db(True) as c:
   rid=z.one(c,"INSERT INTO zero_research(role,query,result) VALUES('Research','fees',?) RETURNING id",(z.json.dumps([{'source':'Tavily search','hits':[{'url':'https://stripe.com/gb/pricing','snippet':'Official pricing excerpt'}]}]),))
   a={'kind':'fact_candidate','title':'fee-source','detail':'Verified only after owner review','research_id':rid,'source':'https://example.com/'}
   self.assertFalse(z.extension_action(c,'Research',a))
   a['source']='https://stripe.com/gb/pricing';self.assertTrue(z.extension_action(c,'Research',a))
  s=self.get();candidate=s['fact_candidates'][0]
  self.assertNotIn('fee-source',[f['key'] for f in s['facts']])
  self.assertEqual(self.post('fact-candidate/'+str(candidate['id']),status='accepted',confirmed=True).status_code,200)
  self.assertIn('fee-source',[f['key'] for f in self.get()['facts']])
 def test_auth_and_initial(self):
  self.assertEqual(self.client.get('/api/state').status_code,401)
  s=self.get(); self.assertEqual((s['balance'],s['revenue'],len(s['agents'])),(0,0,7));self.assertFalse(s['running'])
  self.assertEqual(self.client.get('/',headers=self.h).status_code,200)
  self.assertEqual(self.client.get('/town.js',headers=self.h).status_code,200)
 def test_ledger(self):
  self.assertEqual(self.post('ledger',amount=-5,note='expense',confirmed=True).status_code,400)
  self.assertEqual(self.post('ledger',amount=500,note='receipt',confirmed=False).status_code,400)
  self.assertEqual(self.post('ledger',amount=500,note='receipt',confirmed=True).status_code,200)
  self.post('reserve',amount=300)
  self.assertEqual(self.post('ledger',amount=-201,note='expense',confirmed=True).status_code,400)
  self.assertEqual(self.post('ledger',amount=-200,note='expense',confirmed=True).status_code,200)
  self.assertEqual(self.get()['balance'],300)
 def test_debate_and_votes(self):
  self.post('toggle',running=True)
  with z.db(True) as c: z.propose(c,'CEO','Designer','Create original visuals')
  with patch.object(z,'ask',return_value={'argument':'Useful if free'}):
   for i in range(7): self.assertTrue(z.town_step())
  self.assertEqual(len(self.get()['debate']),7);self.assertEqual(len(self.get()['votes']),0)
  with patch.object(z,'ask',return_value={'agree':True,'reason':'Enough capacity'}):
   for i in range(6): z.town_step()
   self.assertEqual(len(self.get()['agents']),7)
   z.town_step()
  s=self.get();self.assertEqual(len(s['agents']),8);self.assertEqual(s['motions'][0]['status'],'passed')
  z.init();self.assertEqual(len(self.get()['agents']),8)
 def test_rejected_and_malformed(self):
  self.post('toggle',running=True)
  with z.db(True) as c: z.propose(c,'CEO','Tester','Check quality')
  with patch.object(z,'ask',return_value={'argument':'Discuss'}):
   for i in range(7): z.town_step()
  with patch.object(z,'ask',return_value={'agree':'yes','reason':'bad'}):
   with self.assertRaises(ValueError): z.town_step()
  self.assertEqual(len(self.get()['votes']),0)
  with patch.object(z,'ask',side_effect=[{'agree':i<3,'reason':'Vote'} for i in range(7)]):
   for i in range(7): z.town_step()
  self.assertEqual(self.get()['motions'][0]['status'],'rejected')
 def test_tasks_files_approvals(self):
  self.post('toggle',running=True)
  with patch.object(z,'ask',return_value={'summary':'Drafted','memory':'Actual draft','actions':[{'kind':'task','title':'Make guide','detail':'Draft it'},{'kind':'file','title':'guide.md','detail':'# Guide'}]}):
   z.work_step()
  s=self.get(); f=s['files'][0]; t=s['tasks'][0];self.assertEqual(self.client.get('/api/file/'+str(f['id']),headers=self.h).text,'# Guide')
  with z.db(True) as c:
   z.perform(c,f['role'],{'kind':'complete','task_id':t['id'],'file_id':f['id']})
   z.perform(c,f['role'],{'kind':'approval','title':'Payment setup','detail':'Request owner configuration'})
  s=self.get();self.assertEqual(s['tasks'][0]['status'],'awaiting review')
  review=next(q for q in s['quality'] if q['kind']=='task')
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Mock review accepted actual file'}): z.qa_step(review['reviewer'])
  self.assertEqual(self.get()['tasks'][0]['status'],'done')
  self.post('approval/'+str(s['approvals'][0]['id']),status='approved');self.assertEqual(self.get()['approvals'][0]['status'],'approved')
 def test_quota(self):
  self.post('toggle',running=True)
  for i in range(z.MINUTE):z.reserve_call(100000)
  with self.assertRaises(z.Stop): z.reserve_call(100001)
  self.post('toggle',running=False)
  with self.assertRaises(z.Stop): z.reserve_call(100100)
 def test_payment_reconciliation(self):
  base={'id':'txn_1','status':'available','currency':'gbp','type':'charge','net':470}
  with z.db(True) as c:
   z.import_receipts(c,[base,base,dict(base,id='txn_2',status='pending'),dict(base,id='txn_3',type='payout'),dict(base,id='txn_4',currency='usd')])
  self.assertEqual(self.get()['balance'],470)
  with z.db(True) as c: z.import_receipts(c,[dict(base,id='txn_5',type='refund',net=-470)])
  self.assertEqual(self.get()['balance'],0)
 def test_account_and_spending_requests(self):
  with z.db(True) as c:
   z.perform(c,'CEO',{'kind':'account_request','title':'Stripe','detail':'Dedicated payments account'})
   z.perform(c,'CEO',{'kind':'spend_request','title':'Domain','detail':'Cost','price_pence':100})
  self.assertEqual(len(self.get()['approvals']),1)
 def test_division_vote_and_product_privacy(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   self.assertTrue(z.propose_division(c,'CEO','Digital Shop','Sell useful templates','shop'))
   self.assertFalse(z.extension_action(c,'Sales',{'kind':'product','title':'Blocked','detail':'x','body':'private','price_pence':500,'division_id':1}))
  with patch.object(z,'ask',return_value={'argument':'Useful'}):
   for _ in range(7): z.town_step()
  with patch.object(z,'ask',return_value={'agree':True,'reason':'Free and useful'}):
   for _ in range(7): z.town_step()
  s=self.get(); self.assertEqual(len(s['agents']),7); self.assertEqual(s['motions'][0]['kind'],'division');did=s['divisions'][0]['id']
  with z.db(True) as c:
   self.assertTrue(z.extension_action(c,'Sales',{'kind':'product','title':'<script>alert(1)</script>','detail':'Original public copy','body':'secret paid file: Step one, prepare a useful document. Step two, follow this original sample and inspect the finished output.','price_pence':500,'division_id':did}))
  p=self.get()['products'][0];pid=p['id'];self.assertEqual(self.client.get('/api/product/'+str(pid)+'/download').status_code,401)
  self.post('store',enabled=True);self.assertNotIn('Original public copy',self.client.get('/shop').text)
  self.assertEqual(self.post('product/'+str(pid),status='published',version='bad').status_code,409)
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version'],checkout='https://evil.example').status_code,400)
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,409)
  qa=next(q for q in self.get()['quality'] if q['kind']=='product')
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Reviewed actual sample content'}):z.qa_step(qa['reviewer'])
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,200)
  page=self.client.get('/shop').text;self.assertIn('Original public copy',page);self.assertNotIn('<script>alert',page);self.assertNotIn('secret paid file',page)
  with z.db(True) as c:z.extension_action(c,'Sales',{'kind':'reprice','product_id':pid,'price_pence':600})
  self.assertNotIn('Original public copy',self.client.get('/shop').text)
 def test_owner_product_revision_and_ownership(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   self.assertTrue(z.perform(c,'Sales',{'kind':'service_offer','title':'Edit offer','detail':'Old public copy','body':'Original usable service specification with clear deliverables and steps for the customer to understand before placing an order.','price_pence':500}))
  product=self.get()['products'][0];pid=product['id'];path='product/'+str(pid)
  qa=self.get()['quality'][0]
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Reviewed original content'}):self.assertTrue(z.qa_step(qa['reviewer']))
  self.post('store',enabled=True)
  self.assertEqual(self.post(path,status='published',version=product['version'],checkout='https://buy.stripe.com/test_link',confirmed=True).status_code,200)
  self.assertIn('Old public copy',self.client.get('/shop').text)
  with z.db(True) as c:
   self.assertFalse(z.perform(c,'CEO',{'kind':'edit_product','product_id':pid,'title':'Wrong owner','detail':'x','body':'y'}))
   self.assertIn('belongs to Sales',z.setting(c,'product_feedback:CEO'))
  data=dict(title=product['title'],description='Revised public copy',body='Revised original service specification with clear steps and a plain language explanation of how the service works.',price_pence=500,confirmed=True,version=product['version'])
  self.assertEqual(self.client.post('/api/'+path+'/edit',json=data).status_code,401)
  self.assertEqual(self.post(path+'/edit',**dict(data,version='stale')).status_code,409)
  self.assertEqual(self.post(path+'/edit',**dict(data,confirmed=False)).status_code,400)
  self.assertEqual(self.post(path+'/edit',**dict(data,description=product['description'],body=product['body'])).json(),{'ok':True,'unchanged':True})
  self.assertEqual(self.get()['products'][0]['status'],'published')
  result=self.post(path+'/edit',**data)
  self.assertEqual(result.status_code,200,result.text)
  after=self.get()['products'][0]
  self.assertEqual((after['role'],after['status'],after['checkout'],after['revision']),('Sales','draft','',1))
  self.assertEqual(after['description'],'Revised public copy')
  self.assertFalse(after['qa_accepted'])
  self.assertNotIn('Old public copy',self.client.get('/shop').text)
  self.assertNotIn('Revised public copy',self.client.get('/shop').text)
  self.assertEqual(self.post(path,status='published',version=after['version']).status_code,409)
  qa2=next(x for x in self.get()['quality'] if x['id']==result.json()['qa_id'])
  self.assertNotEqual(qa2['reviewer'],qa2['author'])
  self.assertEqual(qa2['status'],'pending')
  # Reverting to formerly accepted text must still create an independent revision.
  self.assertEqual(self.post(path+'/edit',**dict(data,version=after['version'],description=product['description'],body=product['body'])).status_code,200)
  final=self.get()['products'][0]
  self.assertNotEqual(final['version'],product['version'])
  self.assertFalse(final['qa_accepted'])
  self.assertEqual(final['revision'],2)
  with z.db(True) as c:
   before=z.concrete_snapshot(c,'Sales');outcome=z.outcome_snapshot(c,'Sales')
   self.assertTrue(z.perform(c,'Sales',{'kind':'edit_product','product_id':pid,'title':final['title'],'detail':'New genuine content','body':final['body']}))
   self.assertNotEqual(before,z.concrete_snapshot(c,'Sales'))
   self.assertNotEqual(outcome,z.outcome_snapshot(c,'Sales'))
   self.assertIn('Saved actual shop product #',z.setting(c,'product_feedback:Sales'))
  self.assertEqual(self.get()['products'][0]['revision'],3)
 def test_ceo_product_delegation_preserves_qa_and_changes_responsibility(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   self.assertTrue(z.perform(c,'CEO',{'kind':'service_offer','title':'Delegated offer','detail':'Actual public copy','body':'Complete usable service description with actual deliverables, times, original examples and steps for the customer to understand.','price_pence':500}))
  old=self.get()['products'][0];pid=old['id'];qa=self.get()['quality'][0];target=qa['reviewer']
  assignment={'kind':'assign_product','product_id':pid,'assignee':target,'detail':'Remove internal fees from the public listing and maintain the existing product.'}
  with z.db(True) as c:
   self.assertFalse(z.perform(c,'Sales',assignment))
   self.assertFalse(z.perform(c,'CEO',dict(assignment,assignee='Nonexistent')))
   self.assertTrue(z.perform(c,'CEO',assignment))
   self.assertFalse(z.perform(c,'CEO',assignment))
  current=self.get()['products'][0]
  self.assertEqual((current['role'],current['content_author'],current['version'],current['revision']),(target,'CEO',old['version'],old['revision']))
  self.assertIn('Remove internal fees',current['assignment_note'])
  newqa=self.get()['quality'][0]
  self.assertEqual(newqa['id'],qa['id'])
  self.assertNotIn(newqa['reviewer'],(target,'CEO'))
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Reviewed complete service'}):
   self.assertTrue(z.qa_step(newqa['reviewer']))
  self.assertTrue(self.get()['products'][0]['qa_accepted'])
  path='product/'+str(pid)
  self.assertEqual(self.post(path,status='published',version=current['version'],checkout='https://buy.stripe.com/test_link',confirmed=True).status_code,200)
  # Further assignment does not unpublish or change the version of an accepted listing.
  other=next(r for r in z.ROLES if r not in (target,'CEO'))
  with z.db(True) as c:
   self.assertTrue(z.perform(c,'CEO',dict(assignment,assignee=other)))
   self.assertFalse(z.perform(c,'CEO',{'kind':'edit_product','product_id':pid,'title':'Changed','detail':'Changed','body':'Changed'}))
   self.assertFalse(z.perform(c,target,{'kind':'edit_product','product_id':pid,'title':'Changed','detail':'Changed','body':'Changed'}))
  current=self.get()['products'][0]
  self.assertEqual((current['status'],current['checkout'],current['version']),('published','https://buy.stripe.com/test_link',old['version']))
  self.assertTrue(current['qa_accepted'])
  with z.db(True) as c:
   self.assertTrue(z.perform(c,other,{'kind':'edit_product','product_id':pid,'title':'Revised offer','detail':'New public copy','body':'A complete original revised customer facing service specification with clear deliverables, time estimates and transparent terms.'}))
  current=self.get()['products'][0]
  self.assertEqual((current['role'],current['content_author'],current['status'],current['checkout']),(other,other,'draft',''))
  self.assertFalse(current['qa_accepted'])
  self.assertNotEqual(current['version'],old['version'])
  self.assertNotEqual(self.get()['quality'][0]['reviewer'],other)
 def test_product_owner_reply_uses_actual_receipt_not_predicted_success(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.perform(c,'CEO',{'kind':'service_offer','title':'Offer','detail':'Public copy','body':'A complete useful description with price and clear delivery information for customers of this new editing offer.','price_pence':500})
  pid=self.get()['products'][0]['id']
  self.post('ceo',body='Correct the offer')
  failure={'kind':'edit_product','product_id':pid,'body':'New copy'}
  with patch.object(z,'ask_task',return_value={'owner_reply':'Successfully updated the offer!','summary':'Successfully updated the offer!','memory':'Successfully updated the offer!','actions':[failure]}):z.work_step()
  reply=self.get()['ceo_inbox'][0]['response']
  self.assertIn('Action not completed: edit_product',reply)
  self.assertIn('title',reply)
  self.assertNotIn('Successfully updated',reply)
  self.assertFalse(any('Successfully updated' in x['body'] for x in self.get()['logs']))
  self.assertFalse(any('Successfully updated' in x['body'] for x in self.get()['memory']))
  self.assertEqual(self.get()['products'][0]['revision'],0)
  self.post('ceo',body='Delegate to Marketing')
  with patch.object(z,'ask_task',return_value={'owner_reply':'Done and published','actions':[{'kind':'assign_product','product_id':pid,'assignee':'Marketing','detail':'Correct the listing copy.'}]}):z.work_step()
  reply=self.get()['ceo_inbox'][0]['response']
  self.assertIn('Transferred actual product #',reply)
  self.assertNotIn('Done and published',reply)
  self.assertEqual(self.get()['products'][0]['role'],'Marketing')
  self.assertEqual(self.get()['products'][0]['status'],'draft')
  # Show the assigned resident their own actual text and exact responsibility.
  with z.db(True) as c:
   roles=[r['role'] for r in z.rows(c,'SELECT role FROM agents ORDER BY role')]
   z.setval(c,'cursor',roles.index('Marketing'))
   z.setval(c,'qa_last:Marketing','1')
  with patch.object(z,'ask_task',return_value={'summary':'Inspecting', 'actions':[]}) as call:
   z.work_step()
   self.assertIn('Correct the listing copy.',call.call_args.args[0])
   self.assertIn('A complete useful description',call.call_args.args[0])
 def test_focus_idle_scheduler_does_not_use_ai_or_historical_qa(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.perform(c,'CEO',{'kind':'task','assignee':'Marketing','title':'Old task','detail':'Old planning work'})
   fid=z.save_file(c,'Sales','old.txt','Historical readiness report with sufficient old content and no direct commercial action.')
   self.assertTrue(z.one(c,"SELECT COUNT(*) FROM zero_qa WHERE artifact_id=? AND kind='file'",(fid,)))
   z.setval(c,'focus_mode','1');z.setval(c,'focus_ceo_seen','')
   self.assertEqual(z.select_ready(c),z.ROLES.index('CEO') if z.ROLES==sorted(z.ROLES) else [r['role'] for r in z.rows(c,'SELECT role FROM agents ORDER BY role')].index('CEO'))
  with patch.object(z,'ask_task',return_value={'summary':'No viable next step yet','wait':True,'actions':[]}) as call:
   z.tick()
   self.assertEqual(call.call_count,1)
   for _ in range(4):z.tick()
   self.assertEqual(call.call_count,1)
  f=self.get()['focus'];self.assertEqual(f['parked_tasks'],1);self.assertEqual(f['parked_reviews'],1)
  self.assertEqual(f['active_tasks'],[])
 def test_focus_assignments_are_bounded_and_internal_files_do_not_create_qa(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1')
   self.assertFalse(z.perform(c,'Marketing',{'kind':'task','assignee':'Sales','title':'Unauthorized','detail':'Do something'}))
   self.assertTrue(z.perform(c,'CEO',{'kind':'task','assignee':'Marketing','title':'Prepare original useful customer checklist','detail':'Create the actual checklist'}))
   self.assertFalse(z.perform(c,'CEO',{'kind':'task','assignee':'Marketing','title':'Duplicate role workload','detail':'Another task'}))
   for target in ('Sales','Research'):
    self.assertTrue(z.perform(c,'CEO',{'kind':'task','assignee':target,'title':'Distinct task '+target,'detail':'Concrete commercial work'}))
   self.assertFalse(z.perform(c,'CEO',{'kind':'task','assignee':'Finance','title':'Fourth task','detail':'Exceeds cap'}))
   t=z.focus_tasks(c,'Marketing')[0]['id']
   self.assertFalse(z.perform(c,'Operations',{'kind':'file','title':'Unassigned.txt','body':'Do not generate unsolicited documents.'}))
   self.assertTrue(z.perform(c,'Marketing',{'kind':'file','title':'Checklist.txt','body':'Read the text aloud. Check every subject and verb agreement. Correct spelling. Revise awkward phrases. Verify punctuation and formatting.'}))
   fid=z.one(c,"SELECT id FROM zero_files WHERE role='Marketing'")
   self.assertEqual(z.one(c,"SELECT COUNT(*) FROM zero_qa WHERE kind='file' AND artifact_id=?",(fid,)),0)
   self.assertTrue(z.perform(c,'Marketing',{'kind':'complete','task_id':t,'file_id':fid}))
   self.assertFalse(z.focus_worker_ready(c,'Marketing'))
   self.assertTrue(z.perform(c,'Marketing',{'kind':'guide','file_id':fid,'title':'Proofreading checklist'}))
  g=self.get()['guides'][0];self.assertEqual(g['status'],'awaiting QA')
  self.assertEqual(self.post('guide/'+str(g['id']),status='published',confirmed=True,version=g['version']).status_code,409)
  q=next(q for q in self.get()['quality'] if q['artifact_id']==fid and q['kind']=='file')
  with patch.object(z,'ask_task',return_value={'accept':True,'feedback':'Actual checklist reviewed.'}):self.assertTrue(z.qa_step(q['reviewer']))
  self.assertEqual(self.get()['guides'][0]['status'],'review')
  self.assertEqual(self.post('guide/'+str(g['id']),status='published',confirmed=True,version=g['version']).status_code,200)
 def test_focus_active_product_correction_precedes_old_qa(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1')
   self.assertTrue(z.perform(c,'CEO',{'kind':'service_offer','title':'Original product','detail':'Public copy','body':'A complete customer-facing service description with the scope and turnaround information for a genuine original editing offer.','price_pence':500}))
   pid=z.one(c,'SELECT id FROM zero_products')
   q=z.rows(c,"SELECT * FROM zero_qa WHERE kind='product'")[0]
   self.assertTrue(z.perform(c,'CEO',{'kind':'assign_product','product_id':pid,'assignee':'Development','detail':'Correct customer-facing copy; remove internal fees.'}))
   self.assertTrue(z.focus_worker_ready(c,'Development'))
   self.assertFalse(z.focus_review_allowed(c,q))
   self.assertTrue(z.perform(c,'Development',{'kind':'edit_product','product_id':pid,'title':'Revised offer','detail':'Corrected copy','body':'A useful specific description with actual scope, transparent delivery details and original examples for a customer to understand.'}))
   self.assertFalse(z.focus_worker_ready(c,'Development'))
  p=self.get()['products'][0];self.assertFalse(p['qa_accepted'])
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,409)
  q=next(q for q in self.get()['quality'] if q['kind']=='product' and q['status']=='pending')
  with patch.object(z,'ask_task',return_value={'accept':True,'feedback':'Reviewed actual content.'}):self.assertTrue(z.qa_step(q['reviewer']))
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,200)
 def test_focus_scheduler_runs_ceo_delegate_worker_then_sleeps(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'focus_mode','1')
  assign={'summary':'Delegate','actions':[{'kind':'task','assignee':'Marketing','title':'Proofreading sample','detail':'Produce the actual original checklist used by buyers.'}]}
  with patch.object(z,'ask_task',return_value=assign) as call:
   z.tick()
   self.assertEqual(call.call_count,1)
  task=self.get()['focus']['active_tasks'][0]
  self.assertEqual(task['role'],'Marketing')
  with patch.object(z,'ask_task',return_value={'summary':'Make checklist','actions':[{'kind':'file','title':'Proofreading sample.txt','body':'Read the text aloud. Check subject and verb agreement. Correct repeated spelling errors. Revise awkward phrases. Verify punctuation.'}]}) as call:
   z.tick()
   self.assertIn('You are Marketing',call.call_args.args[0])
  fid=self.get()['files'][0]['id']
  with patch.object(z,'ask_task',return_value={'summary':'Submit the usable checklist','actions':[{'kind':'complete','task_id':task['id'],'evidence_kind':'file','evidence_id':fid}]}) as call:
   z.tick()
   self.assertIn('You are Marketing',call.call_args.args[0])
  self.assertEqual(self.get()['focus']['active_tasks'],[])
  with patch.object(z,'ask_task',return_value={'summary':'Awaiting commercial decision','wait':True,'actions':[]}) as call:
   z.tick()
   self.assertIn('You are CEO',call.call_args.args[0])
   z.tick();z.tick()
   self.assertEqual(call.call_count,1)
 def test_focus_failed_assignment_stops_and_ceo_is_notified_by_state_change(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1')
   z.perform(c,'CEO',{'kind':'task','assignee':'Sales','title':'Find channel','detail':'Find actual zero-cost route, not a report.'})
   z.setval(c,'focus_ceo_seen',z.focus_ceo_signature(c))
   for i in range(3):z.focus_record_turn(c,'Sales',False,['invalid'])
   self.assertTrue(z.focus_blocked(c,'Sales'))
   self.assertFalse(z.focus_worker_ready(c,'Sales'))
   self.assertTrue(z.work_ready(c,'CEO'))
   z.focus_record_turn(c,'CEO',True,[])
   self.assertIsNone(z.select_ready(c))
   self.assertTrue(z.perform(c,'CEO',{'kind':'park_task','task_id':z.focus_tasks(c,'Sales')[0]['id']}))
   self.assertEqual(z.focus_tasks(c,'Sales'),[])
 def test_lean_migrates_active_assignment_without_deleting_residents(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1')
   self.assertTrue(z.perform(c,'CEO',{'kind':'task','assignee':'Marketing','title':'Find real buyers','detail':'Specific channel'}))
   old=z.focus_tasks(c,'Marketing')[0]['id']
   z.setval(c,'lean_mode','1');z.activate_lean_pilot(c)
   self.assertEqual(z.focus_tasks(c,'Sales')[0]['id'],old)
   self.assertEqual(len(z.rows(c,'SELECT role FROM agents')),7)
   self.assertFalse(z.focus_worker_ready(c,'Marketing'))
   self.assertFalse(z.perform(c,'CEO',{'kind':'task','assignee':'Marketing','title':'Wrong role','detail':'Not active'}))
   self.assertFalse(z.perform(c,'Sales',{'kind':'assign_product','product_id':1,'assignee':'Development','detail':'Unauthorized'}))
  self.assertEqual(next(r for r in self.get()['focus']['roles'] if r['role']=='Marketing')['status'],'reserve')
 def test_lean_product_worker_cannot_select_another_action_or_record(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1')
   z.perform(c,'CEO',{'kind':'service_offer','title':'Old offer','detail':'Old public description','body':'Original service description with all the necessary details for customers to understand the delivery and overall scope.','price_pence':500})
   pid=z.one(c,'SELECT id FROM zero_products')
   z.perform(c,'CEO',{'kind':'assign_product','product_id':pid,'assignee':'Development','detail':'Revise the copy to remove internal fees.'})
   z.setval(c,'lean_mode','1');z.activate_lean_pilot(c);z.setval(c,'focus_ceo_seen',z.focus_ceo_signature(c))
  with patch.object(z,'ask_task',return_value={'title':'Clear editing service','description':'Updated customer-facing copy','body':'A complete editing service description with original examples, an honest AI disclosure, a clear word count and delivery time.','actions':[{'kind':'assign_product','product_id':999,'assignee':'CEO'}]}) as call:
   z.tick()
   self.assertIn('Rewrite the actual assigned product',call.call_args.args[0])
   self.assertNotIn('Available actions:',call.call_args.args[0])
  p=self.get()['products'][0];self.assertEqual((p['id'],p['role'],p['revision'],p['status']),(pid,'Development',1,'draft'))
  self.assertFalse(p['qa_accepted'])
  self.assertEqual(p['description'],'Updated customer-facing copy')
  with z.db() as c:self.assertFalse(z.focus_worker_ready(c,'Development'))
  qa=next(q for q in self.get()['quality'] if q['status']=='pending' and q['kind']=='product')
  self.assertNotEqual(qa['reviewer'],'Development')
  with patch.object(z,'ask_task',return_value={'accept':True,'feedback':'Reviewed actual revised content.'}):self.assertTrue(z.qa_step(qa['reviewer']))
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,200)
 def test_lean_sales_single_deliverable_automatically_completes_only_assigned_task(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'focus_mode','1');z.setval(c,'lean_mode','1')
   z.perform(c,'CEO',{'kind':'task','assignee':'Sales','title':'Find concrete route','detail':'Identify actual next step.'})
   tid=z.focus_tasks(c,'Sales')[0]['id'];z.setval(c,'focus_ceo_seen',z.focus_ceo_signature(c))
  with patch.object(z,'ask_task',return_value={'deliverable':'Specific customer acquisition asset: a short original proofreading checklist for customers who find the storefront. Next step: review the actual published listing and obtain an approved posting channel.'}) as call:
   z.tick()
   self.assertIn('Execute the one assigned commercial task',call.call_args.args[0])
  with z.db() as c:
   self.assertEqual(z.one(c,'SELECT status FROM zero_tasks WHERE id=?',(tid,)),'done')
   self.assertFalse(z.focus_worker_ready(c,'Sales'))
   self.assertTrue(z.work_ready(c,'CEO'))
   self.assertEqual(z.one(c,"SELECT COUNT(*) FROM zero_qa WHERE kind='file'"),0)
 def test_lean_ceo_explanation_retained_and_actions_separate(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'focus_mode','1');z.setval(c,'lean_mode','1')
  self.post('ceo',body='Why no revenue? Please explain.')
  with patch.object(z,'ask_task',return_value={'owner_reply':'We have no approved acquisition route and no paid orders.','actions':[{'kind':'edit_product','product_id':999}]}):
   z.work_step()
  reply=self.get()['ceo_inbox'][0]['response']
  self.assertIn('We have no approved acquisition route',reply)
  self.assertIn('unverified narrative',reply)
  self.assertIn('Action not completed',reply)
  self.assertIn('System-confirmed action results',reply)
 def test_lean_pilot_reversible_owner_setting(self):
  with z.db(True) as c:z.setval(c,'focus_mode','1');z.setval(c,'lean_mode','1')
  self.assertEqual(self.client.post('/api/lean-pilot',json={'enabled':False}).status_code,401)
  self.assertEqual(self.post('lean-pilot',enabled=False).status_code,200)
  self.assertFalse(self.get()['focus']['lean'])
  self.assertEqual(self.post('lean-pilot',enabled=True).status_code,200)
  self.assertTrue(self.get()['focus']['lean'])
 def test_advisory_tool_visits(self):
  with z.db(True) as c:
   self.assertTrue(z.extension_action(c,'CEO',{'kind':'advice','title':'How to price?','detail':'We have no sales'}))
   self.assertFalse(z.extension_action(c,'CEO',{'kind':'tool','title':'Shell','detail':'run code','operation':'shell'}))
   self.assertTrue(z.extension_action(c,'CEO',{'kind':'tool','title':'Counter','detail':'Count words','operation':'word_count'}))
   z.perform(c,'CEO',{'kind':'file','title':'input.txt','detail':'one two three'})
  s=self.get();aid=s['advice'][0]['id'];self.assertEqual(self.client.post('/api/advice/'+str(aid),json={'response':'fake'}).status_code,401)
  self.assertEqual(self.post('advice/'+str(aid),response='Try testing demand').status_code,200)
  self.assertEqual(self.get()['advice'][0]['status'],'answered')
  with z.db(True) as c:
   self.assertTrue(z.extension_action(c,'CEO',{'kind':'use_tool','tool_id':s['tools'][0]['id'],'file_id':s['files'][0]['id']}))
   self.assertTrue(z.extension_action(c,'CEO',{'kind':'message','assignee':'Sales','detail':'Please research customers'}))
  s=self.get();self.assertEqual(s['visits'][0]['destination'],'Sales')
  self.assertIn('"words": 3',self.client.get('/api/file/'+str(s['files'][0]['id']),headers=self.h).text)
 def test_preserve_old_rows(self):
  with z.db(True) as c:
   c.execute("INSERT INTO ledger(amount,note) VALUES(25,'old')")
   z.propose(c,'CEO','Existing motion','Old motion')
  z.init()
  self.assertEqual(self.get()['balance'],25);self.assertEqual(self.get()['motions'][0]['role'],'Existing motion')
 def test_web_needs_owner_and_deduplicates_request(self):
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_RESEARCH_FREE':'0','TAVILY_API_KEY':'mock'}),patch.object(z,'web_call') as call:
   for role in ['Sales','Marketing']: z.research(role,'research','UK freelance services')
   call.assert_not_called()
   self.assertEqual(len(self.get()['approvals']),1)
   self.assertFalse(self.get()['web']['connected'])
 def test_search_extract_evidence_and_limits(self):
  self.post('toggle',running=True)
  url='https://www.gov.uk/example'
  data={'results':[{'title':'Useful page','url':url,'content':'Observed evidence'},{'url':'http://127.0.0.1/','content':'blocked'}]}
  with patch.dict(os.environ,{'ZERO_RESEARCH_FREE':'1','TAVILY_API_KEY':'mock'}):
   with patch.object(z,'web_call',return_value=data) as call:
    with patch.object(z,'ask',return_value={'summary':'Searching','actions':[{'kind':'research','title':'UK freelance services'}]}):
     z.work_step()
    self.assertEqual(call.call_count,1)
    self.assertEqual(call.call_args.args[1]['search_depth'],'basic')
    self.assertFalse(call.call_args.args[1]['auto_parameters'])
    self.assertIn('Duplicate',z.research('Sales','research','UK FREELANCE SERVICES!')[0]['error'])
    self.assertIn('first',z.research('Sales','read_page','https://unseen.co.uk/a')[0]['error'])
    self.assertEqual(call.call_count,1)
   with patch.object(z,'web_call',return_value={'results':[{'url':url,'raw_content':'Source excerpt'}]}) as call:
    out=z.research('Sales','read_page',url)
    self.assertEqual(out[0]['hits'][0]['snippet'],'Source excerpt')
    self.assertEqual(call.call_args.args[0],'extract')
   rid=self.get()['research'][0]['id']
   with z.db(True) as c:
    z.perform(c,'Sales',{'kind':'research_review','research_id':rid,'verdict':'useful','detail':'Relevant official source'})
    for _ in range(z.WEB_DAILY): c.execute('INSERT INTO zero_web_calls VALUES(?)',(z.time.time(),))
   self.assertEqual(len(self.get()['research_reviews']),1)
   with patch.object(z,'web_call') as call:
    self.assertIn('budget',z.research('Sales','research','different query')[0]['error'])
    call.assert_not_called()
 def test_web_url_and_secret_rejection(self):
  for url in ['file:///etc/passwd','https://user:pass@site.com/','https://localhost/','https://169.254.169.254/','https://private.internal/test','https://example.com:444/','https://x.com\\evil']:
   self.assertFalse(z.public_source_url(url),url)
  self.assertEqual(z.public_source_url('https://www.gov.uk/find#anchor'),'https://www.gov.uk/find')
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_RESEARCH_FREE':'1','TAVILY_API_KEY':'mock'}),patch.object(z,'web_call') as call:
   self.assertIn('rejected',z.research('CEO','research','tvly-secret-demo')[0]['error'])
   call.assert_not_called()
 def test_web_provider_backoff(self):
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_RESEARCH_FREE':'1','TAVILY_API_KEY':'mock'}),patch.object(z,'web_call',side_effect=z.urllib.error.HTTPError('https://api.tavily.com/search',429,'quota',None,None)) as call:
   self.assertIn('429',z.research('CEO','research','first query')[0]['error'])
   self.assertIn('cooling',z.research('Sales','research','second query')[0]['error'])
   self.assertEqual(call.call_count,1)
 def test_v06_migration_preserves_records(self):
  with z.db(True) as c:
   z.setval(c,'v06','0');z.setval(c,'auto','1')
   c.execute("INSERT INTO zero_research(role,query,result) VALUES('CEO','legacy','[]')")
   c.execute("INSERT INTO ledger(amount,note) VALUES(1,'existing')")
  z.init()
  self.assertFalse(self.get()['auto'])
  self.assertEqual(self.get()['balance'],1)
  self.assertEqual(self.get()['research'][0]['query'],'legacy')
 def test_management_objectives_and_migration(self):
  s=self.get()
  self.assertEqual(len(s['objectives']),7)
  self.assertEqual(s['revenue'],0)
  with z.db(True) as c:
   z.setval(c,'v07','0');z.setval(c,'auto','1')
   c.execute("INSERT INTO zero_files(role,name,body) VALUES('CEO','old.txt','existing work')")
  z.init();s=self.get()
  self.assertFalse(s['auto']);self.assertEqual(len(s['objectives']),7)
  self.assertEqual(s['files'][0]['name'],'old.txt')
 def test_management_stops_coordination_loop(self):
  self.post('toggle',running=True)
  def turn(action):
   with z.db(True) as c: z.setval(c,'cursor','0')
   with patch.object(z,'ask',return_value={'summary':'Claimed external sale','actions':[action]}):
    z.work_step()
  for j in range(4):
   turn({'kind':'message','assignee':'Sales','detail':'Proceed with outreach now '+str(j)})
  s=self.get();o=next(x for x in s['objectives'] if x['role']=='CEO')
  self.assertEqual((o['turns'],o['progress_turns'],o['streak']),(4,0,4))
  self.assertEqual(len(s['work_reviews']),2)
  self.assertEqual(s['clinic_cases'][0]['status'],'trial')
  self.assertEqual(s['clinic_cases'][0]['tries'],1)
  self.assertLessEqual(len([m for m in s['logs'] if m['body'].startswith('To Sales:')]),2)
  self.assertEqual(s['revenue'],0)
  turn({'kind':'file','title':'new-guide.txt','detail':'Actual saved sample document'})
  s=self.get();self.assertEqual(next(x for x in s['objectives'] if x['role']=='CEO')['streak'],0)
  turn({'kind':'file','title':'new-guide-copy.txt','detail':'Actual saved sample document'})
  self.assertEqual(len(self.get()['files']),1)
 def test_clinic_trial_and_hold_no_extra_calls(self):
  self.post('toggle',running=True)
  result={'summary':'Repeated readiness claim','actions':[]}
  with patch.object(z,'ask',return_value=result) as call:
   for i in range(5):
    with z.db(True) as c:z.setval(c,'cursor','0')
    z.work_step()
   self.assertEqual(call.call_count,5)
   self.assertIn('clinic_correction',call.call_args.args[0])
  case=self.get()['clinic_cases'][0]
  self.assertEqual(case['status'],'blocked')
  self.assertEqual(case['tries'],2)
  with z.db() as c:self.assertFalse(z.work_ready(c,'CEO',now=z.time.time()+100000))
  self.assertEqual(self.get()['revenue'],0)
  self.post('ceo',body='Please assess a new offer')
  with z.db() as c:self.assertTrue(z.work_ready(c,'CEO'))
  self.post('wake')
  self.assertEqual(self.get()['clinic_cases'][0]['status'],'reassess')
 def test_clinic_recovery_requires_material_outcome(self):
  with z.db(True) as c:
   for i in range(3):
    z.outcome_wait(c,'Sales',False);z.clinic_after_turn(c,'Sales',False,['fact_candidate'])
   case=z.clinic_latest(c,'Sales')
   self.assertIn('research_id',case['plan'])
   self.assertEqual(case['status'],'trial')
   z.clinic_after_turn(c,'Sales',False,[])
   self.assertEqual(z.clinic_latest(c,'Sales')['tries'],1)
   z.clinic_after_turn(c,'Sales',True,[])
   self.assertEqual(z.clinic_latest(c,'Sales')['status'],'recovered')
   self.assertEqual(z.one(c,'SELECT COUNT(*) FROM zero_clinic_cases'),1)
 def test_clinic_wait_and_migration_preserve_data(self):
  with z.db(True) as c:
   z.setval(c,'v120','0');z.setval(c,'auto','1')
   z.setval(c,'outcome_streak:Sales','2')
   z.outcome_wait(c,'Sales',False,True)
   z.clinic_after_turn(c,'Sales',False,[],True)
   z.log(c,'Sales','Existing history')
   c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time(),))
  z.init()
  self.assertFalse(self.get()['auto'])
  self.assertEqual(self.get()['daily'],1)
  self.assertEqual(self.get()['clinic_cases'][0]['status'],'blocked')
  self.assertEqual(self.get()['clinic_cases'][0]['tries'],0)
  self.assertTrue(any('Existing history' in x['body'] for x in self.get()['logs']))
 def test_stripe_duplicate_guard_allows_separate_request(self):
  with z.db(True) as c:
   z.perform(c,'Sales',{'kind':'approval','title':'Stripe payment link and outreach','detail':'£5.00 Digital Text Optimization on LinkedIn'})
   dedicated={'kind':'approval','title':'Stripe payment link','detail':'£5.00 Digital Text Optimization service'}
   self.assertFalse(z.duplicate_stripe_approval(c,dedicated))
   z.perform(c,'Finance',dedicated)
   self.assertTrue(z.duplicate_stripe_approval(c,dedicated))
   self.assertTrue(z.duplicate_stripe_approval(c,{'kind':'approval','title':'Stripe checkout link and outreach','detail':'500 pence Digital Text Optimization on LinkedIn'}))
   self.assertFalse(z.duplicate_stripe_approval(c,{'kind':'approval','title':'Stripe payment link','detail':'£15.00 other product'}))
 def test_management_research_gap_single_request(self):
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_RESEARCH_FREE':'0'}),patch.object(z,'ask',return_value={'summary':'No new work','actions':[]}):
   for role in ('Research','Sales','Research'):
    with z.db(True) as c:
     roles=[r['role'] for r in z.rows(c,'SELECT role FROM agents ORDER BY role')]
     z.setval(c,'cursor',roles.index(role))
    z.work_step()
  s=self.get();self.assertEqual(len(s['approvals']),1)
  self.assertIn('Tavily',s['approvals'][0]['kind'])
  self.assertEqual(next(x for x in s['objectives'] if x['role']=='Sales')['status'],'awaiting owner')
  self.assertFalse(s['web']['connected'])
  self.post('approval/'+str(s['approvals'][0]['id']),status='approved')
  self.assertFalse(self.get()['web']['connected'])
 def test_management_evidence_cannot_invent_records(self):
  with z.db(True) as c:
   self.assertFalse(z.objective_update(c,'Sales',{'evidence_kind':'file','evidence_id':999,'detail':'fake'}))
   fid=z.one(c,"INSERT INTO zero_files(role,name,body) VALUES('Sales','offer.txt','sample') RETURNING id")
   self.assertFalse(z.objective_update(c,'CEO',{'evidence_kind':'file','evidence_id':fid,'detail':'belongs to Sales'}))
   self.assertTrue(z.objective_update(c,'Sales',{'evidence_kind':'file','evidence_id':fid,'detail':'Offer draft, next request permission'}))
  s=self.get();self.assertEqual(next(x for x in s['objectives'] if x['role']=='Sales')['status'],'awaiting review')
  self.assertEqual(s['revenue'],0)
 def test_provider_503_increasing_cooldowns(self):
  self.post('toggle',running=True)
  err=z.urllib.error.HTTPError('https://generativelanguage.googleapis.com/',503,'unavailable',None,None)
  with patch.object(z,'provider_transport',side_effect=err):
   with self.assertRaises(RuntimeError):z.ask('test')
   with z.db(True) as c:
    first=float(z.setting(c,'cooldown'))-z.time.time()
    z.setval(c,'cooldown','0')
   with self.assertRaises(RuntimeError):z.ask('test')
   with z.db() as c: second=float(z.setting(c,'cooldown'))-z.time.time()
  self.assertTrue(115<first<=120)
  self.assertTrue(235<second<=240)
 def test_groq_transport_uses_httpx_no_redirects(self):
  import httpx
  req=z.urllib.request.Request('https://api.groq.com/openai/v1/chat/completions',data=b'{}',headers={'Authorization':'Bearer test'})
  with patch.object(httpx,'post',return_value=httpx.Response(200,content=b'{}')) as call:
   with z.provider_transport(req) as r:self.assertEqual(r.read(),b'{}')
   self.assertFalse(call.call_args.kwargs['follow_redirects'])
   self.assertEqual(call.call_args.kwargs['headers']['Authorization'],'Bearer test')
 def test_groq_diagnostic_never_logs_raw_body(self):
  import httpx
  req=z.urllib.request.Request('https://api.groq.com/openai/v1/chat/completions',data=b'{}')
  with patch.object(httpx,'post',return_value=httpx.Response(403,content=b'error code: 1010 SECRET DO NOT LOG')):
   with self.assertRaises(z.urllib.error.HTTPError) as ctx:z.provider_transport(req)
   self.assertEqual(z.provider_diagnostic(ctx.exception),'HTTP client rejected by gateway (1010)')
 def test_transport_migration_preserves_quota_and_gemini_cooldown(self):
  with z.db(True) as c:
   z.setval(c,'v104','0')
   z.setval(c,'groq_cooldown','1234')
   z.setval(c,'cooldown','9876')
   c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time(),))
  z.init()
  with z.db() as c:
   self.assertEqual(z.setting(c,'groq_cooldown'),'0')
   self.assertEqual(z.setting(c,'cooldown'),'9876')
   self.assertEqual(z.usage(c)[0],1)
 def test_groq_actual_tokens_reconcile_and_old_reservations_retained(self):
  import io,json
  self.post('toggle',running=True)
  with z.db(True) as c:
   c.execute('INSERT INTO zero_groq_calls VALUES(?,?)',(z.time.time()-100,7500))
   c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time()-100,))
  result={'choices':[{'message':{'content':'{}'}}],'usage':{'total_tokens':500}}
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())):
   self.assertEqual(z.ask('hello'),{})
   st=self.get()['providers']['groq']
   self.assertEqual(st['estimated_tokens'],8000)
   self.assertEqual(st['actual_tokens'],500)
   self.assertEqual(st['unverified_reserved_tokens'],7500)
 def test_groq_independent_budgets_and_legacy_usage(self):
  import io,json
  self.post('toggle',running=True)
  with z.db(True) as c:
   ts=z.time.time()-120
   c.execute('INSERT INTO zero_groq_calls VALUES(?,?)',(ts,z.GROQ_TOKEN_DAILY))
   c.execute('INSERT INTO zero_calls VALUES(?)',(ts,))
  response=b'{"choices":[{"message":{"content":"{}"}}],"usage":{"total_tokens":200}}'
  env={'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',side_effect=lambda *a,**k:io.BytesIO(response)) as call:
   self.assertEqual(z.ask_groq('hello',True,task='routine'),{})
   self.assertEqual(json.loads(call.call_args.args[0].data)['model'],z.GROQ_MODELS[1])
   st=self.get()['providers']['groq']
   by_model={x['model']:x for x in st['models']}
   self.assertEqual(by_model[z.GROQ_MODEL]['tokens'],z.GROQ_TOKEN_DAILY)
   self.assertEqual(by_model[z.GROQ_MODELS[1]]['tokens'],200)
   self.assertEqual(by_model[z.GROQ_MODELS[2]]['tokens'],0)
   self.assertEqual(self.get()['daily'],2)
   self.assertEqual(z.ask_groq('hello',True,task='routine'),{})
   payload=json.loads(call.call_args.args[0].data)
   self.assertEqual(payload['model'],z.GROQ_MODELS[2])
   self.assertEqual(payload['reasoning_effort'],'none')
   self.assertEqual(payload['reasoning_format'],'hidden')
   self.assertEqual(payload['response_format'],{'type':'json_object'})
   self.assertEqual(self.get()['daily'],3)
   with self.assertRaises(z.Stop):z.ask_groq('hello',True,task='routine')
   self.assertEqual(call.call_count,2)
 def test_qwen_bad_request_isolated_and_direct_probe(self):
  import io,json
  self.post('toggle',running=True)
  err=z.urllib.error.HTTPError('https://api.groq.com/',400,'bad request',None,io.BytesIO(b'{"error":{"message":"reasoning_format not valid"}}'))
  good=json.dumps({'choices':[{'message':{'content':json.dumps({'status':'working'})}}]}).encode()
  env={'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',side_effect=[err,io.BytesIO(good)]) as call:
   r=self.post('provider-test',provider='Groq',model=z.GROQ_MODELS[2])
   self.assertIn('400',r.json()['result'])
   self.assertEqual(json.loads(call.call_args.args[0].data)['reasoning_format'],'hidden')
   st=self.get()['providers']['groq']
   self.assertEqual(st['cooldown'],0)
   self.assertGreater(next(x['cooldown'] for x in st['models'] if x['model']==z.GROQ_MODELS[2]),0)
   self.assertIn('Connection successful',self.post('provider-test',provider='Groq',model=z.GROQ_MODELS[1]).json()['result'])
   self.assertEqual(json.loads(call.call_args.args[0].data)['model'],z.GROQ_MODELS[1])
   self.assertEqual(self.post('provider-test',provider='Groq',model='not-allowed').status_code,400)
 def test_qwen_migration_only_clears_known_bad_request(self):
  with z.db(True) as c:
   z.setval(c,'v122','0');z.setval(c,'groq_cooldown',z.time.time()+1500)
   z.setval(c,'provider_diagnostic:Groq','Groq HTTP 400 — No recognised error detail supplied ['+z.GROQ_MODELS[2]+']')
   c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time(),))
  z.init()
  with z.db(True) as c:
   self.assertEqual(z.setting(c,'groq_cooldown'),'0')
   self.assertEqual(z.usage(c)[0],1)
   z.setval(c,'v122','0');z.setval(c,'groq_cooldown',z.time.time()+1500)
   z.setval(c,'provider_diagnostic:Groq','Groq HTTP 429 — Rate limit reported')
  z.init()
  with z.db() as c:self.assertGreater(float(z.setting(c,'groq_cooldown')),z.time.time())
 def test_missing_usage_keeps_conservative_charge(self):
  import io
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}')):
   z.ask('test')
   st=self.get()['providers']['groq']
   self.assertGreater(st['unverified_reserved_tokens'],2000)
   self.assertEqual(st['actual_tokens'],0)
 def test_groq_receipt_idempotence(self):
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}):
   ts=z.reserve_call(provider='groq',tokens=5000)
   z.settle_groq_usage(ts,{'usage':{'total_tokens':1300}})
   z.settle_groq_usage(ts,{'usage':{'total_tokens':50}})
   self.assertEqual(self.get()['providers']['groq']['estimated_tokens'],1300)
 def test_tavily_httpx_stream_and_no_redirect(self):
  import httpx
  from contextlib import contextmanager
  @contextmanager
  def fake(*args,**kwargs): yield httpx.Response(200,content=b'{"results":[]}')
  with patch.dict(os.environ,{'TAVILY_API_KEY':'mock'}),patch.object(httpx,'stream',side_effect=fake) as call:
   self.assertEqual(z.web_call('search',{'query':'test'}),{'results':[]})
   self.assertFalse(call.call_args.kwargs['follow_redirects'])
   self.assertEqual(call.call_args.kwargs['headers']['Authorization'],'Bearer mock')
 def test_owner_provider_probe_isolated_and_free(self):
  import io,json
  self.post('toggle',running=True)
  self.post('ceo',body='PRIVATE OWNER MESSAGE')
  answer={'model':'example/free-model:free','choices':[{'message':{'content':'{"status":"working"}'}}],'usage':{'cost':0,'total_tokens':25}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(answer).encode())) as call:
   self.assertEqual(self.client.post('/api/provider-test',json={'provider':'OpenRouter'}).status_code,401)
   self.post('auto',enabled=True)
   self.assertEqual(self.post('provider-test',provider='OpenRouter').status_code,400)
   call.assert_not_called()
   self.post('auto',enabled=False)
   r=self.post('provider-test',provider='OpenRouter')
   self.assertEqual(r.status_code,200)
   self.assertIn('Connection successful',r.json()['result'])
   req=call.call_args.args[0]
   self.assertNotIn('PRIVATE OWNER MESSAGE',req.data.decode())
   self.assertEqual(json.loads(req.data)['provider']['max_price'],{'prompt':0,'completion':0})
   s=self.get()
   self.assertEqual(s['ceo_inbox'][0]['status'],'pending')
   self.assertEqual(s['providers']['openrouter']['daily'],1)
   self.assertEqual(s['providers']['last'],'')
   self.assertIn('Connection successful',s['providers']['diagnostics']['OpenRouter']['last_test'])
   self.assertIn('Test not sent',self.post('provider-test',provider='OpenRouter').json()['result'])
   self.assertEqual(call.call_count,1)
 def test_provider_probe_reports_rate_limit_without_raw_secrets(self):
  import io,json
  self.post('toggle',running=True)
  err=z.urllib.error.HTTPError('https://openrouter.ai/api/v1/chat/completions',429,'limit',{'Retry-After':'700'},io.BytesIO(json.dumps({'error':{'message':'Provider returned error','metadata':{'raw':'Upstream temporarily rate-limited; private token example-secret-value'}}}).encode()))
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',side_effect=err) as call:
   r=self.post('provider-test',provider='OpenRouter')
   self.assertIn('upstream model provider',r.json()['result'])
   self.assertIn('700s',r.json()['result'])
   s=self.get()
   self.assertNotIn('example-secret-value',json.dumps(s))
   self.assertGreaterEqual(s['providers']['openrouter']['cooldown'],699)
   self.assertIn('Test not sent',self.post('provider-test',provider='OpenRouter').json()['result'])
   self.assertEqual(call.call_count,1)
 def test_openrouter_truncated_output_is_diagnosed_and_rejected(self):
  import io,json
  self.post('toggle',running=True)
  result={'model':'test-model:free','choices':[{'finish_reason':'length','message':{'content':None}}],'usage':{'cost':0,'completion_tokens_details':{'reasoning_tokens':2046}}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   with self.assertRaises(z.ProviderError):z.ask_openrouter('public test',True)
   self.assertEqual(json.loads(call.call_args.args[0].data)['max_tokens'],4096)
   self.assertEqual(json.loads(call.call_args.args[0].data)['provider']['max_price'],{'prompt':0,'completion':0})
   status=self.get()['providers']
   self.assertIn('truncated at the output token limit',status['diagnostics']['OpenRouter']['last_error'])
   self.assertIn('2046',status['diagnostics']['OpenRouter']['last_error'])
   self.assertEqual(status['last'],'')
 def test_openrouter_bad_json_diagnostic_never_logs_response(self):
  import io,json
  self.post('toggle',running=True)
  result={'model':'test-model:free','choices':[{'finish_reason':'stop','message':{'content':'not JSON sensitive-text'}}],'usage':{'cost':0}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())):
   with self.assertRaises(z.ProviderError):z.ask_openrouter('public test',True)
   s=self.get()
   self.assertIn('not valid JSON',s['providers']['diagnostics']['OpenRouter']['last_error'])
   self.assertNotIn('sensitive-text',json.dumps(s))
 def test_openrouter_rotates_only_after_scoped_failure_and_minute_limit(self):
  import io,json
  self.post('toggle',running=True)
  error=z.urllib.error.HTTPError('https://openrouter.ai/api/v1/chat/completions',429,'limit',None,io.BytesIO(json.dumps({'error':{'message':'Provider returned error','metadata':{'raw':'Upstream rate limited'}}}).encode()))
  env={'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',side_effect=error) as call:
   with self.assertRaises(z.ProviderError):z.ask_openrouter('public test',True)
   self.assertEqual(json.loads(call.call_args.args[0].data)['model'],z.OPENROUTER_MODELS[0])
   s=self.get()['providers']['openrouter']
   self.assertEqual(s['cooldown'],0)
   self.assertEqual(s['next_model'],z.OPENROUTER_MODELS[1])
   first=next(r for r in s['models'] if r['model']==z.OPENROUTER_MODELS[0])
   self.assertGreaterEqual(first['cooldown'],299)
   self.assertEqual(first['attempts'],1)
   with self.assertRaises(z.Stop):z.ask_openrouter('public test',True)
   self.assertEqual(call.call_count,1)
  with z.db(True) as c:
   c.execute('UPDATE zero_openrouter_calls SET ts=ts-120')
   c.execute('UPDATE zero_calls SET ts=ts-120')
  result={'model':z.OPENROUTER_MODELS[1],'choices':[{'message':{'content':'{}'}}],'usage':{'cost':0}}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   self.assertEqual(z.ask_openrouter('public test',True),{})
   payload=json.loads(call.call_args.args[0].data)
   self.assertEqual(payload['model'],z.OPENROUTER_MODELS[1])
   self.assertEqual(payload['provider']['max_price'],{'prompt':0,'completion':0})
   self.assertTrue(payload['provider']['zdr'])
   self.assertEqual(payload['provider']['data_collection'],'deny')
   s=self.get()['providers']['openrouter']
   self.assertEqual(s['daily'],2)
   self.assertEqual(next(r for r in s['models'] if r['model']==z.OPENROUTER_MODELS[1])['successes'],1)
   self.assertGreater(next(r for r in s['models'] if r['model']==z.OPENROUTER_MODELS[0])['cooldown'],0)
 def test_openrouter_ambiguous_limit_blocks_all_models(self):
  import io,json
  self.post('toggle',running=True)
  error=z.urllib.error.HTTPError('https://openrouter.ai/api/v1/chat/completions',429,'limit',None,io.BytesIO(b'{"error":{"message":"Rate limit exceeded"}}'))
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',side_effect=error) as call:
   with self.assertRaises(z.ProviderError):z.ask_openrouter('public test',True)
   self.assertGreaterEqual(self.get()['providers']['openrouter']['cooldown'],299)
   with z.db(True) as c:
    c.execute('UPDATE zero_openrouter_calls SET ts=ts-120')
    c.execute('UPDATE zero_calls SET ts=ts-120')
   with self.assertRaises(z.Stop):z.ask_openrouter('public test',True)
   self.assertEqual(call.call_count,1)
 def test_openrouter_all_models_cooling_or_paid_id_rejected(self):
  self.post('toggle',running=True)
  env={'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','OPENROUTER_FREE_MODELS':'paid/expensive,openrouter/free,other/example:free'}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport') as call:
   self.assertNotIn('paid/expensive',z.router_models())
   self.assertNotIn('openrouter/free',z.router_models())
   self.assertIn('other/example:free',z.router_models())
   with z.db(True) as c:
    for model in z.router_models():z.setval(c,z.router_key(model,'cooldown'),z.time.time()+600)
   self.assertGreaterEqual(self.get()['providers']['openrouter']['cooldown'],599)
   with self.assertRaises(z.Stop):z.ask_openrouter('public test',True)
   call.assert_not_called()
 def test_openrouter_free_route_and_accounting(self):
  import io,json
  self.post('toggle',running=True)
  result={'model':'example/free-model:free','choices':[{'message':{'content':'{}'}}],'usage':{'cost':0,'total_tokens':100}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   self.assertEqual(z.ask('public brief',task='routine',openrouter_prompt='public brief'),{})
   req=call.call_args.args[0];payload=json.loads(req.data)
   self.assertEqual(req.full_url,'https://openrouter.ai/api/v1/chat/completions')
   self.assertEqual(payload['model'],z.OPENROUTER_MODELS[0])
   self.assertEqual(payload['provider']['max_price'],{'prompt':0,'completion':0})
   self.assertTrue(payload['provider']['zdr'])
   self.assertEqual(payload['provider']['data_collection'],'deny')
   st=self.get()['providers']
   self.assertEqual(st['openrouter']['daily'],1)
   self.assertEqual(st['gemini']['daily'],0)
   self.assertEqual(st['last'],'OpenRouter')
   self.assertEqual(st['last_task'],'routine')
   self.assertEqual(st['reliability'][0]['successes'],1)
 def test_openrouter_work_prompt_excludes_private_memory_and_owner_inbox(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   c.execute('INSERT INTO zero_memory(role,body) VALUES(?,?)',('CEO','PRIVATE TEST MEMORY'))
   z.setval(c,'cursor','0')
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'ask_task',return_value={'summary':'Test','actions':[]}) as call:
   z.work_step()
   params=call.call_args.kwargs
   self.assertTrue(params['eligible'])
   self.assertNotIn('PRIVATE TEST MEMORY',params['openrouter_prompt'])
   self.post('ceo',body='PRIVATE OWNER MESSAGE')
   call.return_value={'summary':'Answered','actions':[],'owner_reply':'Understood.'}
   z.work_step()
   self.assertFalse(call.call_args.kwargs['eligible'])
   self.assertIsNone(call.call_args.kwargs['openrouter_prompt'])
 def test_scheduler_defers_private_inbox_and_resumes(self):
  import io,json
  self.post('toggle',running=True)
  self.post('ceo',body='PRIVATE OWNER MESSAGE TEST')
  with z.db(True) as c:
   z.setval(c,'cooldown',z.time.time()+1800)
   for i,model in enumerate(z.GROQ_MODELS):
    ts=z.time.time()-120-i
    c.execute('INSERT INTO zero_groq_calls VALUES(?,?)',(ts,z.GROQ_TOKEN_DAILY))
    if i:c.execute('INSERT INTO zero_groq_routes VALUES(?,?)',(ts,model))
  result={'model':'example/free-model:free','choices':[{'message':{'content':json.dumps({'summary':'Deferred ordinary work','actions':[]})}}],'usage':{'cost':0,'total_tokens':100}}
  env={'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   z.tick()
   self.assertEqual(call.call_count,1)
   req=call.call_args.args[0]
   self.assertIn('openrouter.ai',req.full_url)
   self.assertNotIn('PRIVATE OWNER MESSAGE TEST',req.data.decode())
   self.assertEqual(self.get()['ceo_inbox'][0]['status'],'pending')
   self.assertEqual(self.get()['providers']['last'],'OpenRouter')
   self.assertTrue(any('Private CEO inbox remains pending' in x['body'] for x in self.get()['logs']))
  with z.db(True) as c:
   z.setval(c,'cooldown','0')
   c.execute('UPDATE zero_calls SET ts=ts-120')
  response={'candidates':[{'content':{'parts':[{'text':json.dumps({'summary':'Answered','owner_reply':'Understood','actions':[]})}]}}]}
  with patch.dict(os.environ,env),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(response).encode())) as call:
   z.tick()
   self.assertEqual(call.call_count,1)
   self.assertIn('googleapis.com',call.call_args.args[0].full_url)
   self.assertEqual(self.get()['ceo_inbox'][0]['status'],'answered')
 def test_scheduler_defers_private_qa(self):
  import io,json
  self.post('toggle',running=True)
  with z.db(True) as c:
   fid=z.save_file(c,'CEO','private.txt','PRIVATE QA CONTENT. '+('Detailed complete internal material. '*30))
   reviewer=z.one(c,"SELECT reviewer FROM zero_qa WHERE artifact_id=?",(fid,))
   roles=[r['role'] for r in z.rows(c,'SELECT role FROM agents ORDER BY role')]
   z.setval(c,'cursor',roles.index(reviewer))
   z.setval(c,'cooldown',z.time.time()+1800)
   z.setval(c,'groq_cooldown',z.time.time()+1800)
  result={'model':'example/free-model:free','choices':[{'message':{'content':json.dumps({'summary':'Routine action','actions':[]})}}],'usage':{'cost':0}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   z.tick()
   self.assertEqual(call.call_count,1)
   self.assertIn('openrouter.ai',call.call_args.args[0].full_url)
   self.assertEqual(next(x for x in self.get()['quality'] if x['artifact_id']==fid)['status'],'pending')
 def test_openrouter_cost_mismatch_blocks_provider(self):
  import io,json
  self.post('toggle',running=True)
  result={'model':'example/free-model:free','choices':[{'message':{'content':'{}'}}],'usage':{'cost':0.01}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   with self.assertRaises(z.ProviderError): z.ask_openrouter('public',True)
   self.assertTrue(self.get()['providers']['openrouter']['cost_blocked'])
   with self.assertRaises(z.Stop): z.ask_openrouter('public',True)
   self.assertEqual(call.call_count,1)
 def test_openrouter_refused_for_sensitive_or_unapproved_prompts(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'cooldown',z.time.time()+1800)
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'0'}),patch.object(z,'provider_transport') as call:
   with self.assertRaises(z.Stop):z.ask('owner conversation',task='owner')
   with self.assertRaises(z.Stop):z.ask('private email',task='routine',openrouter_prompt='owner@example.com')
   call.assert_not_called()
 def test_openrouter_limits_and_opt_in(self):
  self.post('toggle',running=True)
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'0','OPENROUTER_API_KEY':'mock-or'}):
   with self.assertRaises(z.Stop):z.reserve_call(provider='openrouter')
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or'}):
   with z.db(True) as c:
    for _ in range(z.OPENROUTER_DAILY):
     c.execute('INSERT INTO zero_openrouter_calls VALUES(?)',(z.time.time()-100,))
     c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time()-100,))
   with self.assertRaises(z.Stop):z.reserve_call(provider='openrouter')
 def test_openrouter_reliability_changes_task_preference(self):
  for i in range(8):z.provider_outcome('routine','OpenRouter',False)
  for i in range(8):z.provider_outcome('routine','Groq',True)
  self.assertEqual(z.provider_order('routine',True)[0],'Groq')
 def test_openrouter_fallback_when_groq_and_gemini_cool_down(self):
  import io,json
  self.post('toggle',running=True)
  with z.db(True) as c:
   z.setval(c,'cooldown',z.time.time()+1800);z.setval(c,'groq_cooldown',z.time.time()+1800)
  result={'model':'example/free-model:free','choices':[{'message':{'content':'{}'}}],'usage':{'cost':0}}
  with patch.dict(os.environ,{'ZERO_OPENROUTER_FREE':'1','OPENROUTER_API_KEY':'mock-or','ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(json.dumps(result).encode())) as call:
   self.assertEqual(z.ask('test strategy',task='strategy',openrouter_prompt='public strategy'),{})
   self.assertEqual(call.call_count,1)
   self.assertIn('openrouter.ai',call.call_args.args[0].full_url)
 def test_groq_is_primary_and_gemini_backup(self):
  import io,json
  self.post('toggle',running=True)
  primary=lambda:io.BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}')
  backup=io.BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}')
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',side_effect=[primary(),primary(),primary(),backup]) as call:
   for i in range(3):
    self.assertEqual(z.ask('test'),{})
    req=call.call_args.args[0]
    self.assertEqual(req.full_url,'https://api.groq.com/openai/v1/chat/completions')
    self.assertEqual(req.get_header('Authorization'),'Bearer mock-groq')
    self.assertEqual(json.loads(req.data)['model'],z.GROQ_MODELS[i])
   status=self.get()['providers']
   self.assertEqual(status['primary'],'Groq')
   self.assertEqual(status['last'],'Groq')
   self.assertEqual(status['groq']['daily'],3)
   self.assertTrue(all(x['minute_busy'] for x in status['groq']['models']))
   self.assertEqual(z.ask('test'),{})
   self.assertIn('generativelanguage.googleapis.com',call.call_args.args[0].full_url)
   self.assertEqual(self.get()['daily'],4)
   self.assertEqual(self.get()['turn_interval'],20)
 def test_groq_failure_then_gemini_backup(self):
  import io
  self.post('toggle',running=True)
  err=z.urllib.error.HTTPError('https://api.groq.com/',503,'unavailable',None,None)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',side_effect=[err,io.BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}')]) as call:
   self.assertEqual(z.ask('test'),{})
   self.assertEqual(call.call_count,2)
   st=self.get()['providers']
   self.assertGreater(st['groq']['cooldown'],0)
   self.assertEqual(st['gemini']['cooldown'],0)
   self.assertEqual(st['last'],'Gemini')
 def test_primary_quota_allows_backup_but_total_limit_blocks_both(self):
  import io
  self.post('toggle',running=True)
  with z.db(True) as c:
   for j,model in enumerate(z.GROQ_MODELS):
    for i in range(z.GROQ_DAILY):
     ts=z.time.time()-100-i-j*100
     c.execute('INSERT INTO zero_groq_calls VALUES(?,?)',(ts,1000))
     if j:c.execute('INSERT INTO zero_groq_routes VALUES(?,?)',(ts,model))
     c.execute('INSERT INTO zero_calls VALUES(?)',(ts,))
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}')) as call:
   self.assertEqual(z.ask('test'),{})
   self.assertIn('generativelanguage.googleapis.com',call.call_args.args[0].full_url)
   with z.db(True) as c:
    for i in range(z.DAILY): c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time()-100,))
   with self.assertRaises(z.Stop):z.ask('test')
   self.assertEqual(call.call_count,1)
 def test_configurable_ai_budget_preserves_usage_and_permissions(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   for i in range(10):c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time()-120-i,))
  self.assertEqual(self.get()['limit'],500)
  self.assertEqual(self.get()['providers']['gemini']['limit'],220)
  self.assertEqual(self.client.post('/api/ai-budget',json={'limit':10}).status_code,401)
  for invalid in (0,501,True,10.5):
   self.assertEqual(self.post('ai-budget',limit=invalid).status_code,400)
  self.post('auto',enabled=True)
  self.assertEqual(self.post('ai-budget',limit=10).status_code,400)
  self.post('auto',enabled=False)
  self.assertEqual(self.post('ai-budget',limit=10).status_code,200)
  with self.assertRaises(z.Stop):z.reserve_call()
  self.assertEqual(self.get()['daily'],10)
  z.init()
  self.assertEqual(self.get()['limit'],10)
  self.assertEqual(self.post('ai-budget',limit=500).status_code,200)
  self.assertEqual(self.get()['daily'],10)
  z.reserve_call()
  self.assertEqual(self.get()['daily'],11)
 def test_gemini_independent_budget_keeps_other_models_available(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   for i in range(z.GEMINI_DAILY):c.execute('INSERT INTO zero_calls VALUES(?)',(z.time.time()-120-i,))
  with self.assertRaisesRegex(z.Stop,'Gemini local'):z.reserve_call()
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}):
   z.reserve_call(provider='groq',tokens=300)
  self.assertEqual(self.get()['providers']['gemini']['daily'],220)
  self.assertEqual(self.get()['daily'],221)
  with self.assertRaisesRegex(z.Stop,'Gemini local'):z.reserve_call()
 def test_existing_gemini_cooldown_uses_backup(self):
  import io
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'cooldown',z.time.time()+1800)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',return_value=io.BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}')) as call:
   self.assertEqual(z.ask('test'),{})
   self.assertEqual(call.call_count,1)
   self.assertIn('api.groq.com',call.call_args.args[0].full_url)
 def test_groq_not_enabled_by_key_alone(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'cooldown',z.time.time()+1800)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'0','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport') as call:
   with self.assertRaises(z.Stop):z.ask('test')
   call.assert_not_called()
 def test_groq_long_prompt_and_failure_limits(self):
  self.post('toggle',running=True)
  with z.db(True) as c:z.setval(c,'cooldown',z.time.time()+1800)
  err=z.urllib.error.HTTPError('https://api.groq.com/',429,'limit',{'Retry-After':'700'},None)
  with patch.dict(os.environ,{'ZERO_GROQ_FREE':'1','GROQ_API_KEY':'mock-groq'}),patch.object(z,'provider_transport',side_effect=err) as call:
   with self.assertRaises(z.Stop):z.ask('x'*30000)
   call.assert_not_called()
   with self.assertRaises(z.ProviderError):z.ask('test')
   with z.db() as c:
    self.assertGreater(float(z.setting(c,'groq_cooldown'))-z.time.time(),690)
    self.assertGreater(float(z.setting(c,'cooldown'))-z.time.time(),1700)
   with self.assertRaises(z.Stop):z.ask('test')
   self.assertEqual(call.call_count,1)
 def test_placeholder_rejected_and_revision_linked(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   fid=z.save_file(c,'Development','sample.txt','Original sample digital text optimization deliverable, comprising a professional writing polish example, structural refinement checklist, and formatting guide for freelance buyers and creators.')
  q=next(q for q in self.get()['quality'] if q['artifact_id']==fid)
  self.assertNotEqual(q['author'],q['reviewer'])
  self.assertFalse(z.qa_step('Development'))
  with patch.object(z,'ask') as call:
   z.qa_step(q['reviewer']);call.assert_not_called()
  self.assertEqual(self.get()['quality'][0]['status'],'revision required')
  with z.db(True) as c:
   self.assertIsNone(z.save_file(c,'Sales','revision.txt','stolen revision',q['id']))
   fid2=z.save_file(c,'Development','sample-v2.txt','Before: we ofer good servise. After: We offer reliable service. Checklist: verify spelling; remove repeated words; apply consistent headings.',q['id'])
  self.assertNotEqual(fid,fid2)
  q2=self.get()['quality'][0];self.assertEqual(q2['parent_id'],q['id'])
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Before and after, with checklist'} ) as call:
   z.qa_step(q2['reviewer'])
   self.assertIn('Before: we ofer',call.call_args.args[0])
  self.assertEqual(self.get()['quality'][0]['status'],'accepted')
 def test_ceo_owner_question_and_reply(self):
  self.assertEqual(self.client.post('/api/ceo',json={'body':'not authorized'}).status_code,401)
  self.post('toggle',running=True);sent=self.post('ceo',body='Alex, what is blocking our first sale?')
  self.assertEqual(sent.status_code,200)
  with z.db(True) as c:z.setval(c,'cursor','1')
  with patch.object(z,'ask',return_value={'owner_reply':'We need a verified sales channel.','summary':'Answered owner','actions':[]}) as call:
   z.work_step()
   self.assertIn('Alex, what is blocking our first sale?',call.call_args.args[0])
   self.assertIn('You are CEO',call.call_args.args[0])
  self.assertEqual(self.get()['ceo_inbox'][0]['status'],'answered')
  self.assertIn('verified sales channel',self.get()['ceo_inbox'][0]['response'])
  mid=self.post('ceo',body='Second question').json()['id']
  self.post('ceo/'+str(mid)+'/cancel')
  self.assertEqual(self.get()['ceo_inbox'][0]['status'],'cancelled')
 def test_approval_reason_history_and_reopen(self):
  with z.db(True) as c:z.perform(c,'Sales',{'kind':'approval','title':'Outreach','detail':'Need channel'})
  aid=self.get()['approvals'][0]['id']
  self.post('approval/'+str(aid),status='rejected',reason='Please name the platform first.')
  self.post('approval/'+str(aid),status='pending',reason='Will review revised proposal.')
  s=self.get()
  self.assertEqual(s['approvals'][0]['status'],'pending')
  self.assertEqual(len(s['approval_history']),2)
  self.assertIn('platform first',s['ceo_inbox'][1]['body'])
  self.assertIn('Sales',s['ceo_inbox'][1]['body'])
  self.assertIn('Will review revised proposal',s['ceo_inbox'][0]['body'])
 def test_actual_file_body_not_description(self):
  self.post('toggle',running=True)
  with patch.object(z,'ask',return_value={'summary':'File created','actions':[{'kind':'file','title':'example.txt','detail':'A description','body':'Actual contents: original text and a fully revised example.'}]}):z.work_step()
  f=self.get()['files'][0]
  self.assertIn('Actual contents',self.client.get('/api/file/'+str(f['id']),headers=self.h).text)
  self.assertNotIn('A description',self.client.get('/api/file/'+str(f['id']),headers=self.h).text)
 def test_owner_decisions_persist_in_shared_memory(self):
  with z.db(True) as c:z.perform(c,'Sales',{'kind':'approval','title':'Specific channel','detail':'Need owner decision'})
  aid=self.get()['approvals'][0]['id']
  self.post('approval/'+str(aid),status='approved',reason='Approved only the stated channel')
  s=self.get();self.assertEqual(s['approvals'][0]['status'],'approved')
  self.assertIn('Approved only the stated channel',s['memory'][0]['body'])
  self.assertEqual(s['memory'][0]['role'],'Owner')
  self.post('approval/'+str(aid),status='pending',reason='Need updated terms')
  s=self.get();self.assertEqual(s['approvals'][0]['status'],'pending')
  self.assertEqual(len(s['approval_history']),2)
  self.assertTrue(any('Approved only the stated channel' in x['body'] for x in s['memory']))
  self.post('approval/'+str(aid),status='rejected',reason='Not permitted')
  z.init();s=self.get()
  self.assertEqual(s['approvals'][0]['status'],'rejected')
  self.assertEqual(len(s['approval_history']),3)
  self.assertTrue(any('Not permitted' in x['body'] for x in s['memory']))
 def test_general_strategy_motion_creates_task_not_hire(self):
  self.post('toggle',running=True)
  with z.db(True) as c:self.assertTrue(z.propose_strategy(c,'CEO','Focus on inbound sales','Research a permitted channel','strategy'))
  with patch.object(z,'ask',return_value={'argument':'A sensible low-cost approach'}):
   for _ in range(7):z.town_step()
  with patch.object(z,'ask',return_value={'agree':True,'reason':'Useful'}):
   for _ in range(7):z.town_step()
  s=self.get();self.assertEqual(len(s['agents']),7);self.assertEqual(s['motions'][0]['status'],'passed')
  self.assertEqual(s['motions'][0]['kind'],'strategy')
  self.assertIn('Implement Town Hall',s['tasks'][0]['title'])
  self.assertEqual(s['balance'],0)
 def test_order_lifecycle_with_signed_provider_event(self):
  self.post('toggle',running=True)
  with z.db(True) as c:
   self.assertTrue(z.extension_action(c,'Sales',{'kind':'service_offer','title':'Editing service','detail':'One short piece of text, with a before and after example.','body':'A complete service specification: review the text, check grammar, preserve meaning, provide the revised document and a concise summary of changes.','price_pence':500}))
  product=self.get()['products'][0];pid=product['id'];qa=self.get()['quality'][0]
  self.assertEqual(self.post('product/'+str(pid),status='published',version=product['version']).status_code,409)
  with patch.object(z,'ask',return_value={'accept':True,'feedback':'Concrete scope and sample'}):z.qa_step(qa['reviewer'])
  self.assertEqual(self.post('product/'+str(pid),status='published',version=product['version']).status_code,200)
  self.post('store',enabled=True)
  form={'product_id':str(pid),'brief':'Please polish this original non-sensitive sentence: we makes tools.', 'consent':'yes'}
  self.assertEqual(self.client.post('/shop/enquire',data=form).status_code,404)
  self.assertEqual(self.post('business',enabled=True,seller='Seller',terms='',confirmed=True).status_code,400)
  self.assertEqual(self.post('business',enabled=True,seller='Seller contact details',terms='Scope, delivery and refund terms',confirmed=True).status_code,200)
  response=self.client.post('/shop/enquire',data=form);self.assertEqual(response.status_code,200,response.text)
  link=z.re.search(r'href="(/order/[A-Za-z0-9_-]{43})"',response.text).group(1)
  self.assertEqual(self.client.get(link).status_code,200)
  self.assertEqual(self.client.get(link+'/download').status_code,404)
  o=self.get()['orders'][0];oid=o['id'];ref=o['reference']
  self.assertEqual(o['status'],'enquiry');self.assertEqual(self.get()['balance'],0)
  quote={'action':'quote','payment_url':'https://buy.stripe.com/mockLive','payment_link':'plink_mock','confirmed':True}
  self.assertEqual(self.post('order/'+str(oid),**quote).status_code,400)
  settings={'STRIPE_RECONCILE':'1','STRIPE_READ_KEY':'rk_live_mock','STRIPE_START_EPOCH':'1','STRIPE_ORDER_WEBHOOK':'1','STRIPE_WEBHOOK_SECRET':'whsec_mock'}
  with patch.dict(os.environ,settings):
   self.assertEqual(self.post('order/'+str(oid),**quote).status_code,200)
   self.assertIn('client_reference_id='+ref,self.client.get(link).text)
   self.assertNotIn(link.split('/')[-1],self.client.get(link).text.split('client_reference_id=')[-1])
   event={'id':'evt_mock','livemode':True,'type':'checkout.session.completed','data':{'object':{'client_reference_id':ref,'id':'cs_live_mock','payment_intent':'pi_mock','payment_status':'paid','mode':'payment','livemode':True,'currency':'gbp','amount_total':500,'payment_link':'plink_mock'}}}
   def deliver(e):
    raw=z.json.dumps(e).encode();t=str(int(z.time.time()));sig=z.hmac.new(b'whsec_mock',t.encode()+b'.'+raw,z.hashlib.sha256).hexdigest()
    return self.client.post('/stripe/order-webhook',content=raw,headers={'Stripe-Signature':'t='+t+',v1='+sig})
   self.assertEqual(self.client.post('/stripe/order-webhook',content=b'{}').status_code,400)
   bad=z.json.loads(z.json.dumps(event));bad['id']='evt_wrong_amount';bad['data']['object']['amount_total']=200
   self.assertEqual(deliver(bad).status_code,200);self.assertEqual(self.get()['orders'][0]['status'],'awaiting payment')
   self.assertEqual(deliver(event).status_code,200);self.assertEqual(deliver(event).status_code,200)
   self.assertEqual(self.get()['orders'][0]['status'],'paid');self.assertEqual(self.get()['balance'],0)
   self.assertEqual(len(self.get()['tasks']),1)
   with z.db(True) as c:
    self.assertFalse(z.order_fulfill(c,'CEO',{'order_id':oid,'body':'not authorized role'}))
    self.assertTrue(z.order_fulfill(c,'Development',{'order_id':oid,'body':'Before: we makes tools. After: We make tools. Correction: subject-verb agreement. Retained the original meaning.'}))
   q=next(x for x in self.get()['quality'] if x['kind']=='order')
   self.assertEqual(self.post('order/'+str(oid),action='release',confirmed=True).status_code,409)
   with patch.object(z,'ask',return_value={'accept':True,'feedback':'Original text corrected and explained'}):z.qa_step(q['reviewer'])
   self.assertEqual(self.get()['orders'][0]['status'],'ready')
   self.assertEqual(self.post('order/'+str(oid),action='release',confirmed=True).status_code,200)
   self.assertIn('We make tools',self.client.get(link+'/download').text)
   refund={'id':'evt_refund','livemode':True,'type':'charge.refunded','data':{'object':{'payment_intent':'pi_mock'}}}
   self.assertEqual(deliver(refund).status_code,200)
   self.assertEqual(self.get()['orders'][0]['status'],'payment issue')
   self.assertEqual(self.client.get(link+'/download').status_code,404)
  self.assertEqual(self.get()['balance'],0)
 def test_order_signature_and_public_guards(self):
  self.assertEqual(self.client.get('/api/state').status_code,401)
  self.assertEqual(self.client.get('/order/'+'x'*43).status_code,404)
  raw=b'{"id":"evt_test"}';t='1000'
  sig=z.hmac.new(b'whsec_mock',t.encode()+b'.'+raw,z.hashlib.sha256).hexdigest()
  self.assertIsNotNone(z.read_stripe_event(raw,'t='+t+',v1='+sig,'whsec_mock',now=1000))
  self.assertIsNone(z.read_stripe_event(raw,'t='+t+',v1='+sig,'whsec_mock',now=2000))
  self.assertIsNone(z.read_stripe_event(raw+b' ','t='+t+',v1='+sig,'whsec_mock',now=1000))
if __name__=='__main__': unittest.main(verbosity=2)
