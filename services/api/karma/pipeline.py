import json,re,logging
from pathlib import Path
from sqlalchemy import select,func
from .db import SessionLocal
from .models import *
from .parser import DocumentParser
from .storage import get
from .config import settings
log=logging.getLogger('karma.pipeline')
FRAMEWORK=json.loads(Path(__file__).with_name('framework.json').read_text())

def emit(db,run,kind,stage,message,progress):
    n=db.scalar(select(func.max(Event.sequence)).where(Event.run_id==run.id)) or 0
    run.stage=stage;run.progress=progress
    db.add(Event(run_id=run.id,sequence=n+1,event_type=kind,stage=stage,message=message,progress=progress));db.commit()

def candidate(text,keywords):
    # Avoid treating a table of contents as substantive evidence.
    if 'TABLE OF CONTENTS' in text.upper() or sum(1 for l in text.splitlines() if 'CHAPTER' in l.upper())>3:return None
    for keyword in keywords:
        hit=re.search(re.escape(keyword),text,re.I)
        if hit:
            start=max(0,hit.start()-180);end=min(len(text),hit.end()+550)
            return start,end,text[start:end]
    return None

def identity(pages):
    # Generic cover-title extraction, not a project-specific demo record.
    first=pages[0]['text'];clean=re.sub(r'\s+',' ',first).strip()
    fields=[]
    pattern=r'(.+?Agreement)\s+between\s+(.+?)\s+and\s+(.+?)\s+for\s+(.+?)(?=\s+\d|$)'
    m=re.search(pattern,clean,re.I)
    if m:
        for name,value in zip(['agreement_type','authority','concessionaire','project_name'],m.groups()):
            fields.append({'name':name,'value':value.strip(),'page':pages[0]['number'],'quote':first,'confidence':'Needs review','method':'cover_pattern_v1'})
    text=' '.join(p['text'] for p in pages[:8]).lower()
    sector='Airport' if 'airport' in text else 'Road / Highway' if re.search(r'\b(highway|road|laning)\b',text) else 'Unconfirmed'
    jurisdiction='Delhi' if 'delhi' in text else 'Maharashtra' if 'maharashtra' in text else 'Unconfirmed'
    scope='Outside validated Phase 1 scope' if sector!='Road / Highway' or jurisdiction!='Maharashtra' else 'Road / Maharashtra — rules provisional'
    return fields,sector,jurisdiction,scope

