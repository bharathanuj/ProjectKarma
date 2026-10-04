import hashlib, secrets, hmac
from datetime import datetime, timezone, timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from .models import User, Session, Organization
from .db import db_session
from .config import settings

def hash_password(password):
    salt=secrets.token_hex(16)
    digest=hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
    return salt+':'+digest
def verify(password,stored):
    salt,digest=stored.split(':')
    return hmac.compare_digest(hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex(),digest)
def authenticate(request:Request,db=Depends(db_session)):
    token=request.cookies.get('karma_session','')
    sess=db.scalar(select(Session).where(Session.token_hash==hashlib.sha256(token.encode()).hexdigest()))
    if not sess or sess.expires.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc): raise HTTPException(401,'Please sign in')
    user=db.get(User,sess.user_id)
    if not user: raise HTTPException(401,'Please sign in')
    return user
def admin(user=Depends(authenticate)):
    if user.role!='admin': raise HTTPException(403,'Administrator access required')
    return user
def create_session(db,user):
    token=secrets.token_urlsafe(48)
    db.add(Session(user_id=user.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),expires=datetime.now(timezone.utc)+timedelta(hours=8)))
    db.commit();return token
def bootstrap(db):
    if db.scalar(select(User).limit(1)): return
    if len(settings.bootstrap_password)<12: raise RuntimeError('Set BOOTSTRAP_PASSWORD to at least 12 characters before startup')
    org=Organization(name='Project KARMA');db.add(org);db.flush()
    db.add(User(org_id=org.id,email=settings.bootstrap_email.lower(),password_hash=hash_password(settings.bootstrap_password),role='admin'));db.commit()
