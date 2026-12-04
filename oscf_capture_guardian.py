#!/usr/bin/env python3
"""OSCF Capture Guardian v0.1.1 — End-of-Episode visual QA demo.

Examples:
  python oscf_capture_guardian.py --demo --serve
  python oscf_capture_guardian.py --dataset D:\\RoboInter\\Annotation_demo_app --list
  python oscf_capture_guardian.py --dataset D:\\RoboInter\\Annotation_demo_app --video-name <key> --serve
"""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
import cv2
from robointer_adapter import (DatasetError,find_dataset_layout,list_video_keys,
   load_lmdb_episode,load_json_episode,source_scaling)
from oscf_episode_audit import audit_episode

def inspect_video(path):
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened(): raise DatasetError(f'Video cannot be opened by OpenCV: {path}')
    n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=float(cap.get(cv2.CAP_PROP_FPS));
    w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH));h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT));
    # Decoded first frame is checked; metadata alone can lie.
    ok,frame=cap.read()
    cap.release()
    if not ok:raise DatasetError('Video has no decodable frames')
    if n<1 or not 0.01<fps<500 or w<1 or h<1:
        raise DatasetError(f'Unusable video metadata: frames={n} fps={fps} dims={w}x{h}')
    return n,fps,w,h

def run_one(video,annotations,out,name,scale='auto'):
    video=Path(video).expanduser().resolve();out=Path(out).expanduser().resolve()
    if not video.is_file():raise DatasetError(f'Missing MP4 file {video}')
    n,fps,w,h=inspect_video(video)
    sx,sy=source_scaling(name,w,h,scale)
    report=audit_episode(annotations,n,fps,w,h,name=name,scale=(sx,sy))
    out.mkdir(parents=True,exist_ok=True)
    (out/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'session.json').write_text(json.dumps({'video':str(video),'audit':str(out/'audit.json'),
                                              'name':name},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'\nEpisode: {name}\nVideo: {w}x{h}, {n} frames, {fps:.3f} FPS')
    print(f'Boxes available: gripper={report["evidence"]["gripper_available"]}/{n}; '
          f'object={report["evidence"]["object_available"]}/{n}; '
          f'paired={report["evidence"]["usable_pairs"]}/{n}')
    print(f'End-of-Episode advice: {report["verdict"]}; events={len(report["events"])}')
    if report['evidence']['out_of_view_boxes']:
        print('WARNING: Some boxes are outside the video frame. Check source coordinates; try --scale none or --scale official.')
    elif scale=='auto' and 'rh20t' not in name.lower():
        print('INFO: Non-RH20T auto scaling assumes 320x180 source annotations. If boxes look too large, try --scale none.')
    print(f'JSON (internal evidence): {out/"audit.json"}')
    return report

def parse_args(argv=None):
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument('--dataset',help='Official RoboInter Annotation_demo_app directory')
    p.add_argument('--video-name',help='LMDB key, without .mp4')
    p.add_argument('--list',action='store_true',help='List official demo LMDB video keys')
    p.add_argument('--video',help='MP4 path with --annotations-json')
    p.add_argument('--annotations-json',help='RoboInter-style {"frames": {index: dict}} (for synthetic/custom input)')
    p.add_argument('--scale',default='auto',help='auto (source 320x180 except RH20T), official (4x), none, or numeric')
    p.add_argument('--demo',action='store_true',help='Generate synthetic clean/fault video+annotation fixtures, audit both')
    p.add_argument('--out',default='runs/capture_guardian',help='Results directory')
    p.add_argument('--serve',action='store_true',help='Open local episode viewer on 127.0.0.1')
    p.add_argument('--port',default=8766,type=int)
    return p.parse_args(argv)

def main(argv=None):
    args=parse_args(argv)
    out=Path(args.out)
    try:
        if args.demo:
            from demo_generator import generate_demo
            source_dir=out/'synthetic_source'
            for kind in ('clean','fault'):
                video,ann=generate_demo(source_dir,kind)
                report=run_one(video,load_json_episode(ann),out/kind,video.stem,scale='none')
                # Materialize a short GIF evidence only for fault scenario.
                if kind=='fault':
                    from episode_server import make_gif
                    make_gif(str(video), report, out/kind/'preview.gif',
                             event_id=report['events'][0]['id'] if report['events'] else None)
            chosen=out/'fault'
            print('Synthetic fixtures only; not tested on the downloaded RoboInter episodes.')
        else:
            if args.dataset:
                db,viddir=find_dataset_layout(args.dataset)
                names=list_video_keys(db)
                if args.list:
                    print('RoboInter LMDB keys:\n'+'\n'.join(names));return 0
                if not names: raise DatasetError('LMDB contains no video keys')
                name=args.video_name or names[0]
                if name not in names:
                    raise DatasetError(f'{name!r} not in LMDB. --list to inspect names.')
                video=viddir/(name+'.mp4')
                if not video.is_file() and name.lower().endswith('.mp4'):
                    video=viddir/name
                annotations=load_lmdb_episode(db,name)
                scale=args.scale
            elif args.video and args.annotations_json:
                video=Path(args.video)
                name=args.video_name or video.stem
                annotations=load_json_episode(args.annotations_json,name)
                scale=args.scale
            else:
                raise DatasetError('Provide --demo, or --dataset, or --video AND --annotations-json')
            run_one(video,annotations,out,name,scale=scale)
            chosen=out
        if args.serve:
            from episode_server import serve
            serve(chosen,args.port)
        return 0
    except (DatasetError,ValueError,RuntimeError,FileNotFoundError) as err:
        print(f'ERROR: {err}',file=sys.stderr)
        return 2
if __name__=='__main__':sys.exit(main())
