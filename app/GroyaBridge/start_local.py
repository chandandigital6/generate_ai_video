"""Start loopback private bridge; explicit paid opt-in per start. Never outputs secrets."""
import argparse, os, re, sys
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--enable-paid',action='store_true',help='Enable only after confirming exact V22-A dedicated endpoint and budget')
a=p.parse_args()
root=Path(__file__).resolve().parents[2]
path=root/'storage/app/private/groya-bridge.env'
if not path.is_file():sys.exit('Run configure_local.py first.')
for line in path.read_text().splitlines():
    if '=' in line and not line.startswith('#'):
        k,v=line.split('=',1)
        if k in {'GROYA_DATA','GROYA_BRIDGE_TOKEN','GROYA_ENABLE_PAID','GROYA_APPROVED_REVISION','GROYA_ENDPOINT_ID','RUNPOD_API_KEY','GROYA_MAX_ACTIVE','GROYA_DAILY_LIMIT','GROYA_GLOBAL_DAILY_LIMIT','GROYA_GPU_RATE'}:os.environ[k]=v
os.environ['GROYA_ENABLE_PAID']='no';os.environ['GROYA_APPROVED_REVISION']=''
if a.enable_paid:
    if not re.fullmatch(r'[a-z0-9]{8,32}',os.getenv('GROYA_ENDPOINT_ID','')) or not os.getenv('RUNPOD_API_KEY'):sys.exit('Configure endpoint and key first.')
    confirmation=input('Confirm dedicated V22-A revision v22-image-conditioned-1, owner-approved paid test budget. Type ENABLE V22-A: ')
    if confirmation!='ENABLE V22-A':sys.exit('Paid activation cancelled.')
    os.environ['GROYA_ENABLE_PAID']='yes';os.environ['GROYA_APPROVED_REVISION']='v22-image-conditioned-1'
import uvicorn
uvicorn.run('app:app',host='127.0.0.1',port=8780,workers=1)
