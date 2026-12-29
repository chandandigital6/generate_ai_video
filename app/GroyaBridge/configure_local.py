"""Configure a standalone local/staging project. No network calls; paid disabled."""
import getpass, os, re, secrets, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
laravel=root/'.env'
private=root/'storage/app/private/groya-bridge.env'
data=root/'storage/app/private/groya-video'
if not laravel.exists():
    sys.exit('First copy .env.example to .env and initialize Laravel using its normal setup.')
if private.exists():
    sys.exit('Private bridge config already exists. Review it manually; this wizard never overwrites existing credentials.')
print('Groya V22-A private service configuration. No GPU requests are sent.')
ids=input('Approved Laravel numeric user IDs (comma separated, e.g. 1; empty = deny all): ').strip()
if ids and not re.fullmatch(r'\d+(,\d+)*',ids):sys.exit('Invalid user IDs.')
endpoint=input('Dedicated V22-A RunPod endpoint ID (blank to defer): ').strip()
if endpoint and not re.fullmatch(r'[a-z0-9]{8,32}',endpoint):sys.exit('Invalid endpoint ID.')
key=getpass.getpass('RunPod API key (hidden; blank to defer): ') if endpoint else ''
if key and (not key.isascii() or not re.fullmatch(r'[A-Za-z0-9_.-]+',key)):sys.exit('Invalid key format. Configure manually in protected environment.')
secret=secrets.token_hex(32)
data.mkdir(mode=0o700,parents=True,exist_ok=True)
os.chmod(data,0o700)
private.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
# Only modify the three dedicated Groya keys. Existing APP_KEY/database settings preserved.
values={'GROYA_BRIDGE_URL':'http://127.0.0.1:8780','GROYA_BRIDGE_TOKEN':secret,'GROYA_VIDEO_BETA_USER_IDS':ids}
original=laravel.read_text()
if any(re.search(r'^'+k+r'[ \t]*=[ \t]*[^\s]+',original,re.M) for k in ('GROYA_BRIDGE_TOKEN',)):
    sys.exit('Existing Laravel bridge token found. Review configuration manually; no overwrite.')
lines=[l for l in original.splitlines() if not any(re.match(r'^'+k+r'[ \t]*=',l) for k in values)]
lines.extend(k+'='+v for k,v in values.items())
config={'GROYA_DATA':str(data),'GROYA_BRIDGE_TOKEN':secret,'GROYA_ENABLE_PAID':'no','GROYA_APPROVED_REVISION':'','GROYA_ENDPOINT_ID':endpoint,'RUNPOD_API_KEY':key,'GROYA_MAX_ACTIVE':'1','GROYA_DAILY_LIMIT':'5','GROYA_GLOBAL_DAILY_LIMIT':'20','GROYA_GPU_RATE':'0.00103'}
def private_write(path,content,exclusive=False):
    if exclusive:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w') as f:f.write(content)
    else:
        with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
            f.write(content);tmp=Path(f.name)
        os.chmod(tmp,0o600);os.replace(tmp,path)
private_write(private,''.join(k+'='+v+'\n' for k,v in config.items()),True)
private_write(laravel,'\n'.join(lines)+'\n')
print('Private bridge configured. Paid generation remains OFF. Run php artisan optimize:clear, then start_local.py.')
