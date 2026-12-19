import sys, time, struct, tempfile, psutil, threading
from pathlib import Path
from print_stream import *
img=Image.open(Path(sys.prefix)/"Lib/site-packages/skimage/data/coffee.png").convert("RGB")
assert dimensions(254,254,'mm',75)==dimensions(25.4,25.4,'cm',75)==dimensions(10,10,'in',75)==(750,750)
for fit in ['crop_fill','fit_entire']:
    results=[]
    for band in [31,400]:
        buf=io.BytesIO()
        write_print(img,buf,(531,381),75,fit,band)
        results.append(Image.open(buf).tobytes())
    assert max(abs(a-b) for a,b in zip(*results))<=1
proc=psutil.Process()
def monitor():
    global peak
    while True:
        peak=max(peak,proc.memory_info().rss)
        time.sleep(.02)
peak=0
threading.Thread(target=monitor,daemon=True).start()
for feet,ppi,size in [(10,75,(9000,9000)),(30,75,(27000,9000)),(30,150,(54000,18000))]:
    assert dimensions(feet,10,'ft',ppi)==size
    with tempfile.TemporaryFile() as f:
        start=time.perf_counter()
        peak=0
        write_print(img,f,size,ppi,'crop_fill')
        elapsed=time.perf_counter()-start
        n=f.tell()
        f.seek(0)
        assert f.read(8)==b'\x89PNG\r\n\x1a\n'
        dec=zlib.decompressobj()
        total=0
        while True:
            length,tag=struct.unpack('>I4s',f.read(8))
            data=f.read(length)
            assert zlib.crc32(tag+data)==struct.unpack('>I',f.read(4))[0]
            if tag==b'IHDR': assert struct.unpack('>II',data[:8])==size
            if tag==b'pHYs': assert struct.unpack('>IIB',data)==(round(ppi/.0254),)*2+(1,)
            if tag==b'IDAT': total+=len(dec.decompress(data))
            if tag==b'IEND': break
        assert dec.eof and total==size[1]*(size[0]*3+1)
        print(size,ppi,n,round(elapsed,2),round(peak/1048576,1),flush=True)
