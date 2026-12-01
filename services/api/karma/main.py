import asyncio,hashlib,io,json,logging,secrets,time
from contextlib import asynccontextmanager
from datetime import datetime,timezone
from pathlib import PurePath, PurePosixPath
from fastapi import FastAPI,Depends,Form,HTTPException,UploadFile,Request,Response
from fastapi.responses import StreamingResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel,Field
from sqlalchemy import select,text
from .config import settings
from .db import SessionLocal,db_session,engine
from .models import *
from .auth import authenticate,admin,bootstrap,verify,create_session
from . import storage
from .files import validate,DocumentError,safe_members
from .tasks import analyze,knowledge,enqueue
log=logging.getLogger('karma')

@asynccontextmanager
async def lifespan(app):
    with SessionLocal() as db: bootstrap(db)
    storage.initialize()
    yield
app=FastAPI(title='Project KARMA',version='0.1.0',lifespan=lifespan)

@app.middleware('http')
async def guards(request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') != settings.public_origin:
        return Response('Request origin not permitted',403)
    try: response=await call_next(request)
    except Exception as exc:
        log.error('request_failed path=%s error_type=%s',request.url.path,type(exc).__name__)
        return Response('The request could not be completed',500)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Cache-Control']='no-store'
    response.headers['X-Frame-Options']='SAMEORIGIN'
    return response

def own_project(db,pid,user):
    p=db.get(Project,pid)
    if not p or p.org_id!=user.org_id: raise HTTPException(404,'Project not found')
    return p
def own_run(db,rid,user):
    r=db.get(Run,rid)
    if not r: raise HTTPException(404,'Analysis not found')
    own_project(db,r.project_id,user);return r
def audit(db,user,action,target): db.add(Audit(org_id=user.org_id,user_id=user.id,action=action,target_id=target))
async def read_upload(file,limit):
    data=bytearray()
    while chunk:=await file.read(1024*1024):
        data.extend(chunk)
        if len(data)>limit: raise HTTPException(413,'File exceeds the upload limit')
    return bytes(data)
class Login(BaseModel):
    email:str=Field(max_length=254)
    password:str=Field(max_length=256)
class ProjectInput(BaseModel): name:str=Field(min_length=1,max_length=250)
class AnalysisInput(BaseModel): document_id:str
class RevisionInput(BaseModel):
    value:str=Field(min_length=1,max_length=5000)
    reason:str=Field(min_length=3,max_length=2000)

@app.get('/health')
def health(): return {'status':'ok'}
@app.get('/ready')
def ready(db=Depends(db_session)):
    db.execute(text('SELECT 1'))
    if settings.task_mode=='celery' or settings.login_rate_limit_enabled:
        import redis
        redis.Redis.from_url(settings.redis_url).ping()
    if settings.storage_mode=='s3': storage.client().head_bucket(Bucket=settings.s3_bucket)
    return {'status':'ready'}
@app.post('/api/v1/login')
def login(data:Login,response:Response,db=Depends(db_session)):
    if settings.task_mode=='celery' or settings.login_rate_limit_enabled:
        import redis
        r=redis.Redis.from_url(settings.redis_url); key='login:'+hashlib.sha256(data.email.lower().encode()).hexdigest()
        attempts=r.incr(key)
        if attempts==1:r.expire(key,900)
        if attempts>10:raise HTTPException(429,'Too many attempts. Try again in 15 minutes')
    user=db.scalar(select(User).where(User.email==data.email.lower()))
    if not user or not verify(data.password,user.password_hash):raise HTTPException(401,'Email or password is incorrect')
    token=create_session(db,user)
    response.set_cookie('karma_session',token,httponly=True,samesite='strict',secure=settings.cookie_secure,max_age=28800,path='/')
    audit(db,user,'login',user.id);db.commit()
    return {'email':user.email,'role':user.role}
@app.post('/api/v1/logout')
def logout(request:Request,response:Response,user=Depends(authenticate),db=Depends(db_session)):
    token=request.cookies.get('karma_session','')
    sess=db.scalar(select(Session).where(Session.token_hash==hashlib.sha256(token.encode()).hexdigest()))
    if sess:db.delete(sess);db.commit()
    response.delete_cookie('karma_session');return {'ok':True}
@app.get('/api/v1/me')
def me(user=Depends(authenticate)):return {'email':user.email,'role':user.role,'org_id':user.org_id}
@app.get('/api/v1/projects')
def projects(user=Depends(authenticate),db=Depends(db_session)):
    return db.scalars(select(Project).where(Project.org_id==user.org_id).order_by(Project.created_at.desc())).all()
@app.post('/api/v1/projects',status_code=201)
def create_project(data:ProjectInput,user=Depends(authenticate),db=Depends(db_session)):
    p=Project(org_id=user.org_id,name=data.name.strip());db.add(p);db.flush();audit(db,user,'project_created',p.id);db.commit();return p
@app.get('/api/v1/projects/{pid}')
def project(pid:str,user=Depends(authenticate),db=Depends(db_session)):
    p=own_project(db,pid,user)
    return {'project':p,'documents':db.scalars(select(Document).where(Document.project_id==pid)).all(),'runs':db.scalars(select(Run).where(Run.project_id==pid).order_by(Run.created_at.desc())).all()}
@app.post('/api/v1/projects/{pid}/documents',status_code=201)
async def upload(pid:str,file:UploadFile,user=Depends(authenticate),db=Depends(db_session)):
    own_project(db,pid,user);data=await read_upload(file,settings.max_upload_mb*1024*1024)
    filename=PurePath(file.filename or 'agreement.pdf').name[:250]
    try:media=validate(data,filename)
    except DocumentError as e:raise HTTPException(422,str(e))
    key=f'{user.org_id}/projects/{pid}/{uid()}'
    storage.put(key,data)
    doc=Document(project_id=pid,filename=filename,key=key,checksum=hashlib.sha256(data).hexdigest(),media_type=media,size=len(data))
    db.add(doc);db.flush();audit(db,user,'document_uploaded',doc.id);db.commit();return doc
@app.get('/api/v1/documents/{did}/content')
def content(did:str,user=Depends(authenticate),db=Depends(db_session)):
    d=db.get(Document,did)
    if not d:raise HTTPException(404,'Document not found')
    own_project(db,d.project_id,user)
    audit(db,user,'document_viewed',did);db.commit()
    return Response(storage.get(d.key),media_type=d.media_type,headers={'Content-Disposition':'inline; filename="agreement.pdf"' if d.media_type=='application/pdf' else 'attachment; filename="agreement.docx"'})
@app.post('/api/v1/projects/{pid}/analysis',status_code=202)
def start(pid:str,data:AnalysisInput,user=Depends(authenticate),db=Depends(db_session)):
    own_project(db,pid,user);db.scalar(select(Project).where(Project.id==pid).with_for_update());doc=db.get(Document,data.document_id)
    if not doc or doc.project_id!=pid:raise HTTPException(404,'Document not found')
    if db.scalar(select(Run).where(Run.project_id==pid,Run.status.in_(['QUEUED','RUNNING']))): raise HTTPException(409,'An analysis is already active for this project')
    snapshot=[{'id':d.id,'checksum':d.checksum,'metadata':d.metadata_json} for d in db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.org_id==user.org_id,KnowledgeDocument.status=='ACTIVE'))]
    r=Run(project_id=pid,document_id=doc.id,user_id=user.id,checksum=doc.checksum,knowledge_snapshot=snapshot)
    db.add(r);db.flush();audit(db,user,'analysis_requested',r.id);db.commit()
    try:enqueue(analyze,r.id)
    except Exception:r.status='FAILED';r.error='Processing queue unavailable. Start a new run after recovery.';db.commit();raise HTTPException(503,r.error)
    return r
