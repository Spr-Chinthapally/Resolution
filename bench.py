import csv, threading, time, psutil, traceback
from inference import *
from PIL import ImageDraw
data=Path(sys.prefix)/'Lib/site-packages/skimage/data'
cases=[('portrait','astronaut.png',(128,0,320,192)),('photo','coffee.png',(170,90,362,282)),
       ('landscape','rocket.jpg',(210,190,402,382)),('text','page.png',(5,0,197,192))]
lake='lake' in sys.argv
if lake: cases=[('lake','C:/Windows/Web/Wallpaper/ThemeC/img29.jpg',None)]
models=['pillow','net','light','comfy','vulkan','gan']
sheet=Image.new('RGB',(192*7,212*4),'white')
draw=ImageDraw.Draw(sheet)
me=psutil.Process()
def watch():
    global peak
    while True:
        try:
            usage=me.memory_info().rss+sum(p.memory_info().rss for p in me.children(recursive=True))
            if name=='comfy':
                usage+=sum(p.memory_info().rss for p in comfy_procs)
            peak=max(peak,usage)
        except psutil.Error: pass
        time.sleep(.025)
comfy_procs=[]
for p in psutil.process_iter(['name']):
    try:
        if p.name()=='python.exe' and 'main.py' in p.cmdline() and '8188' in p.cmdline():
            comfy_procs.append(p)
    except psutil.Error: pass
name=''
peak=0
threading.Thread(target=watch,daemon=True).start()
with open('lake.csv' if lake else 'metrics.csv','w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['case','model','seconds','peak_worker_MiB','PSNR_dB','RGB_MAE','png_bytes'])
    for col,name in enumerate(models,1):
        for row,(category,file,box) in enumerate(cases):
            ref=Image.open(data/file).convert('RGB')
            ref=ref.resize((384,216),Image.Resampling.LANCZOS).crop((40,10,232,202)) if lake else ref.crop(box)
            src=ref.resize((48,48),Image.Resampling.LANCZOS)
            sheet.paste(ref,(0,row*212+20))
            draw.text((0,row*212),category+' reference',fill='black')
            try:
                peak=me.memory_info().rss
                start=time.perf_counter()
                if name=='pillow': out=src.resize(ref.size,Image.Resampling.LANCZOS)
                else: out,_=run(src,'gan' if name=='vulkan' else name,.3,'vulkan' if name=='vulkan' else 'torch')
                seconds=time.perf_counter()-start
                err=np.asarray(ref,dtype=float)-np.asarray(out,dtype=float)
                buf=io.BytesIO()
                out.save(buf,'PNG')
                record=[category,name,round(seconds,3),round(peak/1048576),round(10*np.log10(255**2/np.mean(err**2)),2),round(np.abs(err).mean(),2),buf.tell()]
                print(record,flush=True)
                writer.writerow(record)
                f.flush()
                sheet.paste(out,(col*192,row*212+20))
                draw.text((col*192,row*212),name,fill='black')
            except Exception:
                traceback.print_exc()
                break


# Optional visual inspection uses an in-memory PNG, never a file on disk.
if '--review' in sys.argv:
    import tkinter as tk
    buffer=io.BytesIO()
    sheet.crop((0,0,1344,212 if lake else 848)).save(buffer,'PNG')
    window=tk.Tk()
    preview=tk.PhotoImage(data=buffer.getvalue())
    tk.Label(window,image=preview).pack()
    window.mainloop()
