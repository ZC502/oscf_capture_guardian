import io,json,math,os,tempfile,unittest
from pathlib import Path
import numpy as np
from oscf_octonion import associator,normalized_associator,oct_mul
from robointer_adapter import parse_box,normalize_frames,source_scaling,DatasetError
from oscf_episode_audit import audit_episode
from demo_generator import generate_demo
from oscf_capture_guardian import inspect_video,run_one
from episode_server import draw_annotated_frame,make_gif,read_session
from PIL import Image

class MathTests(unittest.TestCase):
    def test_nonassociative(self):
        e=np.eye(8); samples=[np.linalg.norm(associator(e[i],e[j],e[k])) for i in range(1,8) for j in range(i+1,8) for k in range(j+1,8)]
        self.assertGreater(max(samples),1.)
    def test_alternativity(self):
        a=np.array([.12,.34,.56,-.1,.45,.67,-.2,.9]);b=np.array([.9,.7,.5,.3,-.2,.5,.2,.1])
        self.assertLess(np.linalg.norm(associator(a,b,b)),1e-12)
        self.assertLess(np.linalg.norm(associator(a,b,a)),1e-12)
    def test_quaternion_subalgebra(self):
        a=np.arange(8,dtype=float);a[4:]=0
        self.assertAlmostEqual(float(np.linalg.norm(associator(a,a,a))),0.,places=9)
    def test_norm_nonnegative(self):
        self.assertGreaterEqual(normalized_associator(np.eye(8)[1],np.eye(8)[2],np.eye(8)[4]),0)

class AdapterTests(unittest.TestCase):
    def test_nested_box(self):self.assertEqual(parse_box([[1,2],[3,4]],sx=2,sy=3),[2.,6.,6.,12.])
    def test_invalid_box(self):self.assertIsNone(parse_box([[3,4],[1,2]]))
    def test_absent_box(self):self.assertIsNone(parse_box(None))
    def test_normalize(self):
        x=normalize_frames({'0':{'gripper_box':[[0,0],[2,2]],'segmentation':'too_big'},'1':{'object_box':None}})
        self.assertEqual(set(x),{0,1});self.assertNotIn('segmentation',x[0])
    def test_real_demo_scale(self):
        self.assertEqual(source_scaling('11947_exterior_image_1_left',1280,720), (4.,4.))
        self.assertEqual(source_scaling('foo_rh20t_bar',640,360),(1.,1.))
    def test_no_guess_confidence(self):
        self.assertNotIn('confidence',normalize_frames({0:{'gripper_box':None}})[0])

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        folder=Path(self.tmp.name)
        self.clean,self.cann=generate_demo(folder,'clean')
        self.fault,self.fann=generate_demo(folder,'fault')
        self.cd=json.loads(self.cann.read_text())['frames']
        self.fd=json.loads(self.fann.read_text())['frames']
        self.cd={int(k):v for k,v in self.cd.items()}; self.fd={int(k):v for k,v in self.fd.items()}
    def test_video_metadata(self):self.assertEqual(inspect_video(self.clean)[0],75)
    def test_clean_ok(self):
        r=audit_episode(self.cd,75,15,640,360,name='SYNTHETIC_CLEAN')
        self.assertEqual(r['verdict'],'OK');self.assertEqual(len(r['events']),0)
    def test_fault_review(self):
        r=audit_episode(self.fd,75,15,640,360,name='SYNTHETIC_FAULT')
        self.assertEqual(r['verdict'],'REVIEW')
        self.assertIn('RELATION_INCONSISTENT',{e['kind'] for e in r['events']})
        self.assertIn('OBSERVATION_GAP',{e['kind'] for e in r['events']})
    def test_do_not_autorecapture(self):
        r=audit_episode(self.fd,75,15,640,360)
        self.assertFalse(r['automatic_recapture'])
    def test_gap_evidence(self):
        r=audit_episode(self.fd,75,15,640,360)
        self.assertTrue(any(e['kind']=='OBSERVATION_GAP' and e['frame']==56 for e in r['events']))
    def test_unpaired_review(self):
        bad={f:{'object_box':v['object_box']} for f,v in self.cd.items()}
        r=audit_episode(bad,75,15,640,360)
        self.assertEqual(r['verdict'],'REVIEW');self.assertIn('INSUFFICIENT_PAIRED_OBSERVATIONS',{e['kind'] for e in r['events']})
    def test_timestamp_field(self):
        r=audit_episode(self.cd,75,15,640,360)
        self.assertAlmostEqual(r['frames'][30]['t'],2.0)
    def test_missing_confidence(self):
        r=audit_episode(self.cd,75,15,640,360)
        self.assertNotIn('confidence',r['frames'][0])
    def test_octonion_numeric_not_zero(self):
        r=audit_episode(self.fd,75,15,640,360)
        self.assertTrue(all(math.isfinite(x['octonion_temporal']) for x in r['features']))
        self.assertGreater(max(x['octonion_temporal'] for x in r['features']),1e-6)
    def test_run_session_and_gif(self):
        report=run_one(self.fault,self.fd,Path(self.tmp.name)/'run','SYNTHETIC_FAULT','none')
        folder,video,audit=read_session(Path(self.tmp.name)/'run')
        self.assertEqual(report['episode'],audit['episode']);self.assertEqual(str(self.fault.resolve()),str(video))
        target=make_gif(video,audit,Path(self.tmp.name)/'preview.gif',report['events'][0]['id'])
        
        with Image.open(target) as gif:self.assertGreater(gif.n_frames,5)
    def test_annotated_frame(self):
        r=audit_episode(self.cd,75,15,640,360)
        rgb=np.zeros((360,640,3),dtype=np.uint8)
        im=draw_annotated_frame(rgb,r,20)
        self.assertEqual(im.size,(640,360))

if __name__=='__main__':unittest.main()