@app.get('/api/v1/analysis')
def history(user=Depends(authenticate),db=Depends(db_session)):
    return db.scalars(select(Run).join(Project).where(Project.org_id==user.org_id).order_by(Run.created_at.desc()).limit(100)).all()
@app.get('/api/v1/analysis/{rid}')
def analysis_result(rid:str,user=Depends(authenticate),db=Depends(db_session)):
    r=own_run(db,rid,user)
    findings=[]
    for f in db.scalars(select(Finding).where(Finding.run_id==rid)):
        cites=[]
        for c in db.scalars(select(Citation).where(Citation.finding_id==f.id)):
            page=db.get(Page,c.page_id);cites.append({**jsonable_encoder(c),'page':page.number})
        findings.append({**jsonable_encoder(f),'citations':cites})
    fields=[]
    for f in db.scalars(select(ExtractedField).where(ExtractedField.run_id==rid)):
        revisions=db.scalars(select(FieldRevision).where(FieldRevision.field_id==f.id).order_by(FieldRevision.created_at)).all()
        fields.append({**jsonable_encoder(f),'revisions':revisions,'effective_value':revisions[-1].value if revisions else f.value})
    return {'run':r,'document':db.get(Document,r.document_id),'fields':fields,'findings':findings,'missing':db.scalars(select(Missing).where(Missing.run_id==rid)).all(),'dependencies':db.scalars(select(Dependency).where(Dependency.run_id==rid)).all(),'assessment':db.scalar(select(Assessment).where(Assessment.run_id==rid)),'events':db.scalars(select(Event).where(Event.run_id==rid).order_by(Event.sequence)).all(),'knowledge_evidence':db.scalars(select(RetrievedEvidence).where(RetrievedEvidence.run_id==rid)).all()}
