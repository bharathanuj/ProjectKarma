import io,zipfile
from pypdf import PdfWriter
from karma.db import SessionLocal
from karma.models import Organization,Project
from karma.files import safe_members,DocumentError
import pytest

def pdf():
    w=PdfWriter();w.add_blank_page(width=100,height=100);b=io.BytesIO();w.write(b);return b.getvalue()
def test_login_upload_and_persistence(signed):
    p=signed.post('/api/v1/projects',json={'name':'Evidence project'}).json()
    u=signed.post(f"/api/v1/projects/{p['id']}/documents",files={'file':('contract.pdf',pdf(),'application/pdf')})
    assert u.status_code==201,u.text
    d=u.json()
    assert signed.get(f"/api/v1/documents/{d['id']}/content").content==pdf()
    assert len(signed.get(f"/api/v1/projects/{p['id']}").json()['documents'])==1
    r=signed.post(f"/api/v1/projects/{p['id']}/analysis",json={'document_id':d['id']})
    assert r.status_code==202
    assert signed.post(f"/api/v1/projects/{p['id']}/analysis",json={'document_id':d['id']}).status_code==409

def test_auth_and_org_isolation(client,signed):
    with SessionLocal() as db:
        o=Organization(name='Other');db.add(o);db.flush();p=Project(org_id=o.id,name='Private');db.add(p);db.commit();pid=p.id
    assert signed.get('/api/v1/projects/'+pid).status_code==404
    signed.post('/api/v1/logout')
    assert signed.get('/api/v1/projects').status_code==401

def test_forged_upload_and_origin(signed):
    p=signed.post('/api/v1/projects',json={'name':'P'}).json()
    assert signed.post(f"/api/v1/projects/{p['id']}/documents",files={'file':('bad.pdf',b'not pdf')}).status_code==422
    assert signed.post('/api/v1/projects',json={'name':'X'},headers={'origin':'https://evil.example'}).status_code==403

def test_archive_traversal():
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('../escaped.pdf',b'bad')
    with zipfile.ZipFile(b) as z:
        with pytest.raises(DocumentError):safe_members(z)

def test_analyst_cannot_admin_knowledge(signed):
    from sqlalchemy import select
    from karma.models import User
    with SessionLocal() as db:
        u=db.scalar(select(User));u.role='analyst';db.commit()
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('source.txt','text')
    assert signed.post('/api/v1/knowledge/upload',files={'file':('p.zip',b.getvalue())}).status_code==403

def test_encrypted_pdf_rejected(signed):
    w=PdfWriter();w.add_blank_page(width=100,height=100);w.encrypt('secret');b=io.BytesIO();w.write(b)
    p=signed.post('/api/v1/projects',json={'name':'Encrypted'}).json()
    r=signed.post(f"/api/v1/projects/{p['id']}/documents",files={'file':('encrypted.pdf',b.getvalue())})
    assert r.status_code==422
    assert 'password' in r.json()['detail']
