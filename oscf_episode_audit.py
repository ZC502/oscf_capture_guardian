"""End-of-Episode actor-centric 2-D visual interaction QA, no model inference.

Separates missing/unreliable observations from interaction residuals.
Octonion signals are an experimental ablation only, not the decision gate.
"""
from __future__ import annotations
import hashlib, math
from collections import defaultdict
import numpy as np
from robointer_adapter import parse_box
from oscf_octonion import normalized_associator

DEFAULTS = {'motion_spike': .060, 'relative_acceleration': .042,
            'contact_relative_motion': .045, 'observation_gap': 2,
            'contact_threshold': .15, 'min_coupling_frames': 3}

def center(box): return np.array([(box[0]+box[2])/2,(box[1]+box[3])/2],dtype=float)
def size(box): return np.array([box[2]-box[0],box[3]-box[1]],dtype=float)
def iou(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0])); y=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return x*y/max((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y,1e-9)
def box_gap(a,b):
    dx=max(a[0]-b[2],b[0]-a[2],0); dy=max(a[1]-b[3],b[1]-a[3],0)
    return math.hypot(dx,dy)
def stable_id(typ,frame): return hashlib.sha1(f'{typ}:{frame}'.encode()).hexdigest()[:12]

def audit_episode(annotations,frame_count,fps,width,height,*,name='episode',scale=(1.,1.),settings=None):
    cfg={**DEFAULTS,**(settings or {})}
    if frame_count<1 or width<1 or height<1 or fps<=0:
        raise ValueError('Invalid decoded video metadata')
    sx,sy=scale; diag=math.hypot(width,height)
    obs=[]; frame_map={}; invalid=0; outside=0
    for f in range(frame_count):
        d=annotations.get(f,{})
        g=parse_box(d.get('gripper_box'),sx=sx,sy=sy)
        o=parse_box(d.get('object_box'),sx=sx,sy=sy)
        for v in (g,o):
            if v is not None and (v[0]<-1 or v[1]<-1 or v[2]>width+1 or v[3]>height+1): outside+=1
        if d.get('gripper_box') is not None and g is None: invalid+=1
        if d.get('object_box') is not None and o is None: invalid+=1
        row={'frame':f,'t':round(f/fps,4),'gripper':g,'object':o,
             'skill':d.get('primitive_skill'), 'contact_frame': d.get('contact_frame')}
        obs.append(row); frame_map[f]=row
    events=[]; evidence={'usable_pairs':0,'gripper_available':0,'object_available':0,
                         'invalid_boxes':invalid,'out_of_view_boxes':outside,
                         'annotated_frames':sum(f in annotations for f in range(frame_count))}
    for row in obs:
        if row['gripper'] is not None:evidence['gripper_available']+=1
        if row['object'] is not None:evidence['object_available']+=1
        if row['gripper'] and row['object']:evidence['usable_pairs']+=1

    def add(kind,f,severity,explain,metrics):
        events.append({'id':stable_id(kind,f),'kind':kind,'frame':f,'time_s':round(f/fps,3),
                      'start_frame':max(0,f-6),'end_frame':min(frame_count-1,f+6),
                      'severity':severity,'explanation':explain,'metrics':metrics})

    if invalid: add('MALFORMED_ANNOTATION',0,'REVIEW','Some annotation boxes are malformed; these frames were not used for interaction checks.',{'count':invalid})
    if outside: add('COORDINATE_MISMATCH',0,'REVIEW','Boxes extend outside decoded video coordinates; verify --scale and source video.',{'count':outside})
    if evidence['usable_pairs']/frame_count<.20:
        add('INSUFFICIENT_PAIRED_OBSERVATIONS',0,'REVIEW',
            'Too few frames have both gripper and object boxes. Cannot establish interaction integrity.',
            {'paired_fraction':round(evidence['usable_pairs']/frame_count,3)})
    # Alert on gaps of >=2 frames bracketed by valid annotations, not at dataset ends.
    for key in ('gripper','object'):
        good=[r['frame'] for r in obs if r[key] is not None]
        for prev,cur in zip(good,good[1:]):
            gap=cur-prev-1
            if gap>=cfg['observation_gap']:
                add('OBSERVATION_GAP',prev+1,'REVIEW',
                    f'{key} annotation absent for {gap} intermediate frames; occlusion or annotation gap, not proof of ID switch.',
                    {'actor':key,'gap_frames':gap})

    # 8D states: validity proxy + center/size + relative geometry. No synthetic depth/confidence.
    q=[]; linear=[]
    for r in obs:
        if not r['gripper'] or not r['object']:
            q.append(None);linear.append(None);continue
        g,o=r['gripper'],r['object']; gc=center(g);oc=center(o)
        rel=(oc-gc)/np.array([width,height],float)
        s=float(math.sqrt(max(0.,size(o)[0]*size(o)[1])/(width*height)))
        gap=box_gap(g,o)/diag; overlap=iou(g,o)
        state=np.array([1.,oc[0]/width,oc[1]/height,s,rel[0],rel[1],gap,overlap],dtype=float)
        q.append(state);linear.append(rel)

    features=[]; contact_candidates=[]
    for f in range(2,frame_count):
        if any(q[x] is None for x in (f-2,f-1,f)): continue
        a,b,c=q[f-2],q[f-1],q[f]
        predicted=2*b-a
        linear8=float(np.linalg.norm(c-predicted))
        temporal=normalized_associator(a,b,c)
        # Prediction associator is mathematically zero for q_pred=2*b-a (alternativity).
        rel_acc=float(np.linalg.norm(linear[f]-2*linear[f-1]+linear[f-2]))
        g_prev,g_cur=obs[f-1]['gripper'],obs[f]['gripper']
        o_prev,o_cur=obs[f-1]['object'],obs[f]['object']
        gmotion=float(np.linalg.norm(center(g_cur)-center(g_prev))/diag)
        omotion=float(np.linalg.norm(center(o_cur)-center(o_prev))/diag)
        prevgap=box_gap(g_prev,o_prev)/max(math.hypot(*size(o_prev)),1.)
        nowgap=box_gap(g_cur,o_cur)/max(math.hypot(*size(o_cur)),1.)
        near=nowgap <= cfg['contact_threshold'] or iou(g_cur,o_cur)>.015
        row={'frame':f,'t':round(f/fps,4),'relative_acceleration':rel_acc,
             'linear8d':linear8,'octonion_temporal':temporal,
             'gripper_motion':gmotion,'object_motion':omotion,
             'gap_object_diags':nowgap,'near_2d':bool(near)}
        features.append(row)
        if (rel_acc>cfg['relative_acceleration'] and near):
            contact_candidates.append((f,rel_acc,nowgap))
        # Spike in one observed actor: review observation quality, not claimed physical jump.
        if max(gmotion,omotion)>cfg['motion_spike']:
            add('OBSERVATION_DISCONTINUITY',f,'REVIEW',
                'A per-frame image-space displacement is unusually large; examine camera motion and annotation stability.',
                {'gripper_step_diag':round(gmotion,4),'object_step_diag':round(omotion,4)})
    # Two adjacent relative-residual exceedances required to reduce single-frame noise.
    groups=[]
    for f,score,gap in contact_candidates:
        if groups and f-groups[-1][-1][0]<=1: groups[-1].append((f,score,gap))
        else: groups.append([(f,score,gap)])
    for group in groups:
        if len(group)<2: continue
        f=max(group,key=lambda it:it[1])[0]
        add('RELATION_INCONSISTENT',f,'REVIEW',
            'Near-image-space gripper/object relation has a sustained temporal residual; not evidence of real contact or capture failure.',
            {'max_rel_acc':round(max(it[1] for it in group),5),
             'duration_frames':len(group),'min_gap_object_diags':round(min(it[2] for it in group),4)})

    # Events are kept distinct for audit, but UI can organize them. Suppress same-type within 3 frames.
    dedup=[];last={}
    for e in sorted(events,key=lambda v:(v['frame'],v['kind'])):
        if e['kind'] in last and e['frame']-last[e['kind']]<=3:
            continue
        dedup.append(e);last[e['kind']]=e['frame']
    # No automatic RECAPTURE for uncertain 2D observations.
    status='REVIEW' if dedup else 'OK'
    return {'schema_version':'capture-guardian-v0.1','episode':name,
            'source':'RoboInter per-frame annotations / local video',
            'mode':'end_of_episode','fps':fps,'frame_count':frame_count,
            'width':width,'height':height,'scale':[sx,sy],
            'verdict':status,'automatic_recapture':False,
            'evidence':evidence,'events':dedup,'frames':obs,'features':features,
            'feature_notice':'Octonion temporal values are experimental, not calibrated for quality decisions.',
            'limitations':['2D bbox overlap is not 3D contact','Missing box is not proof of ID switch',
                           'RoboInter quality labels are not per-frame detector confidence',
                           'No physics, causality, or grasp-success certification']}