@app.get('/api/v1/analysis/{rid}/events')
async def events(rid:str,request:Request,user=Depends(authenticate),db=Depends(db_session)):
    own_run(db,rid,user)
    try: after=max(0,int(request.headers.get('last-event-id','0')))
    except ValueError:after=0
    async def stream():
        nonlocal after
        while not await request.is_disconnected():
            with SessionLocal() as s:
                run=own_run(s,rid,user)
                items=s.scalars(select(Event).where(Event.run_id==rid,Event.sequence>after).order_by(Event.sequence)).all()
                for item in items:
                    after=item.sequence
                    yield f'id: {after}\ndata: {json.dumps(jsonable_encoder(item))}\n\n'
                if run.status in ['COMPLETED','FAILED']:yield 'event: done\ndata: {}\n\n';break
            yield ': heartbeat\n\n'
            await asyncio.sleep(1)
    return StreamingResponse(stream(),media_type='text/event-stream',headers={'X-Accel-Buffering':'no'})
@app.post('/api/v1/fields/{fid}/reviews')
def review(fid:str,data:RevisionInput,user=Depends(authenticate),db=Depends(db_session)):
    f=db.get(ExtractedField,fid)
    if not f:raise HTTPException(404,'Field not found')
    own_run(db,f.run_id,user);revision=FieldRevision(field_id=fid,user_id=user.id,**data.model_dump());db.add(revision);audit(db,user,'field_reviewed',fid);db.commit();return revision
@app.get('/api/v1/analysis/{rid}/export')
def export(rid:str,user=Depends(authenticate),db=Depends(db_session)):
    result=analysis_result(rid,user,db);audit(db,user,'report_exported',rid);db.commit()
    return Response(json.dumps(jsonable_encoder(result),indent=2),media_type='application/json',headers={'Content-Disposition':f'attachment; filename="karma-{rid}.json"'})
@app.get('/api/v1/knowledge/documents')
def knowledge_documents(user=Depends(authenticate),db=Depends(db_session)):
    return db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.org_id==user.org_id).order_by(KnowledgeDocument.title)).all()
@app.post('/api/v1/knowledge/upload', status_code=202)
async def knowledge_upload(file: UploadFile, language: str = Form('auto'), user=Depends(admin), db=Depends(db_session)):
    import zipfile
    from .knowledge_processing import LANGUAGES

    if language not in {'auto', *LANGUAGES}:
        raise HTTPException(422, 'Choose a supported source language.')
    filename = PurePosixPath((file.filename or '').replace(chr(92), '/')).name
    is_pdf = filename.lower().endswith('.pdf')
    data = await read_upload(file, (50 if is_pdf else 150) * 1024 * 1024)
    try:
        if is_pdf:
            validate(data, filename)
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr(filename, data)
            data = archive.getvalue()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            safe_members(z)
    except (DocumentError, zipfile.BadZipFile) as error:
        raise HTTPException(422, str(error)) from error
    key = f'{user.org_id}/knowledge-packs/{uid()}'
    storage.put(key, data)
    use_worker = settings.knowledge_local_worker
    job = KnowledgeJob(org_id=user.org_id, key=key, summary={'local_worker':use_worker, 'language':language})
    db.add(job)
    db.flush()
    audit(db, user, 'knowledge_pack_uploaded', job.id)
    db.commit()
    if not use_worker:
        try:
            enqueue(knowledge, job.id)
        except Exception as error:
            job.status = 'FAILED'
            job.summary = {'error':'Processing queue unavailable'}
            db.commit()
            raise HTTPException(503, 'Processing queue unavailable') from error
    return job

@app.get('/api/v1/knowledge/jobs/{jid}')
def knowledge_job(jid:str,user=Depends(admin),db=Depends(db_session)):
    j=db.get(KnowledgeJob,jid)
    if not j or j.org_id!=user.org_id:raise HTTPException(404,'Job not found')
    return j
@app.get('/api/v1/knowledge/documents/{kid}/pages')
def knowledge_pages(kid: str, page: int = 1, user=Depends(authenticate), db=Depends(db_session)):
    document = db.get(KnowledgeDocument, kid)
    if not document or document.org_id != user.org_id:
        raise HTTPException(404, 'Knowledge document not found')
    from sqlalchemy import func
    last_page = db.scalar(select(func.max(KnowledgePage.number)).where(KnowledgePage.document_id == kid)) or 0
    return {'page':db.get(KnowledgePage, (kid, page)), 'last_page':last_page}


@app.get('/api/v1/knowledge/documents/{kid}/text')
def knowledge_text(kid: str, user=Depends(authenticate), db=Depends(db_session)):
    document = db.get(KnowledgeDocument, kid)
    if not document or document.org_id != user.org_id:
        raise HTTPException(404, 'Knowledge document not found')
    pages = db.scalars(select(KnowledgePage).where(KnowledgePage.document_id == kid).order_by(KnowledgePage.number)).all()
    if not pages:
        raise HTTPException(404, 'No extracted pages are available.')
    output = '\n\n'.join(f'Page {page.number}\n{page.english_text}' for page in pages)
    return Response(output, media_type='text/plain', headers={'Content-Disposition':'attachment; filename="karma-knowledge.txt"'})


