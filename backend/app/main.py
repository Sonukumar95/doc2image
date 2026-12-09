import asyncio, hmac, logging, os, shutil, signal, tempfile, time, uuid, zipfile
from collections import deque, OrderedDict
from pathlib import Path, PurePosixPath
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from contextlib import asynccontextmanager

VERSION='0.1.0'
def number(name, default, minimum=1):
    n=int(os.getenv(name,str(default)))
    if n<minimum: raise RuntimeError(f'Invalid {name}')
    return n
MAX=number('MAX_UPLOAD_SIZE_MB',20)*1024**2
TIMEOUT=number('MAX_CONVERSION_SECONDS',120)
CONCURRENT=number('MAX_CONCURRENT_CONVERSIONS',1)
QUEUE=number('MAX_QUEUE_SIZE',2,0)
RATE=number('RATE_LIMIT_PER_MINUTE',6)
AUTH=os.getenv('PERSONAL_ACCESS_ENABLED','true').lower()=='true'
SECRET=os.getenv('PERSONAL_ACCESS_SECRET','')
ROOT=Path(tempfile.gettempdir())/'doc2image-jobs'
LO=shutil.which('soffice') or shutil.which('libreoffice')
logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO'))
class Problem(Exception):
    def __init__(self,status,code,message): self.status,self.code,self.message=status,code,message
@asynccontextmanager
async def lifespan(app):
    if AUTH and not SECRET: raise RuntimeError('Set PERSONAL_ACCESS_SECRET or explicitly disable personal access for local testing.')
    ROOT.mkdir(mode=0o700,exist_ok=True)
    for p in ROOT.glob('job-*'):
        if p.is_dir() and not p.is_symlink(): shutil.rmtree(p,ignore_errors=True)
    yield
app=FastAPI(title='Doc2Image',version=VERSION,lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
origins=[x.strip() for x in os.getenv('ALLOWED_ORIGINS','http://localhost:5173,http://localhost:4173').split(',') if x.strip()]
if '*' in origins: raise RuntimeError('CORS must list explicit origins.')
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=['GET','POST'],allow_headers=['Authorization','Content-Type'])
slots=asyncio.Semaphore(CONCURRENT)
active=0
hits=OrderedDict()
def error(status,code,message,rid):return JSONResponse({'code':code,'message':message,'request_id':rid},status_code=status,headers={'Cache-Control':'no-store'})
@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff';response.headers['Referrer-Policy']='no-referrer';response.headers['Cache-Control']='no-store';response.headers['X-Frame-Options']='DENY'
    return response
@app.get('/health')
async def health():return {'status':'ok' if LO else 'unavailable','libreoffice':bool(LO),'version':VERSION}
def check_archive(path):
    try:
        with zipfile.ZipFile(path) as z:
            entries=z.infolist(); names={i.filename for i in entries}
            if len(entries)>4000 or len(names)!=len(entries) or sum(i.file_size for i in entries)>100*1024**2:raise Problem(422,'ARCHIVE_LIMIT','Word archive exceeds safe expansion limits.')
            for i in entries:
                p=PurePosixPath(i.filename)
                if p.is_absolute() or '..' in p.parts or '\\' in i.filename or i.flag_bits&1 or (i.external_attr>>16)&0o170000==0o120000:raise Problem(422,'UNSAFE_ARCHIVE','Unsupported or unsafe Word archive.')
            if not {'[Content_Types].xml','word/document.xml'}<=names:raise Problem(415,'INVALID_DOCX','File is not a Word document.')
            for n in names:
                if n.lower().endswith('vbaproject.bin'):raise Problem(422,'MACROS','Macro-containing documents are not accepted.')
    except (zipfile.BadZipFile,RuntimeError,ValueError):raise Problem(422,'CORRUPT_DOCX','Word document is corrupted.')
def validate(path,ext):
    with path.open('rb') as f: sig=f.read(8)
    if ext=='.docx' and sig.startswith(b'PK\x03\x04'):check_archive(path)
    elif ext=='.doc' and sig==bytes.fromhex('d0cf11e0a1b11ae1'):pass
    else:raise Problem(415,'SIGNATURE','Document signature is invalid or encrypted.')
