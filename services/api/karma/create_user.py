import argparse,getpass
from .db import SessionLocal
from .models import User,Organization
from .auth import hash_password
p=argparse.ArgumentParser();p.add_argument('email');p.add_argument('role',choices=['admin','analyst']);p.add_argument('organization_id');args=p.parse_args()
password=getpass.getpass('New user password: ')
if len(password)<12:raise SystemExit('Use at least 12 characters')
with SessionLocal() as db:
 if not db.get(Organization,args.organization_id):raise SystemExit('Organization does not exist')
 db.add(User(email=args.email.lower(),role=args.role,org_id=args.organization_id,password_hash=hash_password(password)));db.commit()
print('User created')
