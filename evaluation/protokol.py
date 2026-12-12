import json,hashlib,math
from pathlib import Path as P
letters='ABCDE'
def sha(p):return hashlib.file_digest(P(p).open('rb'),'sha256').hexdigest()
def prompt(r):return 'Soru: '+r['question']+'\n'+'\n'.join(k+') '+c for k,c in zip(letters,r['choices'],strict=True))+'\nCevap:\n'
def options(enc):
 ids=[]
 for k in letters:
  a=enc('Cevap:\n');b=enc('Cevap:\n'+k);assert b[:-1]==a;ids.append(b[-1])
 assert len(set(ids))==5;return ids
def bilge(enc,msg):
 ids=[]
 for m in msg:ids+=[0]+enc(m['role']+'\n')+enc(m['content'].strip())+[1]+enc('\n')
 return ids+[0]+enc('assistant\n')
def score(rows,preds):
 gold={r['id']:r['answer'] for r in rows};assert len(preds)==len(gold)==len(rows) and {x['id'] for x in preds}==gold.keys()
 for x in preds:
  v=x['logits'];assert len(v)==5 and all(math.isfinite(n) for n in v) and x['text']==letters[v.index(max(v))]
 return sum(x['text']==gold[x['id']] for x in preds)
def lines(p):return [json.loads(x) for x in P(p).read_text().splitlines()]
def dump(p,rows):
 p=P(p);tmp=p.with_suffix('.tmp');tmp.write_text(''.join(json.dumps(x,ensure_ascii=False,allow_nan=False)+'\n' for x in rows));tmp.replace(p)
