# Domain model

Normalized implemented tables cover Organizations, Users, Sessions, Projects, ProjectDocuments, DocumentPages, AnalysisRuns, AnalysisEvents, ExtractedFields, FieldRevisions, ClauseFindings, EvidenceCitations, MissingRequirements, DependencyEdges, FeasibilityAssessments, KnowledgeDocuments, KnowledgeChunks, KnowledgeJobs, RetrievedEvidence and AuditLogs.

```mermaid
erDiagram
    PROJECT ||--o{ PROJECT_DOCUMENT : contains
    PROJECT_DOCUMENT ||--o{ DOCUMENT_PAGE : preserves
    PROJECT_DOCUMENT ||--o{ ANALYSIS_RUN : analyzed_by
    ANALYSIS_RUN ||--o{ CLAUSE_FINDING : produces
    CLAUSE_FINDING ||--o{ EVIDENCE_CITATION : supported_by
    DOCUMENT_PAGE ||--o{ EVIDENCE_CITATION : locates
    ANALYSIS_RUN ||--o{ MISSING_REQUIREMENT : identifies
    ANALYSIS_RUN ||--|| FEASIBILITY_ASSESSMENT : records
    EXTRACTED_FIELD ||--o{ FIELD_REVISION : retains
    KNOWLEDGE_DOCUMENT ||--o{ KNOWLEDGE_CHUNK : indexes
```

The exact seven silos and provisional CSF/factor/KPI definitions live in versioned `framework.json`. Separate CSF/KPI relational authoring tables, per-silo assessment records and persistent project financial input/metric entities are not yet implemented. Configuration keeps rule weights out of code; no numerical weighting is used.

A Finding has `origin=agreement_explicit` and `assertion_type=contractual_provision`. An unknown actual condition is a MissingRequirement, never a zero or an achieved fact. Source excerpts preserve exact text and character offsets. Clause numbers are best-effort; unresolved identifiers remain explicitly unresolved.

Run knowledge snapshots preserve source IDs, checksums and reviewed metadata. Original knowledge bytes and chunks remain retained after status changes. Human corrections keep original values and append editor/time/reason records; they do not mutate the run's historical assessment.
