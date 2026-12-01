import io,json,csv,zipfile,hashlib,re,logging
from datetime import date
from pathlib import PurePosixPath
from sqlalchemy import delete,select,text
from pypdf import PdfReader
from .models import *
from .db import SessionLocal
from .storage import get,put
from .files import DocumentError, safe_members
from .config import settings
log=logging.getLogger('karma.knowledge')
REQUIRED=['authority','jurisdiction','country','document_type','project_type','ppp_model','effective_from','version','source_url','mandatory_advisory_reference','applicable_silos']
def metadata_issues(meta):
    issues=[f'Missing {k}' for k in REQUIRED if not meta.get(k)]
    if not isinstance(meta.get('applicable_silos'),list) or not set(meta.get('applicable_silos',[])).issubset(set('ABCDEFG')):issues.append('applicable_silos must be a list of A–G')
    for name in ['effective_from','effective_to','publication_date']:
        if meta.get(name):
            try:date.fromisoformat(str(meta[name]))
            except ValueError:issues.append(f'Invalid {name}: use YYYY-MM-DD')
    if meta.get('source_url') and not str(meta['source_url']).startswith('https://'):issues.append('source_url must use HTTPS')
    if 'official_source' not in meta or not isinstance(meta.get('official_source'),bool):issues.append('official_source must be explicitly true or false')
    if meta.get('effective_from') and meta.get('effective_to') and meta['effective_from']>meta['effective_to']:issues.append('Effective date range is reversed')
    return issues

