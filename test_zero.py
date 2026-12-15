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
 def tearDown(self): self.client.__exit__(None,None,None)
 def get(self): return self.client.get('/api/state',headers=self.h).json()
 def post(self,path,**data): return self.client.post('/api/'+path,json=data,headers=self.h)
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
  s=self.get();self.assertEqual(s['tasks'][0]['status'],'done');self.post('approval/'+str(s['approvals'][0]['id']),status='approved');self.assertEqual(self.get()['approvals'][0]['status'],'approved')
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
   self.assertTrue(z.extension_action(c,'Sales',{'kind':'product','title':'<script>alert(1)</script>','detail':'Original public copy','body':'secret paid file','price_pence':500,'division_id':did}))
  p=self.get()['products'][0];pid=p['id'];self.assertEqual(self.client.get('/api/product/'+str(pid)+'/download').status_code,401)
  self.post('store',enabled=True);self.assertNotIn('Original public copy',self.client.get('/shop').text)
  self.assertEqual(self.post('product/'+str(pid),status='published',version='bad').status_code,409)
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version'],checkout='https://evil.example').status_code,400)
  self.assertEqual(self.post('product/'+str(pid),status='published',version=p['version']).status_code,200)
  page=self.client.get('/shop').text;self.assertIn('Original public copy',page);self.assertNotIn('<script>alert',page);self.assertNotIn('secret paid file',page)
  with z.db(True) as c:z.extension_action(c,'Sales',{'kind':'reprice','product_id':pid,'price_pence':600})
  self.assertNotIn('Original public copy',self.client.get('/shop').text)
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
if __name__=='__main__': unittest.main(verbosity=2)
