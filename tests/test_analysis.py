import io,json,zipfile
import pytest
from karma.finance import npv,irr,dscr
from karma.providers import Extraction,validate_evidence
from karma.knowledge import applicable,metadata_issues
from karma.pipeline import identity,candidate

def test_finance():
    assert npv(.1,[-100,110])['result']==pytest.approx(0)
    assert irr([-100,110])['result']==pytest.approx(.1)
    assert dscr(120,100)['result']==1.2
    with pytest.raises(ValueError):irr([-100,230,-132])
    with pytest.raises(ValueError):dscr(100,0)
    with pytest.raises(ValueError):npv(.1,[float('nan'),100])

def test_fabricated_citation_rejected():
    x=Extraction.model_validate({'fields':[{'name':'land','value':'80%','page':1,'quote':'80% has been acquired','assertion_type':'contractual_obligation'}]})
    with pytest.raises(ValueError):validate_evidence(x,[{'number':1,'text':'Authority shall provide land.'}])

def test_airport_scope():
    f,sector,state,scope=identity([{'number':1,'text':'Operation, Management and Development Agreement between Airports Authority of India and Delhi International Airport Private Limited for Delhi Airport 04 APRIL 2006'}])
    assert sector=='Airport' and state=='Delhi'
    assert scope=='Outside validated Phase 1 scope'
    assert f[1]['value']=='Airports Authority of India'

def test_knowledge_fail_closed():
    assert metadata_issues({})
    m={'authority':'Example','jurisdiction':'Maharashtra','country':'India','document_type':'Reference','project_type':'Road / Highway','ppp_model':'All PPP models','effective_from':'2020-01-01','effective_to':'2021-01-01','version':'1','source_url':'https://example.gov.in/doc','mandatory_advisory_reference':'reference','applicable_silos':['B'],'official_source':True}
    assert not applicable(m,'Airport','Delhi','2020-06-01')
    assert not applicable(m,'Road / Highway','Maharashtra','2026-01-01')
    assert applicable(m,'Road / Highway','Maharashtra','2020-06-01')

def test_contents_not_findings():
    assert candidate('TABLE OF CONTENTS\nConditions precedent',['conditions precedent']) is None

def test_complete_pipeline(signed,monkeypatch):
    from test_foundation import pdf
    from karma.parser import DocumentParser
    from karma.pipeline import analyze_run
    monkeypatch.setattr(DocumentParser,'parse',lambda *a:[{'number':1,'text':'SYNTHETIC FIXTURE. Authority shall provide 80% land. Conditions precedent remain obligations. Construction and maintenance shall follow standards. Termination provisions apply. Financing arrangements and performance security are required.','method':'test_fixture'}])
    p=signed.post('/api/v1/projects',json={'name':'Synthetic'}).json()
    d=signed.post(f"/api/v1/projects/{p['id']}/documents",files={'file':('synthetic.pdf',pdf())}).json()
    r=signed.post(f"/api/v1/projects/{p['id']}/analysis",json={'document_id':d['id']}).json()
    analyze_run(r['id'])
    result=signed.get('/api/v1/analysis/'+r['id']).json()
    assert result['run']['status']=='COMPLETED',result
    assert result['assessment']['overall_status']=='INSUFFICIENT EVIDENCE'
    assert len(result['missing'])==7
    assert all(f['assertion_type']=='contractual_provision' for f in result['findings'])
    assert result['events'][-1]['event_type']=='ASSESSMENT_COMPLETED'
    assert 'Current readiness evidence' in [m['name'] for m in result['missing']]
    assert signed.get('/api/v1/analysis/'+r['id']+'/export').status_code==200

def test_knowledge_archive_no_auto_activation(signed):
    from karma.knowledge import ingest_job
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('Reference.txt','reference content')
    r=signed.post('/api/v1/knowledge/upload',files={'file':('knowledge.zip',b.getvalue())})
    assert r.status_code==202,r.text
    ingest_job(r.json()['id'])
    d=signed.get('/api/v1/knowledge/documents').json()[0]
    assert d['status']=='PENDING_REVIEW'
    assert signed.post('/api/v1/knowledge/documents/'+d['id']+'/activate').status_code==422

def test_real_pdf_parser_and_citations(signed):
    from pathlib import Path
    from karma.pipeline import analyze_run
    data=(Path(__file__).parent/'fixtures/synthetic-agreement.pdf').read_bytes()
    p=signed.post('/api/v1/projects',json={'name':'Synthetic real-parser test'}).json()
    d=signed.post(f"/api/v1/projects/{p['id']}/documents",files={'file':('synthetic.pdf',data)}).json()
    run=signed.post(f"/api/v1/projects/{p['id']}/analysis",json={'document_id':d['id']}).json()
    analyze_run(run['id'])
    result=signed.get('/api/v1/analysis/'+run['id']).json()
    assert result['run']['status']=='COMPLETED'
    assert {f['silo'] for f in result['findings']}==set('ABCDEFG')
    assert result['assessment']['overall_status']=='INSUFFICIENT EVIDENCE'
    assert any('80%' in c['quote'] for f in result['findings'] for c in f['citations'])
    with signed.stream('GET','/api/v1/analysis/'+run['id']+'/events',headers={'last-event-id':'12'}) as response:
        text=response.read().decode()
        assert 'ASSESSMENT_COMPLETED' in text and 'event: done' in text
    field=result['fields'][0]
    response=signed.post('/api/v1/fields/'+field['id']+'/reviews',json={'value':'Reviewed agreement type','reason':'Checked source page'})
    assert response.status_code==200
    updated=signed.get('/api/v1/analysis/'+run['id']).json()['fields'][0]
    assert updated['value']==field['value']
    assert updated['effective_value']=='Reviewed agreement type'

def test_report_escapes_source():
    from karma.reports import html_report
    result={'run':{},'assessment':{'overall_status':'INSUFFICIENT EVIDENCE','rationale':'<script>alert(1)</script>'},'document':{},'findings':[],'missing':[]}
    out=html_report(result)
    assert '<script>' not in out
    assert '&lt;script&gt;' in out


def test_knowledge_scanned_pdf_local_worker(signed, monkeypatch):
    import io
    from pypdf import PdfWriter
    from karma.config import settings
    from karma.knowledge import ingest_job
    from karma.parser import TesseractOCR

    scan = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.write(scan)

    def read_page(ocr, source, number, work):
        assert ocr.languages == 'eng+mar'
        return 'महाराष्ट्र शासन'

    class Translator:
        def translate(self, text, language):
            assert (text, language) == ('महाराष्ट्र शासन', 'mar')
            return 'Government of Maharashtra'

    monkeypatch.setattr(settings, 'knowledge_local_worker', True)
    monkeypatch.setattr(TesseractOCR, 'read_page', read_page)
    upload = signed.post('/api/v1/knowledge/upload', data={'language':'mar'},
                         files={'file':('scan.pdf', scan.getvalue(), 'application/pdf')})
    assert upload.status_code == 202
    job = upload.json()
    assert job['status'] == 'QUEUED'
    ingest_job(job['id'], Translator())
    assert signed.get('/api/v1/knowledge/jobs/' + job['id']).json()['status'] == 'COMPLETED'
    document = signed.get('/api/v1/knowledge/documents').json()[0]
    base = '/api/v1/knowledge/documents/' + document['id']
    page = signed.get(base + '/pages').json()['page']
    assert page['method'] == 'ocr_tesseract'
    assert page['original_text'] == 'महाराष्ट्र शासन'
    assert signed.get(base + '/text').text == 'Page 1\nGovernment of Maharashtra'
