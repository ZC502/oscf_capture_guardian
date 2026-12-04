"""Self-contained synthetic fixture. Does NOT ship or reproduce RoboInter footage."""
from __future__ import annotations
import json, math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def generate_demo(folder,kind='fault'):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    name=f'SYNTHETIC_{kind.upper()}';frames={};width,height,fps,n=640,360,15,75
    target=folder/(name+'.mp4')
    fourcc=cv2.VideoWriter_fourcc(*'mp4v')
    writer=cv2.VideoWriter(str(target),fourcc,fps,(width,height))
    if not writer.isOpened():raise RuntimeError('OpenCV MP4 demo encoder unavailable')
    try:
        for f in range(n):
            image=Image.new('RGB',(width,height),(19,28,43));d=ImageDraw.Draw(image)
            for x in range(0,width,40):d.line((x,0,x,height),fill=(28,43,59),width=1)
            for y in range(0,height,40):d.line((0,y,width,y),fill=(28,43,59),width=1)
            d.rectangle((110,215,530,232),fill=(78,93,111))
            # After f >= 22 gripper/object move in tandem. Visuals always clean.
            travel=max(0.,f-22)*2.2
            gx,gy=200.+travel,130.+(12 if f<22 else 0)
            ox,oy=(gx+5,gy+48) if f>=22 else (205.,178.)
            obj=[ox-19,oy-17,ox+19,oy+17]
            grip=[gx-26,gy-14,gx+26,gy+14]
            d.rounded_rectangle(obj,6,fill=(49,160,217),outline=(183,225,250),width=2)
            d.rounded_rectangle(grip,5,fill=(215,154,47),outline=(255,222,134),width=2)
            d.text((22,20),'SYNTHETIC DATA - NOT ROBOINTER VIDEO',fill=(243,207,137))
            d.text((22,40),f'{name} | frame {f:03d} | {f/fps:.2f}s',fill=(189,205,224))
            if f>0:d.line((200.,180.,ox,oy),fill=(78,140,204),width=2)
            img=np.asarray(image)
            writer.write(cv2.cvtColor(img,cv2.COLOR_RGB2BGR))
            annotated_gripper=grip[:];annotated_obj=obj[:]
            if kind=='fault':
                # Injected *annotation error* only. Image/video pixels are unchanged.
                if 40<=f<=49:annotated_obj=[q+(42 if i%2==0 else -16) for i,q in enumerate(obj)]
                if 56<=f<=59:annotated_obj=None
            # Official syntax [[x1,y1],[x2,y2]]. Sample demo not RoboInter labels.
            frames[f]={'gripper_box':[[grip[0],grip[1]],[grip[2],grip[3]]],
                       'object_box':None if annotated_obj is None else [[annotated_obj[0],annotated_obj[1]],[annotated_obj[2],annotated_obj[3]]],
                       'primitive_skill':'reach' if f<22 else 'manipulate',
                       'contact_frame':22}
    finally:
        writer.release()
    source=folder/(name+'.json')
    source.write_text(json.dumps({'frames':frames},indent=2),encoding='utf-8')
    return target,source

if __name__=='__main__':
    from argparse import ArgumentParser
    a=ArgumentParser();a.add_argument('--out',default='demo'); ns=a.parse_args()
    for kind in ('clean','fault'):
        print(generate_demo(Path(ns.out),kind))
