"""Operator-only recovery; run with same service environment after reviewing RunPod dashboard.
Never submits a paid job. Stop bridge before invoking to avoid races.
"""
import argparse,re,sys
import app as m
p=argparse.ArgumentParser()
p.add_argument('job_id');g=p.add_mutually_exclusive_group(required=True)
g.add_argument('--remote-id');g.add_argument('--confirmed-no-job',action='store_true')
p.add_argument('--confirm-dashboard-review',action='store_true',required=True)
a=p.parse_args()
if not re.fullmatch(r'[a-f0-9]{32}',a.job_id):sys.exit('Invalid local ID')
with m.db() as c:r=c.execute("SELECT * FROM jobs WHERE id=?",(a.job_id,)).fetchone()
if not r or r['status']!='SUBMIT_UNCONFIRMED':sys.exit('No uncertain submission for this job')
if a.confirmed_no_job:
    m.update(a.job_id,status='CANCELLED',payload=None,error='Operator confirmed no remote job after dashboard review.')
else:
    if not re.fullmatch(r'[A-Za-z0-9_-]{4,128}',a.remote_id):sys.exit('Invalid remote ID')
    with m.db() as c:
        if c.execute("SELECT 1 FROM jobs WHERE remote=?",(a.remote_id,)).fetchone():sys.exit('Remote ID already associated')
    try:out=m.remote('status/'+a.remote_id)
    except m.RemoteError:sys.exit('Could not verify remote status')
    if out.get('status') not in ('IN_QUEUE','IN_PROGRESS',*m.TERMINAL):sys.exit('Unrecognized remote state')
    m.update(a.job_id,status='IN_QUEUE',remote=a.remote_id,payload=None,error=None)
print('Reconciled; no job submitted.')
