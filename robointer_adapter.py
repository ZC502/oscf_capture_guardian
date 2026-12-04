"""RoboInter Annotation_demo_app reader.

Official dataset layout:
 Annotation_demo_app/demo_data/{data.mdb,lock.mdb}
 Annotation_demo_app/videos/<video_name>.mp4
LMDB key is video name; value is trusted-dataset pickled dict {frame_idx: annotation}.
SECURITY: Python pickle is unsafe for untrusted input. Use only official/trusted LMDB.
"""
from __future__ import annotations
import json, pickle
from pathlib import Path
import math

try:
    import lmdb
except ImportError:
    lmdb = None

class DatasetError(ValueError):
    pass

def require_lmdb():
    if lmdb is None:
        raise DatasetError('RoboInter LMDB requires `python -m pip install lmdb`. JSON demo requires no LMDB.')

def open_lmdb(path):
    require_lmdb()
    path=Path(path)
    if not (path/'data.mdb').is_file():
        raise DatasetError(f'Cannot find LMDB data.mdb under {path}')
    return lmdb.open(str(path),subdir=True,readonly=True,lock=False,
                     readahead=False,max_readers=8)

def list_video_keys(lmdb_path):
    env=open_lmdb(lmdb_path)
    try:
        with env.begin() as txn:
            return [k.decode('utf-8', errors='replace') for k in txn.cursor().iternext(values=False)]
    finally:
        env.close()

def load_lmdb_episode(lmdb_path, video_name):
    """DO NOT use on untrusted/downloaded-from-unknown-publisher LMDB: pickle executes code."""
    env=open_lmdb(lmdb_path)
    try:
        with env.begin() as txn:
            blob=txn.get(video_name.encode('utf-8'))
        if blob is None:
            raise DatasetError(f'LMDB has no key {video_name!r}; use --list to inspect keys.')
        frames=pickle.loads(blob)  # Only from trusted official dataset
    finally:
        env.close()
    return normalize_frames(frames)

def normalize_frames(raw):
    """Convert frame-key dict to int-key dict without carrying large masks into audit."""
    if isinstance(raw,dict) and len(raw)==1 and isinstance(next(iter(raw.values())),dict):
        k=next(iter(raw.keys()))
        if not str(k).lstrip('-').isdigit():  # optional wrapper {video_name: {idx:...}}
            raw=raw[k]
    if not isinstance(raw,dict):
        raise DatasetError('Expected {frame_idx: annotation_dict}')
    out={}
    for k,v in raw.items():
        try: idx=int(k)
        except (TypeError,ValueError): continue
        if idx<0 or not isinstance(v,dict): continue
        out[idx] = {
            'gripper_box': v.get('gripper_box'),
            'object_box': v.get('object_box'),
            'contact_frame': v.get('contact_frame'),
            'primitive_skill': v.get('primitive_skill'),
            'substask': v.get('substask'),
            'instruction_add': v.get('instruction_add'),
        }
    if not out:
        raise DatasetError('No valid frame-indexed annotations found')
    return out

def load_json_episode(path, video_name=None):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if isinstance(data,dict) and 'frames' in data: data=data['frames']
    if isinstance(data,dict) and video_name and video_name in data: data=data[video_name]
    return normalize_frames(data)

def parse_box(value, *, sx=1., sy=1., width=None, height=None):
    """Official format [[x1,y1],[x2,y2]]. None for malformed/missing; no fake bbox."""
    if value is None: return None
    try:
        if len(value)==2 and len(value[0])==2 and len(value[1])==2:
            a,b,c,d = float(value[0][0]),float(value[0][1]),float(value[1][0]),float(value[1][1])
        elif len(value)==4:
            a,b,c,d=map(float,value)
        else: return None
        a*=sx; c*=sx; b*=sy; d*=sy
        if not all(map(math.isfinite,(a,b,c,d))) or c<=a or d<=b: return None
        return [a,b,c,d]
    except (TypeError,ValueError,IndexError,KeyError):
        return None

def source_scaling(video_name,width,height,mode='auto'):
    if mode=='none': return 1.,1.
    if mode=='official':
        scale=1 if 'rh20t' in video_name.lower() else 4
        return float(scale),float(scale)
    if mode=='auto':
        # WARNING: assumes unscaled non-RH20T annotations are 320x180.
        # If LMDB boxes were already stored at video resolution, use --scale none.
        # Official RoboInter demo config: non-RH20T annotations originally 320x180.
        # Align with the video used *on this machine*, not blindly multiply by 4.
        if 'rh20t' in video_name.lower(): return 1.,1.
        return width/320.,height/180.
    try:
        v=float(mode)
        if not math.isfinite(v) or v<=0: raise ValueError()
        return v,v
    except ValueError as exc:
        raise DatasetError('--scale must be auto, none, official, or a positive number') from exc

def find_dataset_layout(dataset):
    d=Path(dataset).expanduser().resolve()
    for root in (d, d/'Annotation_demo_app', d/'RoboInter-Data'/'Annotation_demo_app'):
        if (root/'demo_data'/'data.mdb').exists() and (root/'videos').is_dir():
            return root/'demo_data',root/'videos'
    raise DatasetError('Expected <dataset>/demo_data/data.mdb and <dataset>/videos/*.mp4. '
                       'Try pointing --dataset at Annotation_demo_app.')
