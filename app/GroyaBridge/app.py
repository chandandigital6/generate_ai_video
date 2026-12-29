"""Private V22-A bridge. Run a SINGLE uvicorn process behind Laravel.
No live calls unless explicit environment configuration and revision approval.
"""
import os, json, time, sqlite3, threading, uuid, base64, hashlib, re, secrets, tempfile, subprocess
from pathlib import Path
from contextlib import asynccontextmanager, contextmanager
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from fastapi import FastAPI, Request as WebRequest, HTTPException
from fastapi.responses import FileResponse
from image_reference import encode_reference, ImageReferenceError

ROOT=Path(os.getenv('GROYA_DATA','./data')).resolve()
REV='v22-image-conditioned-1'
RATE=float(os.getenv('GROYA_GPU_RATE','0.00103'))
MAX_ACTIVE=int(os.getenv('GROYA_MAX_ACTIVE','1'))
DAILY=int(os.getenv('GROYA_DAILY_LIMIT','5'))
GLOBAL_DAILY=int(os.getenv('GROYA_GLOBAL_DAILY_LIMIT','20'))
TTL=240
ACTIVE=('PENDING','SUBMITTING','IN_QUEUE','IN_PROGRESS','SUBMIT_UNCONFIRMED')
TERMINAL=('COMPLETED','FAILED','EXPIRED','INVALID_OUTPUT','CANCELLED','TIMED_OUT','TIMEOUT')
STOP=threading.Event()
LOCK=threading.RLock()

