import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Float, ForeignKey, DateTime, JSON, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc)
class Base(DeclarativeBase): pass
class Identified:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
class Organization(Identified, Base):
    __tablename__='organizations'
    name: Mapped[str] = mapped_column(String(200))
class User(Identified, Base):
    __tablename__='users'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(30), default='analyst')
class Session(Identified, Base):
    __tablename__='sessions'
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
class Project(Identified, Base):
    __tablename__='projects'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    name: Mapped[str] = mapped_column(String(250))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Document(Identified, Base):
    __tablename__='project_documents'
    project_id: Mapped[str] = mapped_column(ForeignKey('projects.id'), index=True)
    filename: Mapped[str] = mapped_column(String(250))
    key: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64))
    media_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Page(Identified, Base):
    __tablename__='document_pages'
    document_id: Mapped[str] = mapped_column(ForeignKey('project_documents.id'), index=True)
    number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(40))
    __table_args__=(UniqueConstraint('document_id','number'),)
class Run(Identified, Base):
    __tablename__='analysis_runs'
    project_id: Mapped[str] = mapped_column(ForeignKey('projects.id'), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('project_documents.id'))
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    status: Mapped[str] = mapped_column(String(40), default='QUEUED')
    stage: Mapped[str] = mapped_column(String(100), default='Queued')
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str|None] = mapped_column(Text, nullable=True)
    checksum: Mapped[str] = mapped_column(String(64))
    rules_version: Mapped[str] = mapped_column(String(50), default='provisional-0.1')
    provider_version: Mapped[str] = mapped_column(String(200), default='deterministic-clause-screen-v1')
    template_version: Mapped[str] = mapped_column(String(40), default='evidence-extraction-v1')
    knowledge_snapshot: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Event(Identified, Base):
    __tablename__='analysis_events'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(60))
    stage: Mapped[str] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text)
    progress: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__=(UniqueConstraint('run_id','sequence'),)
class Finding(Identified, Base):
    __tablename__='clause_findings'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    silo: Mapped[str] = mapped_column(String(1))
    factor: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(40), default='Watch')
    assertion_type: Mapped[str] = mapped_column(String(50), default='contractual_provision')
    origin: Mapped[str] = mapped_column(String(50), default='agreement_explicit')
    rationale: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(100))
class Citation(Identified, Base):
    __tablename__='evidence_citations'
    finding_id: Mapped[str] = mapped_column(ForeignKey('clause_findings.id'), index=True)
    page_id: Mapped[str] = mapped_column(ForeignKey('document_pages.id'))
    clause: Mapped[str|None] = mapped_column(String(100), nullable=True)
    quote: Mapped[str] = mapped_column(Text)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)
class ExtractedField(Identified, Base):
    __tablename__='extracted_fields'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    value: Mapped[str] = mapped_column(Text)
    page: Mapped[int] = mapped_column(Integer)
    quote: Mapped[str] = mapped_column(Text)
    confidence: Mapped[str] = mapped_column(String(30))
    method: Mapped[str] = mapped_column(String(100))
class FieldRevision(Identified, Base):
    __tablename__='field_revisions'
    field_id: Mapped[str] = mapped_column(ForeignKey('extracted_fields.id'), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    value: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Missing(Identified, Base):
    __tablename__='missing_requirements'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    silo: Mapped[str] = mapped_column(String(1))
    name: Mapped[str] = mapped_column(String(250))
    reason: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(30))
    csf: Mapped[str] = mapped_column(String(200))
    kpi: Mapped[str] = mapped_column(String(250))
    affected_output: Mapped[str] = mapped_column(String(250))
    suggested_evidence: Mapped[str] = mapped_column(Text)
class Dependency(Identified, Base):
    __tablename__='dependency_edges'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'), index=True)
    parent: Mapped[str] = mapped_column(String(200))
    child: Mapped[str] = mapped_column(String(200))
    relationship_type: Mapped[str] = mapped_column(String(40))
    evidence_finding_id: Mapped[str|None] = mapped_column(ForeignKey('clause_findings.id'),nullable=True)
    basis: Mapped[str] = mapped_column(Text)
class Assessment(Identified, Base):
    __tablename__='feasibility_assessments'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'),unique=True)
    contractual_status: Mapped[str] = mapped_column(String(50))
    overall_status: Mapped[str] = mapped_column(String(50))
    confidence: Mapped[str] = mapped_column(String(30))
    scope_status: Mapped[str] = mapped_column(String(100))
    rationale: Mapped[str] = mapped_column(Text)
class KnowledgeDocument(Identified, Base):
    __tablename__='knowledge_documents'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'),index=True)
    title: Mapped[str] = mapped_column(Text)
    filename: Mapped[str] = mapped_column(Text)
    key: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(30),default='PENDING_REVIEW')
    metadata_json: Mapped[dict] = mapped_column(JSON,default=dict)
    issues: Mapped[list] = mapped_column(JSON,default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class KnowledgeChunk(Identified, Base):
    __tablename__='knowledge_chunks'
    document_id: Mapped[str] = mapped_column(ForeignKey('knowledge_documents.id'),index=True)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
class KnowledgePage(Base):
    __tablename__ = 'knowledge_pages'
    document_id: Mapped[str] = mapped_column(ForeignKey('knowledge_documents.id'), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True)
    original_text: Mapped[str] = mapped_column(Text)
    english_text: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(30))
    languages: Mapped[str] = mapped_column(Text)

class KnowledgeJob(Identified, Base):
    __tablename__='knowledge_jobs'
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'),index=True)
    key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40),default='QUEUED')
    summary: Mapped[dict] = mapped_column(JSON,default=dict)
class RetrievedEvidence(Identified, Base):
    __tablename__='retrieved_evidence'
    run_id: Mapped[str] = mapped_column(ForeignKey('analysis_runs.id'),index=True)
    chunk_id: Mapped[str] = mapped_column(ForeignKey('knowledge_chunks.id'))
    query: Mapped[str] = mapped_column(Text)
    rank: Mapped[float] = mapped_column(Float)
class Audit(Identified, Base):
    __tablename__='audit_logs'
    org_id: Mapped[str] = mapped_column(String(36),index=True)
    user_id: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(100))
    target_id: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