def ingest_job(jid, translator=None):
    with SessionLocal() as db:
        job=db.get(KnowledgeJob,jid)
        if not job or job.status not in ('QUEUED', 'RUNNING'):return
        local = bool(job.summary.get('local_worker'))
        if local != (translator is not None) or (job.status == 'RUNNING' and not local):return
        job.status='RUNNING';db.commit()
        try:
            summary = dict(job.summary)
            created = summary.get('created', 0)
            duplicates = summary.get('duplicates', 0)
            errors = list(summary.get('errors', []))
            duplicate_files = list(summary.get('duplicate_files', []))
            next_file = summary.get('next_file', 0)
            with zipfile.ZipFile(io.BytesIO(get(job.key))) as z:
                files=safe_members(z);names=z.namelist();manifest={}
                manifest_names=[n for n in names if PurePosixPath(n).name in ['manifest.json','manifest.csv']]
                if manifest_names:
                    name=manifest_names[0];raw=z.read(name).decode('utf-8-sig')
                    entries=json.loads(raw) if name.endswith('.json') else list(csv.DictReader(io.StringIO(raw)))
                    if isinstance(entries,dict):entries=entries.get('documents',[])
                    for row in entries:
                        row=dict(row)
                        for field in ['applicable_silos','keywords']:
                            if isinstance(row.get(field),str):row[field]=json.loads(row[field])
                        if isinstance(row.get('official_source'),str):row['official_source']=row['official_source'].lower()=='true'
                        manifest[row.get('filename','')]=row
                source_files = [f for f in files if PurePosixPath(f.filename).name not in ('manifest.json', 'manifest.csv')]
                for index, f in enumerate(source_files[next_file:], next_file):
                    raw = z.read(f)
                    checksum = hashlib.sha256(raw).hexdigest()
                    current_id = job.summary.get('current_document')
                    document = db.get(KnowledgeDocument, current_id) if current_id else None
                    if document is None:
                        existing = db.scalars(select(KnowledgeDocument).where(
                            KnowledgeDocument.org_id == job.org_id,
                            KnowledgeDocument.checksum == checksum,
                        )).first()
                        reprocess = (
                            local and existing is not None and existing.status == 'PENDING_REVIEW'
                            and (any('extraction' in issue.lower() for issue in existing.issues)
                                 or not db.get(KnowledgePage, (existing.id, 1)))
                        )
                        if existing is not None and not reprocess:
                            duplicates += 1
                            duplicate_files.append({'filename':f.filename,'same_bytes_as':existing.filename})
                            job.summary = {**job.summary, 'next_file':index+1, 'duplicates':duplicates, 'duplicate_files':duplicate_files}
                            db.commit()
                            continue
                        if reprocess:
                            document = existing
                            if not db.get(KnowledgePage, (document.id, 1)):
                                db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
                        else:
                            meta = manifest.get(f.filename, {})
                            key = f'{job.org_id}/knowledge/{uid()}'
                            put(key, raw)
                            document = KnowledgeDocument(org_id=job.org_id, title=meta.get('title', PurePosixPath(f.filename).stem),
                                filename=f.filename, key=key, checksum=checksum, metadata_json=meta, issues=metadata_issues(meta))
                            db.add(document)
                            db.flush()
                        if local:
                            document.issues = metadata_issues(document.metadata_json) + ['Text extraction in progress']
                            job.summary = {**job.summary, 'current_document': document.id, 'next_file': index}
                            db.commit()

                    if f.filename.lower().endswith('.pdf'):
                        try:
                            if local:
                                from .knowledge_processing import processed_pages
                                completed = set(db.scalars(select(KnowledgePage.number).where(KnowledgePage.document_id == document.id)))
                                hint = job.summary.get('language', 'auto')
                                for number, original, english, method, languages in processed_pages(
                                    raw, hint, settings.knowledge_ocr_languages, translator, completed,
                                ):
                                    db.add(KnowledgePage(document_id=document.id, number=number, original_text=original,
                                        english_text=english, method=method, languages=languages))
                                    add_chunks(db, document.id, number, english, minimum=0)
                                    job.summary = {**job.summary, 'current_page': number}
                                    db.commit()
                                document.issues = [issue for issue in document.issues if issue != 'Text extraction in progress']
                            else:
                                reader = PdfReader(io.BytesIO(raw))
                                if reader.is_encrypted:
                                    raise ValueError('Encrypted PDF')
                                for number, page in enumerate(reader.pages, 1):
                                    add_chunks(db, document.id, number, page.extract_text() or '')
                        except Exception as error:
                            if local:
                                db.rollback()
                            detail = str(error) if isinstance(error, DocumentError) else 'Check the OCR packs and local translation setup, then upload this PDF again.'
                            document.issues = metadata_issues(document.metadata_json) + [f'Text extraction incomplete. {detail}']
                            errors.append({'filename':f.filename,'error':detail})
                            log.warning('knowledge_extraction_failed job_id=%s error_type=%s', jid, type(error).__name__)
                    else:
                        document.issues = metadata_issues(document.metadata_json) + ['Reference file stored; automatic indexing supports PDF only']

                    if settings.embeddings_enabled and db.bind.dialect.name == 'postgresql':
                        from .providers import CompatibleEmbeddings
                        embedder = CompatibleEmbeddings(settings.llm_base_url, settings.llm_api_key, settings.embedding_model)
                        db.flush()
                        chunks = db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id)).all()
                        for offset in range(0, len(chunks), 32):
                            group = chunks[offset:offset+32]
                            vectors = embedder.embed([c.text for c in group])
                            for chunk, vector in zip(group, vectors):
                                db.execute(text('UPDATE knowledge_chunks SET embedding=CAST(:vector AS vector), embedding_model=:model WHERE id=:id'), {'vector':json.dumps(vector),'model':settings.embedding_model,'id':chunk.id})
                    created += 1
                    job.summary = {**job.summary, 'created':created, 'duplicates':duplicates, 'errors':errors,
                        'manifest_present':bool(manifest_names), 'duplicate_files':duplicate_files,
                        'next_file':index+1, 'current_document':None, 'current_page':None}
                    db.commit()
            job.status='COMPLETED';db.commit()
        except Exception as e:
            db.rollback();job=db.get(KnowledgeJob,jid);job.status='FAILED';job.summary={**job.summary,'error':'Knowledge pack processing failed; inspect archive and manifest'};db.commit()
            log.error('knowledge_failed job_id=%s error_type=%s',jid,type(e).__name__)

