"""Local-only single-Episode reviewer; no account, no cloud uploads."""
from __future__ import annotations
import json, math, threading, io, re, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
from PIL import Image,ImageDraw,ImageFont
import cv2

ROOT=Path(__file__).resolve().parent

def read_session(folder):
    folder=Path(folder).resolve()
    meta=json.loads((folder/'session.json').read_text(encoding='utf-8'))
    video=Path(meta['video']).resolve();audit=Path(meta['audit']).resolve()
    if not video.is_file() or not audit.is_file():raise FileNotFoundError('Missing session video or audit; rerun the audit')
    # Use only CLI-selected directory and known audited video; no URL-controlled file paths.
    if audit.parent!=folder:raise ValueError('audit file must stay in the selected run folder')
    return folder,video,json.loads(audit.read_text(encoding='utf-8'))

def font(size):
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                 'C:/Windows/Fonts/arialbd.ttf'):
        try:return ImageFont.truetype(path,size)
        except OSError:pass
    return ImageFont.load_default()


def draw_annotated_frame(frame_rgb, report, idx, event=None, max_width=850,
                         thumbnail_first=False):
    """Render source-coordinate boxes; for compact GIFs resize BEFORE HUD/labels.

    In the browser/normal frame fallback, the historical rendering path remains
    unchanged. Compact GIF previews use thumbnail_first=True so labels stay
    readable at 480px, rather than becoming ~5px after downsizing a 1280px frame.
    """
    im = Image.fromarray(frame_rgb).convert('RGB')
    orig_w, orig_h = im.size
    if thumbnail_first and orig_w > max_width:
        im.thumbnail((max_width, max(1, round(orig_h * max_width / orig_w))),
                     resample=Image.Resampling.LANCZOS)
    w, h = im.size
    ratio_x = w / orig_w
    ratio_y = h / orig_h
    draw = ImageDraw.Draw(im)
    row = report['frames'][min(idx, len(report['frames']) - 1)]
    selected = event and event['start_frame'] <= idx <= event['end_frame']
    for key, color in (('gripper', (252, 196, 75)), ('object', (80, 194, 248))):
        b = row.get(key)
        if not b:
            continue
        x1, y1, x2, y2 = (round(b[0]*ratio_x), round(b[1]*ratio_y),
                          round(b[2]*ratio_x), round(b[3]*ratio_y))
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2))
        draw.rectangle((x1,y1,x2,y2), outline=color, width=3 if selected else 2)
        draw.rectangle((x1,max(0,y1-21),min(w,x1+120),y1), fill=(9,20,32))
        draw.text((x1+3,max(0,y1-19)),key.upper(),fill=color,font=font(14))
    panel = ('SYNTHETIC DEMO / NOT REAL ROBOT FOOTAGE' if
             report['episode'].startswith('SYNTHETIC_') else
             'OSCF / RoboInter Annotation Review')
    draw.rectangle((0,0,w,24),fill=(9,18,29))
    draw.text((8,4),f'{panel} | t={idx/report["fps"]:.2f}s',
              fill=(230,238,248),font=font(12))
    if event:
        draw.rectangle((0,h-26,w,h),fill=(20,37,50))
        draw.text((8,h-22),
                  f'REVIEW CANDIDATE | {event["kind"]} | frame {event["frame"]}',
                  fill=(254,209,136),font=font(12))
    if not thumbnail_first and w > max_width:
        im.thumbnail((max_width,max_width*h//w))
    return im

def read_video_frame(video,idx):
    cap=cv2.VideoCapture(str(video))
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES,idx)
        ok,frame=cap.read()
        if not ok:raise ValueError(f'Cannot decode frame {idx}')
        return cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
    finally:cap.release()


def make_gif(video, report, path, event_id=None, context_seconds=1.2,
             max_width=480, max_preview_fps=8):
    """Small evidence PREVIEW GIF, not a lossless substitute for source video.

    - sample ~8 frames/sec, preserving wall-clock clip duration
    - resize image before adding annotations so IDs remain legible
    - one shared palette; Pillow GIF optimization on; disposal=2 clears prior
      full frames, avoiding possible ghost trails after crop/delta optimization
    """
    events = report['events']
    event = next((e for e in events if e['id']==event_id),None)
    fps = float(report['fps'])
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError('Invalid source FPS')
    center = int(event['frame'] if event else report['frame_count']//2)
    max_frame = int(report['frame_count'])-1
    half = max(1,int(fps*context_seconds))
    start=max(0,center-half);end=min(max_frame,center+half)
    # Sample from the event frame outwards, guaranteeing the trigger is present.
    step=max(1,math.ceil(fps/max_preview_fps))
    indices = list(range(center,start-1,-step))[::-1] + list(range(center+step,end+1,step))
    cap=cv2.VideoCapture(str(video))
    images_rgb=[]
    try:
        # Seeking every selected frame is convenient for short evidence clips;
        # no external video transcoding or FFmpeg binary is required.
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES,idx)
            ok,frame=cap.read()
            if not ok:
                continue
            rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
            images_rgb.append(draw_annotated_frame(
                rgb,report,idx,event,max_width=max_width,thumbnail_first=True))
    finally:
        cap.release()
    if not images_rgb:
        raise ValueError('No frames decodable for GIF')
    palette_master=images_rgb[0].quantize(colors=256,method=Image.Quantize.MEDIANCUT,
                                          dither=Image.Dither.NONE)
    images=[f.quantize(palette=palette_master,dither=Image.Dither.NONE) for f in images_rgb]
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    images[0].save(path,save_all=True,append_images=images[1:],loop=0,
                   duration=max(40,round(1000*step/fps)),optimize=True,
                   disposal=2)
    return path

def serve(run_dir,port=8766):
    folder,video,report=read_session(run_dir)
    review_file=folder/'human_reviews.json'
    reviews=json.loads(review_file.read_text(encoding='utf-8')) if review_file.exists() else {}
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,content,kind='application/json',headers=None):
            self.send_response(status);self.send_header('Content-Type',kind)
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            for k,v in (headers or {}).items():self.send_header(k,str(v))
            self.send_header('Content-Length',str(len(content)));self.end_headers()
            try:self.wfile.write(content)
            except (BrokenPipeError,ConnectionResetError):pass
        def do_GET(self):
            p=urlparse(self.path);args=parse_qs(p.query)
            if p.path in ('/','/index.html'):
                self.send(200,(ROOT/'web'/'index.html').read_bytes(),'text/html; charset=utf-8');return
            if p.path=='/api/report':
                self.send(200,json.dumps(report,ensure_ascii=False).encode());return
            if p.path=='/api/reviews':
                with lock: payload=json.dumps(reviews,ensure_ascii=False).encode()
                self.send(200,payload);return
            if p.path=='/video':
                n=video.stat().st_size;head=self.headers.get('Range','')
                if head:
                    m=re.fullmatch(r'bytes=(\d*)-(\d*)',head.strip())
                    if not m or (not m[1] and not m[2]):
                        self.send(416,b'Invalid range');return
                    start=int(m[1]) if m[1] else max(0,n-int(m[2]));end=int(m[2]) if m[2] else min(n-1,start+2**20-1)
                    end=min(n-1,end)
                    if start>=n or start>end:
                        self.send(416,b'Invalid range',headers={'Content-Range':f'bytes */{n}'});return
                    status=206
                else:start=0;end=n-1;status=200
                self.send_response(status);self.send_header('Content-Type','video/mp4')
                self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1))
                if status==206:self.send_header('Content-Range',f'bytes {start}-{end}/{n}')
                self.end_headers()
                try:
                    with video.open('rb') as fh:
                        fh.seek(start);left=end-start+1
                        while left>0:
                            chunk=fh.read(min(left,64*1024))
                            if not chunk:break
                            self.wfile.write(chunk);left-=len(chunk)
                except (BrokenPipeError,ConnectionResetError):pass
                return
            if p.path=='/api/frame':
                try:
                    f=int(args.get('f',['0'])[0]);f=max(0,min(report['frame_count']-1,f))
                    frame=read_video_frame(video,f)
                    out=io.BytesIO();draw_annotated_frame(frame,report,f).save(out,format='JPEG',quality=88)
                    self.send(200,out.getvalue(),'image/jpeg')
                except Exception as exc:self.send(500,str(exc).encode(),'text/plain')
                return
            if p.path=='/api/gif':
                event_id=args.get('event',[''])[0]
                if event_id and event_id not in {e['id'] for e in report['events']}:
                    self.send(404,b'Unknown event');return
                try:
                    target=folder/'exports'/f'{event_id or "episode"}_preview_v012.gif'
                    with lock:
                        if not target.is_file():make_gif(video,report,target,event_id)
                    self.send(200,target.read_bytes(),'image/gif',{'Content-Disposition':f'attachment; filename="{target.name}"'})
                except Exception as exc:self.send(500,str(exc).encode(),'text/plain')
                return
            self.send(404,b'Not found','text/plain')
        def do_POST(self):
            if urlparse(self.path).path!='/api/review':
                self.send(404,b'Not found');return
            try:
                content_len=int(self.headers.get('Content-Length','-1'))
            except (ValueError,TypeError):
                self.send(400,b'Invalid Content-Length','text/plain');return
            if content_len<1:
                self.send(400,b'Invalid Content-Length','text/plain');return
            if content_len>4096:
                self.send(413,b'Payload too large','text/plain');return
            try:
                data=json.loads(self.rfile.read(content_len))
                eid=data['event_id'];verdict=data['verdict']
                if eid not in {e['id'] for e in report['events']} or verdict not in ('issue','ordinary','uncertain','recapture','clear'):
                    raise ValueError('Invalid event or verdict')
            except (KeyError,ValueError,TypeError) as exc:
                self.send(400,str(exc).encode(),'text/plain');return
            with lock:
                # In-memory labels are updated only after durable write succeeds.
                updated=dict(reviews)
                if verdict=='clear':updated.pop(eid,None)
                else:updated[eid]=verdict
                temp=review_file.with_name(review_file.name+'.tmp')
                try:
                    temp.write_text(json.dumps(updated,ensure_ascii=False,indent=2),encoding='utf-8')
                    for attempt in range(3):
                        try:
                            temp.replace(review_file)
                            break
                        except PermissionError:
                            if attempt==2:raise
                            time.sleep(0.2)
                except OSError as exc:
                    self.log_error('Failed to save reviews for episode %s: %s', report['episode'], exc)
                    try:temp.unlink(missing_ok=True)
                    except OSError:pass
                    self.send(503,b'Could not save review; check Windows file permissions and retry.','text/plain')
                    return
                reviews.clear();reviews.update(updated)
            self.send(200,b'{"ok": true}')
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'Local OSCF Reviewer: http://127.0.0.1:{port}/ (Ctrl+C to stop)')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
