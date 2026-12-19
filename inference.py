"""Single-worker inference. Inputs never enter a persistent application store."""
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from http.client import HTTPConnection
from functools import lru_cache

import numpy as np
from PIL import Image
import torch
from spandrel import ModelLoader

ROOT = Path(os.environ.get('RESOLUTION_MODELS', Path(sys.prefix).parent))
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
torch.set_num_threads(min(4,os.cpu_count() or 1))
FILES = {'net':'RealESRNet_x4plus', 'gan':'RealESRGAN_x4plus','light':'realesr-general-x4v3'}
MODELS = ('pillow','net','gan','light','comfy')
EXE = next((ROOT/'portable').rglob('realesrgan-ncnn-vulkan.exe'),None)


def state(name):
    raw = torch.load(ROOT/(name+'.pth'),map_location='cpu',weights_only=True)
    return raw.get('params_ema',raw.get('params',raw))


@lru_cache(maxsize=1)
def load(name,dni):
    weights = state(FILES[name])
    if name=='light' and dni != 1:
        weak = state('realesr-general-wdn-x4v3')
        weights = {k: torch.lerp(weak[k],v,dni) for k,v in weights.items()}
    model = ModelLoader().load_from_state_dict(weights).eval().to(DEVICE)
    if model.scale != 4:
        raise RuntimeError('Unexpected network scale')
    return model


@torch.inference_mode()
def tiled(image,name,dni,side=160,halo=32):
    model=load(name,dni if name=='light' else 1)
    w,h=image.size
    output=Image.new('RGB',(4*w,4*h))
    # Adjacent tiles share 64 input pixels. Keep just the center of each prediction.
    # At the four true image boundaries retain the network's native padding.
    for y in range(0,h,side):
        for x in range(0,w,side):
            x0,y0=max(0,x-halo),max(0,y-halo)
            x1,y1=min(x+side,w),min(y+side,h)
            patch=image.crop((x0,y0,min(w,x1+halo),min(h,y1+halo)))
            data=torch.from_numpy(np.array(patch)).permute(2,0,1).unsqueeze(0).to(DEVICE,dtype=torch.float32)/255
            prediction=model(data)[0,:,4*(y-y0):4*(y1-y0),4*(x-x0):4*(x1-x0)]
            pixels=prediction.permute(1,2,0).clamp(0,1).mul(255).round().byte().cpu().numpy()
            output.paste(Image.fromarray(pixels),(4*x,4*y))
            del data,prediction,pixels
    return output


def vulkan(image):
    if not EXE:
        raise ValueError('NCNN package missing')
    with tempfile.TemporaryDirectory(prefix='resolution-vk-') as folder:
        src,dst=Path(folder)/'in.png',Path(folder)/'out.png'
        image.save(src)
        result=subprocess.run([str(EXE),'-i',str(src),'-o',str(dst),'-n','realesrgan-x4plus',
                               '-s','4','-t','128','-g','0','-j','1:1:1'],cwd=EXE.parent,
                               capture_output=True,timeout=900,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or not dst.exists():
            raise RuntimeError('Vulkan failed: '+result.stderr.decode(errors='replace')[:300])
        with Image.open(dst) as out:
            return out.convert('RGB')


def comfy(image):
    buf=io.BytesIO()
    image.save(buf,'PNG')
    conn=HTTPConnection('127.0.0.1',8188,timeout=630)
    try:
        conn.request('POST','/resolution/4',buf.getvalue(),{'X-Resolution':'local'})
        res=conn.getresponse()
        if res.status!=200:
            raise ValueError("ComfyUI unavailable or busy")
        with Image.open(io.BytesIO(res.read())) as out:
            return out.convert('RGB')
    finally:
        conn.close()


def run(image,name,dni=.3,engine='auto'):
    if name not in MODELS or not 0<=dni<=1:
        raise ValueError('Invalid model or denoising strength')
    if name=='pillow':
        return image,'Pillow Lanczos'
    w,h=image.size
    if w*h>1048576 or max(w,h)>4096:
        raise ValueError('Full AI export needs a source up to 1,048,576 pixels and 4096 px per edge. Use Pillow or inspect a comparison crop.')
    if name=='comfy':
        output,backend=comfy(image),'ComfyUI'
    elif name=='gan' and (engine=='vulkan' or (engine=='auto' and DEVICE=='cpu' and (ROOT/'vulkan.ok').exists())):
        output,backend=vulkan(image),'NCNN Vulkan'
    else:
        output,backend=tiled(image,name,dni),'PyTorch '+DEVICE
    if output.size!=(w*4,h*4):
        raise RuntimeError("Incorrect model output size")
    return output,backend
