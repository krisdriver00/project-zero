import os, sqlite3, json, urllib.request, threading, time, hmac
from flask import Flask, request, jsonify, render_template_string
app=Flask(__name__)
DB=os.getenv('DB_PATH','zero.db'); TOKEN=os.getenv('OWNER_TOKEN',''); lock=threading.Lock()
roles=['CEO','Finance','Research','Development','Marketing','Sales','Operations']
def db():
 c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, amount INTEGER NOT NULL, note TEXT NOT NULL, created DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, role TEXT, body TEXT, created DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT); INSERT OR IGNORE INTO settings VALUES("running","0");')
with db() as c:
 c.executescript("CREATE TABLE IF NOT EXISTS agents(role TEXT PRIMARY KEY); CREATE TABLE IF NOT EXISTS motions(id INTEGER PRIMARY KEY, proposer TEXT, role TEXT, reason TEXT, status TEXT DEFAULT 'open', created DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS votes(motion INTEGER, role TEXT, agree INTEGER, reason TEXT, PRIMARY KEY(motion,role)); CREATE TABLE IF NOT EXISTS electorate(motion INTEGER, role TEXT, PRIMARY KEY(motion,role));")
 c.executemany('INSERT OR IGNORE INTO agents VALUES(?)',[(r,) for r in roles])
