import os,tempfile,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'services/api'))
work=tempfile.mkdtemp(prefix='karma-test-')
os.environ.update(DATABASE_URL='sqlite:///'+work+'/test.db',STORAGE_MODE='local',STORAGE_DIR=work+'/objects',TASK_MODE='test',BOOTSTRAP_PASSWORD='test-only-password-123')
import pytest
from karma.db import engine,SessionLocal
from karma.models import Base
from fastapi.testclient import TestClient
from karma.main import app
@pytest.fixture
def client():
    Base.metadata.drop_all(engine);Base.metadata.create_all(engine)
    with TestClient(app) as c:
        c.headers['origin']='http://localhost:8080'
        yield c
@pytest.fixture
def signed(client):
    r=client.post('/api/v1/login',json={'email':'admin@karma.local','password':'test-only-password-123'})
    assert r.status_code==200
    return client