async def convert(path,work):
    profile=work/'profile'; user=profile/'user';user.mkdir(parents=True)
    (user/'registrymodifications.xcu').write_text('''<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item><item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>0</value></prop></item></oor:items>''')
    env={**os.environ,'HOME':str(work),'TMPDIR':str(work),'SAL_USE_VCLPLUGIN':'svp','http_proxy':'http://127.0.0.1:9','https_proxy':'http://127.0.0.1:9','HTTP_PROXY':'http://127.0.0.1:9','HTTPS_PROXY':'http://127.0.0.1:9','NO_PROXY':''}
    proc=await asyncio.create_subprocess_exec(LO,f'-env:UserInstallation={profile.as_uri()}','--headless','--invisible','--nologo','--nodefault','--nolockcheck','--norestore','--convert-to','pdf:writer_pdf_Export','--outdir',str(work),str(path),stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL,env=env,start_new_session=True)
    try:await asyncio.wait_for(proc.wait(),TIMEOUT)
    except (asyncio.TimeoutError,asyncio.CancelledError) as e:
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        await proc.wait()
        if isinstance(e,asyncio.CancelledError):raise
        raise Problem(504,'TIMEOUT','Word conversion timed out. Try a smaller document.')
    out=work/'document.pdf'
    if proc.returncode or not out.exists() or out.stat().st_size>100*1024**2:raise Problem(422,'CONVERSION_FAILED','Word document could not be converted. It may be encrypted or damaged.')
    data=out.read_bytes()
    if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-2048:]:raise Problem(422,'INVALID_PDF','Conversion produced an invalid PDF.')
    return data
@app.post('/api/v1/convert/word-to-pdf')
async def word(request:Request):
    global active
    rid=uuid.uuid4().hex; admitted=False
    try:
        if AUTH and (not SECRET or not hmac.compare_digest(request.headers.get('authorization','').encode(),f'Bearer {SECRET}'.encode())):raise Problem(401,'UNAUTHORIZED','Enter a valid personal access token.')
        if not LO:raise Problem(503,'UNAVAILABLE','Word conversion service is unavailable.')
        key=request.client.host if request.client else 'unknown';now=time.monotonic();q=hits.setdefault(key,deque());hits.move_to_end(key)
        while len(hits)>2048:hits.popitem(last=False)
        while q and now-q[0]>=60:q.popleft()
        if len(q)>=RATE:raise Problem(429,'RATE_LIMIT','Too many requests. Try again in a minute.')
        q.append(now)
        if active>=CONCURRENT+QUEUE:raise Problem(503,'BUSY','Word service is busy. Try again shortly.')
        active+=1;admitted=True
        length=request.headers.get('content-length')
        if length and (not length.isdecimal() or int(length)>MAX+65536):raise Problem(413,'TOO_LARGE','Document exceeds upload limit.')
        if not request.headers.get('content-type','').lower().startswith('multipart/form-data'):raise Problem(400,'INVALID_REQUEST','Expected a multipart document upload.')
        # Bound the raw body before multipart parsing, including chunked requests.
        body=bytearray()
        async for chunk in request.stream():
            if len(body)+len(chunk)>MAX+65536:raise Problem(413,'TOO_LARGE','Document exceeds upload limit.')
            body.extend(chunk)
        sent=False
        async def receive():
            nonlocal sent
            if sent:return {'type':'http.request','body':b'','more_body':False}
            sent=True;return {'type':'http.request','body':bytes(body),'more_body':False}
        bounded=Request(request.scope,receive)
        async with bounded.form(max_files=1,max_fields=0) as form:
            f=form.get('file')
            if not isinstance(f,UploadFile):raise Problem(400,'MISSING_FILE','Upload exactly one document.')
            ext=Path(f.filename or '').suffix.lower()
            if ext not in ('.doc','.docx'):raise Problem(415,'UNSUPPORTED','Only DOC and DOCX are supported.')
            if f.content_type not in (None,'application/octet-stream','application/msword','application/vnd.openxmlformats-officedocument.wordprocessingml.document','application/zip'):raise Problem(415,'MIME','Unsupported document MIME type.')
            with tempfile.TemporaryDirectory(prefix='job-',dir=ROOT) as temp:
                work=Path(temp);path=work/f'document{ext}';n=0
                with path.open('wb') as out:
                    while chunk:=await f.read(65536):
                        n+=len(chunk)
                        if n>MAX:raise Problem(413,'TOO_LARGE','Document exceeds upload limit.')
                        out.write(chunk)
                if not n:raise Problem(400,'EMPTY','Document is empty.')
                validate(path,ext);body.clear()
                async with slots:data=await convert(path,work)
                return Response(data,media_type='application/pdf',headers={'Cache-Control':'no-store','X-Request-ID':rid})
    except Problem as e:return error(e.status,e.code,e.message,rid)
    except HTTPException:return error(400,'INVALID_MULTIPART','Upload exactly one valid document.',rid)
    except Exception:
        logging.warning('Request failed: %s',rid)
        return error(500,'INTERNAL','Word conversion failed. Please retry.',rid)
    finally:
        if admitted:active-=1
