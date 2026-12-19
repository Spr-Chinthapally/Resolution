"""Local evaluation API. One inference/export at a time; each download is single-use."""
import io
import json
import secrets
import shutil
import tempfile
import threading
import time
import traceback
from urllib.parse import urlsplit,parse_qs
from print_stream import decode,dimensions,write_print,Image
from inference import run,MODELS
from fidelity import preserve

slot=threading.Lock()
files={}
lock=threading.Lock()


def take(key):
    with lock:
        return files.pop(key,None)


def expire(key):
    file=take(key)
    if file:
        file.close()


def reply(handler,status,body,mime='text/plain; charset=utf-8',info=None):
    handler.send_response(status)
    handler.send_header('Cache-Control','no-store')
    handler.send_header('Content-Length',str(len(body)))
    handler.send_header('Content-Type',mime)
    if info:
        handler.send_header('X-Result',json.dumps(info))
    handler.end_headers()
    handler.wfile.write(body)


def download(handler,key):
    f=take(key)
    if not f:
        return reply(handler,410,b'File expired or already downloaded.')
    with f:
        handler.send_response(200)
        handler.send_header('Cache-Control','no-store')
        handler.send_header('Content-Disposition','attachment; filename="Resolution-print.png"')
        handler.send_header('Content-Type','image/png')
        handler.send_header('Content-Length',str(f.tell()))
        handler.end_headers()
        f.seek(0)
        shutil.copyfileobj(f,handler.wfile,1024*1024)


def process(handler,length):
    if not slot.acquire(False):
        return reply(handler,409,b'Another local job is running. Try again shortly.')
    file=None
    key=None
    try:
        start=time.perf_counter()
        url=urlsplit(handler.path)
        args={k:v[0] for k,v in parse_qs(url.query).items()}
        preview=url.path=='/lab/preview'
        name=args['model']
        if name not in (*MODELS,'original') or (not preview and name=='original'):
            raise ValueError('Invalid model')
        ppi=float(args['ppi'])
        if not 1<=ppi<=2400:
            raise ValueError('PPI must be between 1 and 2400')
        source=decode(handler.rfile.read(length))
        if preview:
            w,h=source.size
            cw,ch=min(w,192),min(h,192)
            x=max(0,min(w-cw,round(w*float(args['x'])/100)-cw//2))
            y=max(0,min(h-ch,round(h*float(args['y'])/100)-ch//2))
            source=source.crop((x,y,x+cw,y+ch))
            size=(4*cw,4*ch)
        else:
            size=dimensions(args['w'],args['h'],args['unit'],args['ppi'])
            with lock:
                if len(files)>=2:
                    raise ValueError('Download a pending print or wait for expiry.')
            if shutil.disk_usage(tempfile.gettempdir()).free < size[0]*size[1]*3.1+500000000:
                raise ValueError('Not enough temporary disk space for this print.')
        if name=='original':
            image,backend=source,'Original pixels'
        else:
            image,backend=run(source,name,float(args.get('dni','.3')))
        if name not in ('pillow','original'):
            image=preserve(source,image)
        info=dict(native=image.size,backend=backend,size=size,ppi=ppi)
        if preview:
            out=io.BytesIO()
            image.resize(size,Image.Resampling.NEAREST if name=='original' else Image.Resampling.LANCZOS).save(out,'PNG',dpi=(ppi,ppi))
            info['seconds']=time.perf_counter()-start
            return reply(handler,200,out.getvalue(),'image/png',info)
        if args['fit'] not in ['crop_fill','fit_entire']:
            raise ValueError('Select padding or cropping')
        file=tempfile.TemporaryFile()
        write_print(image,file,size,ppi,args['fit'])
        info.update(seconds=time.perf_counter()-start,bytes=file.tell())
        key=secrets.token_urlsafe(32)
        with lock:
            files[key]=file
        file=None
        timer=threading.Timer(300,expire,args=(key,))
        timer.daemon=True
        timer.start()
        info['url']='/download/'+key
        reply(handler,200,json.dumps(info).encode(),'application/json')
        key=None
    except (ValueError,KeyError,ArithmeticError) as exc:
        reply(handler,400,str(exc).encode())
    except Exception:
        traceback.print_exc()
        reply(handler,503,b'Processing failed. Check the local worker log. No substitute was used.')
    finally:
        if file: file.close()
        if key: expire(key)
        slot.release()