def ask(prompt):
 req=urllib.request.Request(os.getenv('AI_URL','https://api.openai.com/v1/chat/completions'),data=json.dumps({'model':os.environ['AI_MODEL'],'messages':[{'role':'user','content':prompt}],'max_tokens':600}).encode(),headers={'Authorization':'Bearer '+os.environ['AI_KEY'],'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=60) as r: return json.load(r)['choices'][0]['message']['content']
def propose(proposer,role,reason):
 role=role.strip()[:60]; reason=reason.strip()[:2000]
 if not role or not reason: return
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  if c.execute('SELECT 1 FROM agents WHERE lower(role)=lower(?)',(role,)).fetchone() or c.execute('SELECT 1 FROM motions WHERE lower(role)=lower(?) AND status="open"',(role,)).fetchone(): return
  m=c.execute('INSERT INTO motions(proposer,role,reason) VALUES(?,?,?)',(proposer,role,reason)).lastrowid
  c.execute('INSERT INTO electorate SELECT ?,role FROM agents',(m,))
def meeting():
 with db() as c: motions=[dict(r) for r in c.execute('SELECT * FROM motions WHERE status="open"')]
 for m in motions:
  with db() as c: voters=[r[0] for r in c.execute('SELECT role FROM electorate WHERE motion=? AND role NOT IN (SELECT role FROM votes WHERE motion=?)',(m['id'],m['id']))]
  for voter in voters:
   if not state()['running']: return
   try:
    answer=json.loads(ask('You are '+voter+'. Independently debate this hiring motion: '+json.dumps(m)+'. Current cleared balance pennies: '+str(state()['balance'])+'. No debt or new paid commitments. Hiring adds a role only, not paid resources. Return JSON only: {"agree":true or false,"reason":"your argument"}'))
    if type(answer['agree']) is not bool or not isinstance(answer['reason'],str): return
   except Exception: return
   with db() as c: c.execute('INSERT OR IGNORE INTO votes VALUES(?,?,?,?)',(m['id'],voter,int(answer['agree']),answer['reason'][:2000]))
  with db() as c:
   c.execute('BEGIN IMMEDIATE'); n=c.execute('SELECT COUNT(*) FROM electorate WHERE motion=?',(m['id'],)).fetchone()[0]; count,yes=c.execute('SELECT COUNT(*),COALESCE(SUM(agree),0) FROM votes WHERE motion=?',(m['id'],)).fetchone()
   if count==n:
    passed=yes*2>n and not c.execute('SELECT 1 FROM agents WHERE lower(role)=lower(?)',(m['role'],)).fetchone() and c.execute('SELECT COUNT(*) FROM agents').fetchone()[0]<50
    c.execute('UPDATE motions SET status=? WHERE id=?',('passed' if passed else 'rejected',m['id']))
    if passed: c.execute('INSERT INTO agents VALUES(?)',(m['role'],))
def state():
 with db() as c:
  rows=[dict(r) for r in c.execute('SELECT * FROM ledger ORDER BY id DESC')]; logs=[dict(r) for r in c.execute('SELECT * FROM logs ORDER BY id DESC LIMIT 100')]; running=c.execute('SELECT value FROM settings WHERE key="running"').fetchone()[0]=='1'
  agents=[r[0] for r in c.execute("SELECT role FROM agents")]; motions=[dict(r) for r in c.execute("SELECT * FROM motions ORDER BY id DESC")]; votes=[dict(r) for r in c.execute("SELECT * FROM votes")]
 return dict(agents=agents,motions=motions,votes=votes,ledger=rows,logs=logs,running=running,balance=sum(r['amount'] for r in rows),revenue=sum(max(0,r['amount']) for r in rows),configured=bool(os.getenv('AI_KEY') and os.getenv('AI_MODEL')))
@app.before_request
def auth():
 if not TOKEN: return 'Set OWNER_TOKEN before starting.',503
 a=request.authorization
 if not a or not hmac.compare_digest(a.password or '',TOKEN): return 'Owner login required',401,{'WWW-Authenticate':'Basic realm="Project Zero"'}
 if request.method=='POST' and request.headers.get('X-Zero')!='1': return 'Invalid request',403
@app.get('/api/state')
def getstate(): return jsonify(state())
@app.post('/api/toggle')
def toggle():
 with db() as c: c.execute('UPDATE settings SET value=? WHERE key="running"',('1' if request.json.get('running') else '0',))
 return jsonify(state())
@app.post('/api/ledger')
def ledger():
 d=request.json; amount=d.get('amount'); note=str(d.get('note','')).strip()
 if type(amount)!=int or not amount or not note: return jsonify(error='Enter integer pennies and evidence/reference'),400
 with db() as c:
  c.execute('BEGIN IMMEDIATE'); balance=c.execute('SELECT COALESCE(SUM(amount),0) FROM ledger').fetchone()[0]
  if balance+amount<0: return jsonify(error='No borrowing permitted'),400
  c.execute('INSERT INTO ledger(amount,note) VALUES(?,?)',(amount,note))
 return jsonify(state())
def cycle():
 if not lock.acquire(False): return
 try:
  for role in state()["agents"]:
   s=state()
   if not s['running'] or not s['configured']: break
   prompt=f'You are Project Zero {role}. Goal: first £25 genuine revenue, zero external funding, no debt, no deceptive or illegal activity. Reinvest only cleared funds after reserves. You have no external execution tools. Produce a concrete next deliverable or proposal, never claim actions or revenue occurred. To propose a new unpaid AI role, put HIRE: role | reason on its own line. Coordinate using recent logs. Balance in pennies: {s["balance"]}. Recent logs: '+json.dumps(s['logs'][:12])[:18000]
   try:
    req=urllib.request.Request(os.getenv('AI_URL','https://api.openai.com/v1/chat/completions'),data=json.dumps({'model':os.environ['AI_MODEL'],'messages':[{'role':'user','content':prompt}],'max_tokens':600}).encode(),headers={'Authorization':'Bearer '+os.environ['AI_KEY'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as r: body=json.load(r)['choices'][0]['message']['content']
   except Exception as e: body='Provider request failed: '+type(e).__name__+' | HTTP status: '+str(getattr(e,'code','N/A'))
   with db() as c: c.execute('INSERT INTO logs(role,body) VALUES(?,?)',(role,body))
   if body.startswith('Provider request failed'): break
   for line in body.splitlines():
    if line.startswith('HIRE:') and '|' in line:
     role_name,reason=line[5:].split('|',1); propose(role,role_name,reason)
  if state()['running'] and state()['configured']: meeting()
 finally: lock.release()
@app.post('/api/cycle')
def run():
 if not state()['configured']: return jsonify(error='AI provider not configured'),400
 if not state()['running']: return jsonify(error='Company is paused'),400
 threading.Thread(target=cycle,daemon=True).start(); return jsonify(ok=True)
@app.get('/')
def home(): return render_template_string(open(os.path.join(os.path.dirname(__file__),'index.html')).read())
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT','8080')))