def add_chunks(db, document_id, page, content, minimum=40):
    for start in range(0, len(content), 1800):
        chunk = content[start:start+2200]
        if len(chunk.strip()) > minimum:
            db.add(KnowledgeChunk(document_id=document_id, page=page, text=chunk))

def applicable(meta,sector,jurisdiction,as_of):
    if metadata_issues(meta):return False
    # Fail closed on unknown model or unsupported applicability. No silent all-sector fallback.
    sector_ok=meta['project_type'] in [sector,'All infrastructure']
    geography_ok=meta['jurisdiction'] in [jurisdiction,'India']
    date_ok=meta['effective_from']<=as_of and (not meta.get('effective_to') or meta['effective_to']>=as_of)
    model_ok=meta['ppp_model']=='All PPP models' # specific PPP model requires reviewed project metadata in a later ruleset
    return sector_ok and geography_ok and date_ok and model_ok

def retrieve_silo(db,run,sector,jurisdiction,silo,query):
    allowed=[x['id'] for x in run.knowledge_snapshot if applicable(x['metadata'],sector,jurisdiction,run.created_at.date().isoformat()) and silo in x['metadata'].get('applicable_silos',[])]
    if not allowed:return 0
    # Recheck status to ensure revoked/superseded sources cannot enter an in-progress run.
    allowed=list(db.scalars(select(KnowledgeDocument.id).where(KnowledgeDocument.id.in_(allowed),KnowledgeDocument.status=='ACTIVE')))
    if not allowed:return 0
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy import bindparam
        sql=text("SELECT id, ts_rank(search_vector, websearch_to_tsquery('english', :query)) AS rank FROM knowledge_chunks WHERE document_id IN :ids AND search_vector @@ websearch_to_tsquery('english', :query) ORDER BY rank DESC LIMIT 12").bindparams(bindparam('ids',expanding=True))
        rows=db.execute(sql,{'ids':allowed,'query':' OR '.join(query.split())}).all()
    else:
        chunks=db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_id.in_(allowed))).all()
        rows=sorted([(c.id,float(sum(c.text.lower().count(w) for w in query.split()))) for c in chunks],key=lambda x:x[1],reverse=True)[:12]
    if settings.embeddings_enabled and db.bind.dialect.name=='postgresql':
        from .providers import CompatibleEmbeddings
        from sqlalchemy import bindparam
        vector=CompatibleEmbeddings(settings.llm_base_url,settings.llm_api_key,settings.embedding_model).embed([query])[0]
        sql=text("SELECT id FROM knowledge_chunks WHERE document_id IN :ids AND embedding IS NOT NULL AND embedding_model=:model ORDER BY embedding <=> CAST(:vector AS vector) LIMIT 12").bindparams(bindparam('ids',expanding=True))
        semantic=db.execute(sql,{'ids':allowed,'vector':json.dumps(vector),'model':settings.embedding_model}).all()
        # Reciprocal rank fusion combines lexical and semantic ranks; it is retrieval ranking, not a feasibility score.
        fused={}
        for ranking in [rows,semantic]:
            for index,row in enumerate(ranking):fused[row[0]]=fused.get(row[0],0)+1/(60+index+1)
        rows=sorted(fused.items(),key=lambda item:item[1],reverse=True)[:12]
    count=0
    for cid,rank in rows:
        if rank>0:db.add(RetrievedEvidence(run_id=run.id,chunk_id=cid,query=query,rank=float(rank)));count+=1
    return count

def retrieve(db,run,sector,jurisdiction):
    queries={'A':'project scope service need','B':'conditions precedent land clearances','C':'risk default performance security','D':'financing payments escrow','E':'construction completion engineer','F':'operations maintenance service revenue','G':'termination handback transfer expiry'}
    return sum(retrieve_silo(db,run,sector,jurisdiction,silo,query) for silo,query in queries.items())
