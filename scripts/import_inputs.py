"""Upload the user's original files via the authenticated production API.

KARMA_PASSWORD='...' python scripts/import_inputs.py --agreement PATH --knowledge PATH
Credentials are read from environment and never printed.
"""
import argparse,os,sys,json
from pathlib import Path
import httpx
p=argparse.ArgumentParser();p.add_argument('--agreement',type=Path,required=True);p.add_argument('--knowledge',type=Path);p.add_argument('--origin',default='http://localhost:8080');p.add_argument('--name',default='Concession agreement review');args=p.parse_args()
password=os.environ.get('KARMA_PASSWORD')
if not password:raise SystemExit('Set KARMA_PASSWORD to the administrator password')
with httpx.Client(base_url=args.origin,headers={'Origin':args.origin},timeout=300) as c:
 def checked(r):r.raise_for_status();return r.json()
 checked(c.post('/api/v1/login',json={'email':os.getenv('KARMA_EMAIL','admin@karma.local'),'password':password}))
 project=checked(c.post('/api/v1/projects',json={'name':args.name}))
 with args.agreement.open('rb') as f:doc=checked(c.post('/api/v1/projects/'+project['id']+'/documents',files={'file':(args.agreement.name,f)}))
 run=checked(c.post('/api/v1/projects/'+project['id']+'/analysis',json={'document_id':doc['id']}))
 result={'project':project['id'],'analysis':run['id'],'url':args.origin+'/projects/'+project['id']}
 if args.knowledge:
  with args.knowledge.open('rb') as f:job=checked(c.post('/api/v1/knowledge/upload',files={'file':(args.knowledge.name,f)}))
  result['knowledge_job']=job['id']
 print(json.dumps(result,indent=2))
