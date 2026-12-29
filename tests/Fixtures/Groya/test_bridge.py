import os,sys,tempfile,unittest,base64,json,hashlib
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[3]
FIXTURES=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'app/GroyaBridge'))
import app as m

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();m.ROOT=Path(self.tmp.name);m.init()
        self.env=patch.dict(os.environ,{'GROYA_BRIDGE_TOKEN':'a'*48,'GROYA_ENABLE_PAID':'yes','GROYA_APPROVED_REVISION':m.REV,'RUNPOD_API_KEY':'fake-test-never-sent','GROYA_ENDPOINT_ID':'testendpoint'})
        self.env.start();self.c=TestClient(m.app)
        self.h={'Authorization':'Bearer '+'a'*48,'X-Groya-User':'user1','Idempotency-Key':'test-key-0123456789'}
        self.body={'kind':'text','scenes':['Opening scene','Detail scene','Closing scene'],'voice':base64.b64encode((FIXTURES/'hindi.ogg').read_bytes()).decode(),'reference':None,'duration':15,'resolution':'720p','aspect':'9:16','fps':24,'format':'mp4','preset':'v22-a'}
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def submit(self):return self.c.post('/jobs',headers=self.h,json=self.body)
    def test_disabled_auth_and_invalid(self):
        self.assertEqual(self.c.get('/jobs').status_code,401)
        with patch.dict(os.environ,{'GROYA_ENABLE_PAID':'no'}):self.assertEqual(self.submit().status_code,503)
        self.body['resolution']='1080p';self.assertEqual(self.submit().status_code,422)
        self.assertEqual(self.c.get('/jobs',headers=self.h).json(),{'jobs':[]})
    def test_idempotency_and_isolation(self):
        r=self.submit();self.assertEqual(r.status_code,202);j=r.json()
        self.assertEqual(self.submit().json()['id'],j['id'])
        self.body['scenes'][0]='Changed';self.assertEqual(self.submit().status_code,409)
        other={**self.h,'X-Groya-User':'other'}
        self.assertEqual(self.c.get('/jobs/'+j['id'],headers=other).status_code,404)
        self.assertEqual(self.c.get('/jobs/'+j['id']+'/media',headers=other).status_code,404)
        self.assertEqual(self.c.post('/jobs',headers=other,json=self.body).status_code,429)
    def output(self,meta):
        return {'build':'groya-resident-v13','worker_revision':m.REV,'benchmark_arm':'A','mode':'turbo','model_source':'host-cache','timings':{'audio_sha256':meta['voice_sha256'],'image_reference':meta.get('image'),'image_conditioning':True},'preview':'data:video/mp4;base64,'+base64.b64encode((FIXTURES/'sample.mp4').read_bytes()).decode()}
    def test_text_finish_and_original_bytes(self):
        j=self.submit().json()
        meta={'voice_sha256':hashlib.sha256((FIXTURES/'hindi.ogg').read_bytes()).hexdigest()}
        with patch.object(m,'remote',side_effect=[{'id':'mock-job-123'},{'status':'COMPLETED','delayTime':3000,'executionTime':35000,'output':self.output(meta)}]) as remote:
            m.tick();self.assertEqual(remote.call_count,2);self.assertTrue(remote.call_args_list[0].args[1]['input']['scenes'][0].startswith('[GROYA_AB_A] '))
        data=self.c.get('/jobs/'+j['id'],headers=self.h).json();self.assertEqual(data['status'],'COMPLETED')
        b=self.c.get(data['media'],headers=self.h).content;self.assertEqual(b,(FIXTURES/'sample.mp4').read_bytes())
    def test_image_exact_and_bad_revision(self):
        self.body['kind']='image';self.body['reference']=base64.b64encode((FIXTURES/'cover.jpg').read_bytes()).decode()
        j=self.submit().json()
        with m.db() as c:r=c.execute('SELECT * FROM jobs WHERE id=?',(j['id'],)).fetchone()
        meta=json.loads(r['meta']);self.assertEqual(meta['image']['sha256'],hashlib.sha256((FIXTURES/'cover.jpg').read_bytes()).hexdigest())
        o=self.output(meta);o['worker_revision']='v25'
        with patch.object(m,'remote',side_effect=[{'id':'mock-job-123'},{'status':'COMPLETED','output':o}]):m.tick()
        self.assertEqual(self.c.get('/jobs/'+j['id'],headers=self.h).json()['status'],'INVALID_OUTPUT')
    def test_image_finish(self):
        self.body['kind']='image';self.body['reference']=base64.b64encode((FIXTURES/'cover.jpg').read_bytes()).decode()
        j=self.submit().json()
        with m.db() as c:r=c.execute('SELECT * FROM jobs WHERE id=?',(j['id'],)).fetchone()
        o=self.output(json.loads(r['meta']))
        with patch.object(m,'remote',side_effect=[{'id':'mock-job-123'},{'status':'COMPLETED','output':o}]):m.tick()
        self.assertEqual(self.c.get('/jobs/'+j['id'],headers=self.h).json()['status'],'COMPLETED')
    def test_uncertain_does_not_retry(self):
        j=self.submit().json()
        with patch.object(m,'remote',side_effect=m.RemoteError()) as remote:m.tick();m.tick();self.assertEqual(remote.call_count,1)
        self.assertEqual(self.c.get('/jobs/'+j['id'],headers=self.h).json()['status'],'SUBMIT_UNCONFIRMED')
        self.assertEqual(self.submit().json()['id'],j['id'])
    def test_capabilities_validate_no_paid(self):
        with patch.dict(os.environ,{'GROYA_ENABLE_PAID':'no'}),patch.object(m,'remote') as remote:
            c=self.c.get('/capabilities',headers=self.h)
            self.assertEqual(c.status_code,200)
            self.assertEqual(c.json()['duration'],15)
            self.assertFalse(c.json()['paid_enabled'])
            result=self.c.post('/validate',headers=self.h,json=self.body)
            self.assertEqual(result.status_code,200)
            self.assertFalse(result.json()['paid_request'])
            self.assertEqual(self.c.get('/jobs',headers=self.h).json(),{'jobs':[]})
            remote.assert_not_called()
    def test_request_lookup_isolated_and_no_submit(self):
        self.assertEqual(self.c.get('/jobs/by-request',headers=self.h).status_code,404)
        j=self.submit().json()
        with patch.object(m,'remote') as remote:
            self.assertEqual(self.c.get('/jobs/by-request',headers=self.h).json()['id'],j['id'])
            self.assertEqual(self.c.get('/jobs/by-request',headers={**self.h,'X-Groya-User':'other'}).status_code,404)
            remote.assert_not_called()
    def test_download_attachment_range_and_auth(self):
        j=self.submit().json()
        meta={'voice_sha256':hashlib.sha256((FIXTURES/'hindi.ogg').read_bytes()).hexdigest()}
        with patch.object(m,'remote',side_effect=[{'id':'mock-job-123'},{'status':'COMPLETED','output':self.output(meta)}]):m.tick()
        path='/jobs/'+j['id']+'/download'
        r=self.c.get(path,headers=self.h)
        self.assertEqual(r.status_code,200)
        self.assertIn('attachment',r.headers['content-disposition'])
        self.assertEqual(r.content,(FIXTURES/'sample.mp4').read_bytes())
        part=self.c.get('/jobs/'+j['id']+'/media',headers={**self.h,'Range':'bytes=0-99'})
        self.assertEqual(part.status_code,206)
        self.assertEqual(part.content,r.content[:100])
        self.assertEqual(self.c.get(path,headers={**self.h,'X-Groya-User':'other'}).status_code,404)
    def test_invalid_voice_and_different_preset(self):
        self.body['voice']='bad!!'
        self.assertEqual(self.c.post('/validate',headers=self.h,json=self.body).status_code,422)
        self.body['duration']=True
        self.assertEqual(self.c.post('/validate',headers=self.h,json=self.body).status_code,422)
        self.assertEqual(self.c.get('/jobs',headers=self.h).json(),{'jobs':[]})
if __name__=='__main__':unittest.main(verbosity=2)

