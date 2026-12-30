import os, io, zipfile, shutil
os.environ['PERSONAL_ACCESS_SECRET']='test-secret'
from fastapi.testclient import TestClient
from app import main
import pytest
from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.shared import Inches
from PIL import Image
HEAD={'Authorization':'Bearer test-secret'}
@pytest.fixture
def client():
    main.hits.clear()
    with TestClient(main.app) as c:yield c

def doc_bytes():
    d=Document();d.add_heading('Synthetic document',0);d.add_paragraph('Unicode test: café — नमस्ते');d.sections[0].header.paragraphs[0].text='Header';d.sections[0].footer.paragraphs[0].text='Footer';d.add_table(rows=2,cols=2).cell(0,0).text='Table';im=io.BytesIO();Image.new('RGB',(80,40),'blue').save(im,'PNG');im.seek(0);d.add_picture(im,width=Inches(1));s=d.add_section(WD_SECTION.NEW_PAGE);s.orientation=WD_ORIENT.LANDSCAPE;s.page_width,s.page_height=s.page_height,s.page_width;d.add_paragraph('Landscape page');b=io.BytesIO();d.save(b);return b.getvalue()
def post(c,data,name='test.docx',headers=HEAD):return c.post('/api/v1/convert/word-to-pdf',files={'file':(name,data,'application/octet-stream')},headers=headers)
def test_health(client):assert client.get('/health').json()['version']==main.VERSION
def test_auth(client):assert post(client,b'x',headers={}).status_code==401
def test_invalid(client):assert post(client,b'not a doc').status_code==415
def test_empty(client):assert post(client,b'').status_code==400
def test_pdf_rejected(client):assert post(client,b'%PDF-1.7','x.pdf').status_code==415
def test_archive_traversal(client):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('../bad','x');z.writestr('[Content_Types].xml','x');z.writestr('word/document.xml','x')
    assert post(client,b.getvalue()).status_code==422
@pytest.mark.skipif(not shutil.which('soffice'),reason='LibreOffice required')
def test_real_word(client):
    r=post(client,doc_bytes());assert r.status_code==200,r.text[:200];assert r.content.startswith(b'%PDF-');assert r.headers['cache-control']=='no-store';assert not list(main.ROOT.glob('job-*'))
def test_limit(client,monkeypatch):
    monkeypatch.setattr(main,'MAX',1024);assert post(client,b'x'*1025).status_code==413

def test_malformed_multipart(client):
    r = client.post('/api/v1/convert/word-to-pdf', content=b'invalid',
                    headers={**HEAD, 'Content-Type': 'multipart/form-data'})
    assert r.status_code == 400

def test_wrong_field(client):
    r = client.post('/api/v1/convert/word-to-pdf', files={'wrong': ('test.docx', b'x')}, headers=HEAD)
    assert r.status_code == 400

def test_macro_archive(client):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('[Content_Types].xml', 'x')
        z.writestr('word/document.xml', 'x')
        z.writestr('word/vbaProject.bin', 'x')
    r = post(client, b.getvalue())
    assert r.status_code == 422
    assert r.json()['code'] == 'MACROS'

def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(main, 'RATE', 1)
    assert post(client, b'invalid').status_code == 415
    assert post(client, b'invalid').status_code == 429

def test_invalid_mime(client):
    r = client.post('/api/v1/convert/word-to-pdf', files={'file': ('test.docx', b'x', 'text/html')}, headers=HEAD)
    assert r.status_code == 415
    assert r.json()['code'] == 'MIME'
