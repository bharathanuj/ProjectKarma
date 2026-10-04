# Analysis pipeline

1. Authenticate and check organization scope.
2. Validate upload size, signature, extension and encrypted/corrupt PDF errors. Archive paths, sizes and compression ratios are checked.
3. Persist the private original and SHA-256 checksum.
4. Create a Queued run and snapshot active knowledge metadata.
5. Submit Celery work. Emit persisted sequence-numbered events.
6. Extract PDF pages; invoke Tesseract only for pages with little embedded text. DOCX uses paragraph ordinals, never invented page numbers.
7. Detect cover identity and broad sector/jurisdiction conservatively. Classification is provisional.
8. If explicitly enabled, request schema-constrained AI fields in bounded page batches. Verify each quoted excerpt against its cited page.
9. Screen substantive text for clause candidates. Exclude obvious tables of contents. Save up to eight candidates per silo with source offsets; this cap must be expanded or replaced before exhaustive analysis claims.
10. Attach the provisional CSF/KPI evidence requirements. Contract obligations do not establish achieved conditions.
11. Retrieve reviewed applicable knowledge, preserving retrieved chunk IDs in the run.
12. Create explicitly provisional analytical dependency edges. These are not a verified critical path.
13. Abstain from unsupported feasibility conclusions and expose missing financial inputs.
14. Emit completion and allow analyst review/export.

Failure events use user-facing descriptions. Logs include run/job IDs and exception classes, not document text or raw provider payloads.

The prototype currently has an abstention decision policy, not a validated feasibility classification engine. Additional authenticated project evidence, field adjudication, complete clause/schedule segmentation and approved sector rules are required to lift that restriction.
