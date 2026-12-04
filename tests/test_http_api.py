import io,json,socket,subprocess,sys,tempfile,time,unittest,urllib.error,urllib.request
from pathlib import Path
from PIL import Image
from demo_generator import generate_demo
from robointer_adapter import load_json_episode
from oscf_capture_guardian import run_one

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.folder=Path(cls.temp.name)
        video,annotations=generate_demo(cls.folder,'fault')
        cls.report=run_one(video,load_json_episode(annotations),cls.folder/'run',video.stem,'none')
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));cls.port=s.getsockname()[1]
        cls.base=f'http://127.0.0.1:{cls.port}'
        root=Path(__file__).resolve().parents[1]
        cls.proc=subprocess.Popen([sys.executable,'-c',
            f'from episode_server import serve;serve({str(cls.folder/"run")!r},{cls.port})'],
            cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(80):
            try:urllib.request.urlopen(cls.base+'/api/report',timeout=.3);break
            except Exception:time.sleep(.08)
        else:raise RuntimeError('Local HTTP demo failed to start')
    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:cls.proc.kill()
        cls.temp.cleanup()
    def get(self,path,headers=None):
        return urllib.request.urlopen(urllib.request.Request(self.base+path,headers=headers or {}))
    def test_report(self):
        data=json.load(self.get('/api/report'));self.assertEqual(data['verdict'],'REVIEW')
    def test_range(self):
        resp=self.get('/video',headers={'Range':'bytes=0-99'})
        self.assertEqual(resp.status,206);self.assertEqual(len(resp.read()),100)
    def test_frame(self):
        with Image.open(io.BytesIO(self.get('/api/frame?f=40').read())) as im:
            self.assertEqual(im.size,(640,360))
    def test_gif(self):
        eid=self.report['events'][0]['id']
        with Image.open(io.BytesIO(self.get('/api/gif?event='+eid).read())) as gif:
            self.assertGreater(gif.n_frames,10)
    def test_reviews_and_recapture(self):
        eid=self.report['events'][0]['id']
        payload=json.dumps({'event_id':eid,'verdict':'recapture'}).encode()
        resp=urllib.request.urlopen(urllib.request.Request(self.base+'/api/review',payload,
            {'Content-Type':'application/json'},method='POST'))
        self.assertEqual(json.load(resp),{'ok':True})
        self.assertEqual(json.load(self.get('/api/reviews'))[eid],'recapture')
        self.assertTrue((self.folder/'run'/'human_reviews.json').is_file())
    def test_review_rejects_negative_content_length(self):
        import http.client
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            conn.request('POST','/api/review',body=b'{}',headers={'Content-Length':'-1'})
            response=conn.getresponse()
            self.assertEqual(response.status,400)
            response.read()
        finally:conn.close()
    def test_review_rejects_oversized_body_before_reading(self):
        import http.client
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            conn.request('POST','/api/review',body=b'{}',headers={'Content-Length':'5000000'})
            response=conn.getresponse()
            self.assertEqual(response.status,413)
            response.read()
        finally:conn.close()
    def test_index_has_frame_playback_controls(self):
        html=self.get('/').read().decode('utf-8')
        self.assertIn('id="autoplay"',html)
        self.assertIn('id="stepBack"',html)
        self.assertIn('id="stepForward"',html)
        self.assertIn('videoUnsupported',html)
    def test_invalid_event_rejected(self):
        payload=json.dumps({'event_id':'../untrusted','verdict':'recapture'}).encode()
        req=urllib.request.Request(self.base+'/api/review',payload,{'Content-Type':'application/json'},method='POST')
        with self.assertRaises(urllib.error.HTTPError) as exc:urllib.request.urlopen(req)
        self.assertEqual(exc.exception.code,400)

if __name__=='__main__':unittest.main()