def init():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'media').mkdir(mode=0o700,exist_ok=True)
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, idem TEXT NOT NULL, digest TEXT NOT NULL,
            kind TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL,
            updated_at REAL NOT NULL, payload TEXT, meta TEXT NOT NULL, remote TEXT,
            error TEXT, delay_seconds REAL, execution_seconds REAL, execution_cost_usd REAL,
            sha256 TEXT, bytes INTEGER, UNIQUE(owner,idem))''')
        c.execute("UPDATE jobs SET status='SUBMIT_UNCONFIRMED',error='Process restarted during submission; operator reconciliation required.',updated_at=? WHERE status='SUBMITTING'",(time.time(),))

@contextmanager
def db():
    c=sqlite3.connect(ROOT/'jobs.sqlite3',timeout=15)
    c.row_factory=sqlite3.Row
    try:
        with c:yield c
    finally:c.close()

def public(row):
    d={k:row[k] for k in ('id','kind','status','created_at','updated_at','error','delay_seconds','execution_seconds','execution_cost_usd','sha256','bytes')}
    d['media']='/jobs/'+row['id']+'/media' if row['status']=='COMPLETED' else None
    return d

def configured():
    return (os.getenv('GROYA_ENABLE_PAID')=='yes' and os.getenv('GROYA_APPROVED_REVISION')==REV and
            bool(re.fullmatch(r'[a-z0-9]{8,32}',os.getenv('GROYA_ENDPOINT_ID',''))) and
            bool(os.getenv('RUNPOD_API_KEY')) and len(os.getenv('GROYA_BRIDGE_TOKEN',''))>=32 and not os.getenv('GROYA_BRIDGE_TOKEN','').startswith('REPLACE_'))

def auth(request):
    expected=os.getenv('GROYA_BRIDGE_TOKEN','')
    actual=request.headers.get('Authorization','')
    if len(expected)<32 or not secrets.compare_digest(actual.encode('utf-8'),('Bearer '+expected).encode('utf-8')):
        raise HTTPException(401,'Unauthorized service')
    owner=request.headers.get('X-Groya-User','')
    if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}',owner):raise HTTPException(400,'Invalid authenticated user ID')
    return owner

def decode(s,limit):
    if not isinstance(s,str) or not s or len(s)>4*((limit+2)//3):raise ValueError('Invalid or oversized base64 media')
    try:b=base64.b64decode(s,validate=True)
    except Exception:raise ValueError('Invalid media encoding') from None
    if not 0<len(b)<=limit:raise ValueError('Media size exceeds limit')
    return b

def probe_audio(b):
    if not b.startswith(b'OggS'):raise ValueError('OGG audio required')
    try:
        with tempfile.NamedTemporaryFile(suffix='.ogg') as f:
            f.write(b);f.flush()
            r=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_entries','format=duration:stream=codec_type,codec_name','-of','json',f.name],capture_output=True,timeout=6,check=True)
            info=json.loads(r.stdout)
        duration=float(info['format']['duration']);streams=info['streams']
        if not 14.5<=duration<=15.5 or len(streams)!=1 or streams[0]['codec_type']!='audio' or streams[0]['codec_name'] not in ('opus','vorbis'):raise ValueError()
    except Exception:raise ValueError('Use a valid single-stream Opus/Vorbis OGG narration, 14.5–15.5 seconds; server requires ffprobe.') from None

def build_payload(o):
    allowed={'kind','scenes','voice','reference','duration','resolution','aspect','fps','format','preset'}
    if not isinstance(o,dict) or set(o)-allowed:raise ValueError('Unsupported option')
    fixed={'duration':15,'resolution':'720p','aspect':'9:16','fps':24,'format':'mp4','preset':'v22-a'}
    if any(type(o.get(k)) is not type(v) or o.get(k)!=v for k,v in fixed.items()):raise ValueError('Only V22-A 15s 720p 9:16 MP4 24fps is qualified')
    kind=o.get('kind')
    if kind not in ('text','image'):raise ValueError('Unsupported mode')
    scenes=o.get('scenes')
    if not isinstance(scenes,list) or len(scenes)!=3 or not all(isinstance(s,str) and 3<=len(s.strip())<=1400 and '[GROYA_AB_' not in s for s in scenes):raise ValueError('Exactly three valid scene prompts required')
    scenes=[s.strip() for s in scenes]
    b=decode(o.get('voice'),500000);probe_audio(b)
    req={'input':{'scenes':['[GROYA_AB_A] '+scenes[0],*scenes[1:]],'voice':o['voice'],'mode':'turbo'},'policy':{'ttl':TTL*1000}}
    meta={'voice_sha256':hashlib.sha256(b).hexdigest()}
    if kind=='image':
        ref=encode_reference(decode(o.get('reference'),2000000))
        # Validate complete raster, not just dimensions/chunks. Reject animation.
        from PIL import Image
        from io import BytesIO
        image=decode(ref['base64'],2000000)
        try:
            with Image.open(BytesIO(image)) as im:
                if im.size!=(ref['width'],ref['height']) or getattr(im,'n_frames',1)!=1:raise ValueError()
                im.verify()
            with Image.open(BytesIO(image)) as im:im.load()
        except Exception:raise ValueError('Invalid reference image raster') from None
        req['input']['image_reference']=ref;meta['image']={k:v for k,v in ref.items() if k!='base64'}
    elif o.get('reference') not in (None,''):raise ValueError('Reference only allowed for image mode')
    return kind,req,meta

def reserve(owner,idem,o):
    # Hash full request before validation to make network retries deterministic.
    try:digest=hashlib.sha256(json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    except (ValueError,UnicodeError,TypeError):raise HTTPException(422,'Invalid JSON values') from None
    with LOCK,db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT * FROM jobs WHERE owner=? AND idem=?',(owner,idem)).fetchone()
        if old:
            if old['digest']!=digest:raise HTTPException(409,'Idempotency key already used with different inputs')
            return public(old)
        if not configured():raise HTTPException(503,'Paid generation disabled; operator must approve the dedicated V22-A endpoint')
        placeholders=','.join('?' for _ in ACTIVE)
        if c.execute('SELECT COUNT(*) FROM jobs WHERE owner=? AND status IN ('+placeholders+')',(owner,*ACTIVE)).fetchone()[0]:raise HTTPException(409,'Existing generation or uncertain submission; do not retry as a new job')
        # Global capacity is deliberately bounded for the internal pilot.
        if c.execute('SELECT COUNT(*) FROM jobs WHERE status IN ('+placeholders+')',ACTIVE).fetchone()[0]>=MAX_ACTIVE:raise HTTPException(429,'Studio capacity reached; try again later')
        day=int(time.time()//86400)*86400
        if c.execute('SELECT COUNT(*) FROM jobs WHERE owner=? AND created_at>=?',(owner,day)).fetchone()[0]>=DAILY or c.execute('SELECT COUNT(*) FROM jobs WHERE created_at>=?',(day,)).fetchone()[0]>=GLOBAL_DAILY:
            raise HTTPException(429,'Daily pilot generation limit reached')
        try:kind,payload,meta=build_payload(o)
        except (ValueError,ImageReferenceError) as e:raise HTTPException(422,str(e)) from None
        i=uuid.uuid4().hex;now=time.time()
        c.execute('INSERT INTO jobs(id,owner,idem,digest,kind,status,created_at,updated_at,payload,meta) VALUES(?,?,?,?,?,?,?,?,?,?)',
                  (i,owner,idem,digest,kind,'PENDING',now,now,json.dumps(payload),json.dumps(meta)))
        return public(c.execute('SELECT * FROM jobs WHERE id=?',(i,)).fetchone())

def update(i,**kw):
    kw['updated_at']=time.time()
    with db() as c:c.execute('UPDATE jobs SET '+','.join(k+'=?' for k in kw)+' WHERE id=?',(*kw.values(),i))

class RemoteError(Exception):
    def __init__(self,code=0):self.code=code
def remote(route,body=None):
    if not configured():raise RemoteError()
    req=Request('https://api.runpod.ai/v2/'+os.environ['GROYA_ENDPOINT_ID']+'/'+route,
                data=json.dumps(body).encode() if body is not None else None,
                headers={'Authorization':'Bearer '+os.environ['RUNPOD_API_KEY'],'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=45) as r:
            data=r.read(25_000_001)
            if len(data)>25_000_000:raise RemoteError()
            return json.loads(data)
    except HTTPError as e:raise RemoteError(e.code) from None
    except Exception:raise RemoteError() from None

def validate_output(row,out):
    if not isinstance(out,dict) or out.get('build')!='groya-resident-v13' or out.get('worker_revision')!=REV or out.get('benchmark_arm')!='A' or out.get('mode')!='turbo' or out.get('model_source')!='host-cache':
        raise ValueError('Unexpected engine revision, preset or model source')
    meta=json.loads(row['meta']);t=out.get('timings') or {}
    if t.get('audio_sha256')!=meta['voice_sha256']:raise ValueError('Narration verification failed')
    if row['kind']=='image' and (t.get('image_reference')!=meta['image'] or not t.get('image_conditioning')):raise ValueError('Reference conditioning verification failed')
    s=out.get('preview','')
    if not isinstance(s,str) or not s.startswith('data:video/mp4;base64,'):raise ValueError('Missing MP4')
    b=decode(s.split(',',1)[1],15_000_000)
    if len(b)<16 or b[4:8]!=b'ftyp':raise ValueError('Invalid MP4')
    dest=ROOT/'media'/(row['id']+'.mp4')
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent,suffix='.mp4',delete=False) as f:
            tmp=Path(f.name);f.write(b)
        r=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_entries','format=duration:stream=codec_type,codec_name,width,height,r_frame_rate','-of','json',str(tmp)],capture_output=True,timeout=8,check=True)
        p=json.loads(r.stdout);v=[s for s in p['streams'] if s['codec_type']=='video'];a=[s for s in p['streams'] if s['codec_type']=='audio']
        if not (14.9<=float(p['format']['duration'])<=15.1 and len(v)==1 and len(a)==1 and v[0]['codec_name']=='h264' and v[0]['width']==720 and v[0]['height']==1280 and v[0]['r_frame_rate']=='24/1' and a[0]['codec_name']=='aac'):
            raise ValueError('Unexpected output media characteristics')
        os.replace(tmp,dest)
    finally:
        if 'tmp' in locals():tmp.unlink(missing_ok=True)
    return {'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}

def tick():
    # Single worker process. Persist remote ID before polling; uncertain submit never auto-retries.
    if not configured():return
    with LOCK,db() as c:
        r=c.execute("SELECT * FROM jobs WHERE status='PENDING' ORDER BY created_at LIMIT 1").fetchone()
        if r:c.execute("UPDATE jobs SET status='SUBMITTING',updated_at=? WHERE id=?",(time.time(),r['id']))
    if r:
        try:
            a=remote('run',json.loads(r['payload']));rid=a.get('id') if isinstance(a,dict) else None
            if not isinstance(rid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{4,128}',rid):raise RemoteError()
            update(r['id'],status='IN_QUEUE',remote=rid,payload=None)
        except RemoteError as e:
            update(r['id'],status='FAILED' if e.code in (400,401,403,404,422) else 'SUBMIT_UNCONFIRMED',payload=None,error='RunPod rejected submission' if e.code in (400,401,403,404,422) else 'Submission uncertain; operator must reconcile. No retry.')
    with db() as c:rows=c.execute("SELECT * FROM jobs WHERE status IN ('IN_QUEUE','IN_PROGRESS')").fetchall()
    for row in rows:
        try:a=remote('status/'+row['remote'])
        except RemoteError as e:
            if e.code==404 and time.time()-row['created_at']>=TTL+60:update(row['id'],status='EXPIRED',error='Remote job no longer retained; no retry')
            continue
        st=a.get('status') if isinstance(a,dict) else None
        if st not in ('IN_QUEUE','IN_PROGRESS',*TERMINAL):continue
        try:delay=max(0,float(a.get('delayTime',0)))/1000;exe=max(0,float(a.get('executionTime',0)))/1000
        except (ValueError,TypeError):delay=exe=0
        fields={'status':st,'delay_seconds':round(delay,3),'execution_seconds':round(exe,3),'execution_cost_usd':round(exe*RATE,6)}
        if st=='COMPLETED':
            try:fields.update(validate_output(row,a.get('output')))
            except Exception:fields.update(status='INVALID_OUTPUT',error='Output failed revision, conditioning or media validation; operator review required.')
        elif st in TERMINAL:fields['error']='Worker did not complete; no automatic retry.'
        update(row['id'],**fields)

def loop():
    while not STOP.is_set():
        try:tick()
        except Exception:print('Bridge tick failed; inspect service configuration',flush=True)
        STOP.wait(2)

@asynccontextmanager
async def lifespan(app):
    init();STOP.clear();t=threading.Thread(target=loop,daemon=True);t.start()
    yield
    STOP.set();t.join(timeout=5)

app=FastAPI(title='Groya V22-A private engine bridge',version='0.2.0',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

@app.get('/health')
def health(request:WebRequest):
    auth(request);return {'service':'groya-v22-a','paid_enabled':configured(),'revision':REV,'capacity':MAX_ACTIVE}

@app.get('/capabilities')
def capabilities(request:WebRequest):
    auth(request)
    return {'api_version':'1.0','engine':'v22-a','revision':REV,'paid_enabled':configured(),
            'kinds':['text','image'],'preset':'v22-a','duration':15,'aspect':'9:16','resolution':'720p',
            'width':720,'height':1280,'fps':24,'format':'mp4',
            'native':{'width':384,'height':672,'fps':16},
            'scenes':{'count':3,'min_chars':3,'max_chars':1400},
            'voice':{'format':'ogg','codecs':['opus','vorbis'],'max_bytes':500000,'min_seconds':14.5,'max_seconds':15.5,'required':True},
            'reference':{'mime':['image/jpeg','image/png'],'max_bytes':2000000,'min_dimension':64,'max_dimension':8192,'max_pixels':16000000,'required_for':'image'},
            'max_json_bytes':3500000,'max_active_global':MAX_ACTIVE,'max_active_per_user':1,
            'daily_limit_per_user':DAILY,'daily_limit_global':GLOBAL_DAILY,'ttl_seconds':TTL,
            'poll_interval_seconds':3,'currency':'USD','execution_rate_usd_per_second':RATE,
            'customer_billing_integrated':False,'cancellation_supported':False}

async def read_json(request):
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>3_500_000:raise HTTPException(413,'Request too large')
    try:return json.loads(body)
    except Exception:raise HTTPException(400,'Invalid JSON') from None

@app.post('/validate')
async def validate(request:WebRequest):
    auth(request)
    o=await read_json(request)
    try:kind,_,meta=build_payload(o)
    except (ValueError,ImageReferenceError) as e:raise HTTPException(422,str(e)) from None
    return {'valid':True,'kind':kind,'preset':'v22-a','voice_sha256':meta['voice_sha256'],
            'image_reference':meta.get('image'),'paid_request':False}

@app.post('/jobs',status_code=202)
async def create(request:WebRequest):
    owner=auth(request);idem=request.headers.get('Idempotency-Key','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,100}',idem):raise HTTPException(400,'Idempotency-Key required')
    return reserve(owner,idem,await read_json(request))

@app.get('/jobs/by-request')
def by_request(request:WebRequest):
    owner=auth(request);idem=request.headers.get('Idempotency-Key','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,100}',idem):raise HTTPException(400,'Idempotency-Key required')
    with db() as c:r=c.execute('SELECT * FROM jobs WHERE owner=? AND idem=?',(owner,idem)).fetchone()
    if not r:raise HTTPException(404,'No recorded job for this key')
    return public(r)

@app.get('/jobs')
def list_jobs(request:WebRequest):
    owner=auth(request)
    with db() as c:return {'jobs':[public(r) for r in c.execute('SELECT * FROM jobs WHERE owner=? ORDER BY created_at DESC LIMIT 100',(owner,))]}

def owned(owner,i):
    if not re.fullmatch(r'[a-f0-9]{32}',i):raise HTTPException(404,'Not found')
    with db() as c:r=c.execute('SELECT * FROM jobs WHERE owner=? AND id=?',(owner,i)).fetchone()
    if not r:raise HTTPException(404,'Not found')
    return r

@app.get('/jobs/{i}')
def get_job(i:str,request:WebRequest):return public(owned(auth(request),i))

@app.get('/jobs/{i}/media')
def media(i:str,request:WebRequest):
    r=owned(auth(request),i);p=ROOT/'media'/(i+'.mp4')
    if r['status']!='COMPLETED' or not p.is_file():raise HTTPException(404,'Media unavailable')
    return FileResponse(p,media_type='video/mp4',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Content-Disposition':'inline; filename="groya-'+i+'.mp4"'})

@app.get('/jobs/{i}/download')
def download(i:str,request:WebRequest):
    r=owned(auth(request),i);p=ROOT/'media'/(i+'.mp4')
    if r['status']!='COMPLETED' or not p.is_file():raise HTTPException(404,'Media unavailable')
    return FileResponse(p,media_type='video/mp4',filename='groya-'+i+'.mp4',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