def analyze_run(rid):
    with SessionLocal() as db:
        run=db.scalar(select(Run).where(Run.id==rid).with_for_update())
        if not run or run.status!='QUEUED':return
        run.status='RUNNING';db.commit()
        try:
            doc=db.get(Document,run.document_id)
            emit(db,run,'DOCUMENT_VALIDATED','Document parsing','Source checksum recorded; extracting page-preserved text',5)
            pages=db.scalars(select(Page).where(Page.document_id==doc.id).order_by(Page.number)).all()
            if not pages:
                parsed=DocumentParser().parse(get(doc.key),doc.filename)
                for p in parsed:db.add(Page(document_id=doc.id,**p))
                db.commit();pages=db.scalars(select(Page).where(Page.document_id==doc.id).order_by(Page.number)).all()
            if not pages:raise ValueError('No usable text could be extracted')
            emit(db,run,'DOCUMENT_PARSED','Evidence extraction',f'{len(pages)} source locations extracted; original wording retained',20)
            data=[{'number':p.number,'text':p.text} for p in pages]
            fields,sector,jurisdiction,scope=identity(data)
            for field in fields:db.add(ExtractedField(run_id=rid,**field))
            # Classification labels are rule-derived context, never claimed as quoted facts.
            emit(db,run,'PROJECT_IDENTIFIED','Project scope',f'Detected {sector}; {jurisdiction}. {scope}. Confirm against original document.',25)
            if settings.llm_enabled:
                from .providers import CompatibleChatLLM,validate_evidence
                adapter=CompatibleChatLLM(settings.llm_base_url,settings.llm_api_key,settings.llm_model)
                run.provider_version=settings.llm_model+' / configured-compatible-endpoint'
                for i in range(0,len(data),8):
                    extraction=validate_evidence(adapter.extract(data[i:i+8]),data[i:i+8])
                    for f in extraction.fields:db.add(ExtractedField(run_id=rid,name=f.name,value=f.value,page=f.page,quote=f.quote,confidence='Needs review',method='llm_schema_validated'))
            for index,silo in enumerate(FRAMEWORK['silos']):
                count=0
                for page in pages:
                    match=candidate(page.text,silo['keywords'])
                    if not match:continue
                    start,end,quote=match
                    f=Finding(run_id=rid,silo=silo['id'],factor=silo['factor'],status='Watch',rationale=f"Candidate provision relevant to {silo['csf'].lower()}. Review the complete clause and its cross-references. Its presence does not establish actual performance or compliance.",method='keyword_clause_screen_v1')
                    db.add(f);db.flush()
                    clause_match=re.search(r'(?m)^\s*(\d+(?:\.\d+){1,4})\b',quote)
                    db.add(Citation(finding_id=f.id,page_id=page.id,clause=clause_match.group(1) if clause_match else None,quote=quote,start=start,end=end))
                    count+=1
                    if count==8:break
                db.add(Missing(run_id=rid,silo=silo['id'],name=silo['missing'],reason='The agreement describes provisions; current project-specific evidence has not been supplied or verified.',severity='Critical' if silo['id'] in ['B','D'] else 'Material',csf=silo['csf'],kpi=silo['kpi'],affected_output=silo['impact'],suggested_evidence=silo['evidence']))
                emit(db,run,'SILO_COMPLETED',silo['name'],f'{count} candidate provisions; current conditions remain unverified',30+index*7)
            from .knowledge import retrieve
            project=db.get(Project,run.project_id)
            retrieval=retrieve(db,run,sector,jurisdiction)
            emit(db,run,'KNOWLEDGE_RETRIEVED','Knowledge review',f'{retrieval} applicable knowledge excerpts retrieved' if retrieval else 'No approved, fully applicable knowledge could be retrieved; knowledge validation unavailable',82)
            for parent,child,kind in [('Readiness evidence','Construction commencement','contractual'),('Construction completion','Service commencement','operational'),('Service performance','Cash flow','financial'),('Cash flow','Debt service coverage','financial')]:
                db.add(Dependency(run_id=rid,parent=parent,child=child,relationship_type=kind,basis='Provisional analytical dependency; not a verified project-specific causal or schedule relationship'))
            db.add(Assessment(run_id=rid,contractual_status='INSUFFICIENT EVIDENCE',overall_status='INSUFFICIENT EVIDENCE',confidence='Low — uncalibrated',scope_status=scope,rationale='Automated clause screening identifies review candidates, not verified adequacy. The methodology is provisional, current project conditions are unverified, and project-specific cash flows are unavailable. No investment verdict or numerical score is supported.'))
            emit(db,run,'MISSING_DATA_IDENTIFIED','Assessment', 'Seven evidence requirements recorded; financial metrics cannot be calculated from reference documents alone',95)
            run.status='COMPLETED'
            emit(db,run,'ASSESSMENT_COMPLETED','Review ready','Evidence review is ready. All candidate findings require analyst review.',100)
        except Exception as e:
            db.rollback();run=db.get(Run,rid);run.status='FAILED'
            from .files import DocumentError
            run.error=str(e) if isinstance(e,DocumentError) else 'Analysis could not complete. Check document readability and configured processing services, then start a new run.'
            emit(db,run,'FAILED','Processing failed',run.error,run.progress)
            log.error('analysis_failed run_id=%s error_type=%s',rid,type(e).__name__)
