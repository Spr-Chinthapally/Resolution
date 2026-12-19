import io,sys,time
from pathlib import Path
from http.client import HTTPConnection
from PIL import Image,ImageChops,ImageStat
src=Image.open(Path(sys.prefix)/'Lib/site-packages/skimage/data/astronaut.png').convert('RGB').crop((128,0,320,192)).resize((64,64),Image.Resampling.LANCZOS)
f=io.BytesIO()
src.save(f,'PNG')
for path,factor in [('/lab/preview?model=pillow&ppi=75&x=50&y=50',4),('/resolution/2',2),('/resolution/4',4)]:
    for i in range(100):
        c=HTTPConnection('127.0.0.1',3003,timeout=120)
        c.request('POST',path,f.getvalue(),{'Origin':'http://127.0.0.1:3003','X-Resolution':'local'})
        r=c.getresponse()
        data=r.read()
        c.close()
        if r.status!=409: break
        time.sleep(1)
    assert r.status==200,(r.status,data[:100])
    out=Image.open(io.BytesIO(data)).convert('RGB')
    assert out.size==(factor*64,)*2
    diff=ImageChops.difference(src.resize(out.size,Image.Resampling.LANCZOS),out)
    maximum=max(hi for lo,hi in diff.getextrema())
    print(path,maximum,ImageStat.Stat(diff).mean)
    if path.startswith('/lab'): assert maximum==0
    else: assert 0<maximum<=3