@app.patch('/api/v1/knowledge/documents/{kid}')
def knowledge_edit(kid:str,data:dict,user=Depends(admin),db=Depends(db_session)):
    from .knowledge import metadata_issues
    k=db.get(KnowledgeDocument,kid)
    if not k or k.org_id!=user.org_id:raise HTTPException(404,'Knowledge document not found')
    if k.status=='ACTIVE':raise HTTPException(409,'Archive the document before changing applicability metadata')
    k.metadata_json=data;k.issues=metadata_issues(data)+[issue for issue in k.issues if 'extraction' in issue.lower() or 'indexing supports' in issue.lower()];audit(db,user,'knowledge_metadata_edited',kid);db.commit();return k
@app.post('/api/v1/knowledge/documents/{kid}/{action}')
def knowledge_status(kid:str,action:str,user=Depends(admin),db=Depends(db_session)):
    from .knowledge import metadata_issues
    k=db.get(KnowledgeDocument,kid)
    if not k or k.org_id!=user.org_id:raise HTTPException(404,'Knowledge document not found')
    if action not in ['activate','archive','reject','supersede']:raise HTTPException(404,'Unknown action')
    if action=='activate':
        issues=metadata_issues(k.metadata_json)
        if issues:raise HTTPException(422,{'message':'Complete provenance and applicability first','issues':issues})
        if any('extraction' in x.lower() or 'indexing supports' in x.lower() for x in k.issues):raise HTTPException(422,'Resolve source extraction issues before activation')
        if not db.scalar(select(KnowledgeChunk.id).where(KnowledgeChunk.document_id==kid).limit(1)):raise HTTPException(422,'No searchable text. Review or replace the source document')
    k.status={'activate':'ACTIVE','archive':'ARCHIVED','reject':'REJECTED','supersede':'SUPERSEDED'}[action]
    audit(db,user,'knowledge_'+action,kid);db.commit();return k
@app.get('/api/v1/framework')
def framework(user=Depends(authenticate)):
    from .pipeline import FRAMEWORK
    return FRAMEWORK
@app.get('/api/v1/knowledge/evidence/{eid}')
def knowledge_evidence(eid:str,user=Depends(authenticate),db=Depends(db_session)):
    e=db.get(RetrievedEvidence,eid)
    if not e:raise HTTPException(404,'Evidence not found')
    own_run(db,e.run_id,user);chunk=db.get(KnowledgeChunk,e.chunk_id);doc=db.get(KnowledgeDocument,chunk.document_id)
    return {'evidence':e,'chunk':chunk,'document':doc}
class FinanceInput(BaseModel):
    metric:str
    cashflows:list[float]=Field(default_factory=list,max_length=100)
    rate:float|None=None
    cfads:float|None=None
    debt_service:float|None=None
@app.post('/api/v1/finance/calculate')
def finance(data:FinanceInput,user=Depends(authenticate)):
    from .finance import npv,irr,dscr
    try:
        if data.metric=='NPV' and data.rate is not None:return npv(data.rate,data.cashflows)
        if data.metric=='IRR':return irr(data.cashflows)
        if data.metric=='DSCR' and data.cfads is not None and data.debt_service is not None:return dscr(data.cfads,data.debt_service)
        raise ValueError('CANNOT CALCULATE — missing required inputs or unsupported metric')
    except (ValueError,OverflowError) as e:raise HTTPException(422,str(e))

@app.get('/api/v1/knowledge/documents/{kid}/content')
def knowledge_content(kid:str,user=Depends(authenticate),db=Depends(db_session)):
    k=db.get(KnowledgeDocument,kid)
    if not k or k.org_id!=user.org_id:raise HTTPException(404,'Knowledge document not found')
    audit(db,user,'knowledge_source_viewed',kid);db.commit()
    pdf=k.filename.lower().endswith('.pdf')
    return Response(storage.get(k.key),media_type='application/pdf' if pdf else 'application/octet-stream',headers={'Content-Disposition':'inline; filename="reference.pdf"' if pdf else 'attachment; filename="reference.bin"'})
@app.get('/api/v1/analysis/{rid}/report')
def printable_report(rid:str,user=Depends(authenticate),db=Depends(db_session)):
    from .reports import html_report
    result=analysis_result(rid,user,db);audit(db,user,'printable_report_exported',rid);db.commit()
    return Response(html_report(result),media_type='text/html',headers={'Content-Disposition':f'attachment; filename="karma-review-{rid}.html"','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; sandbox"})
