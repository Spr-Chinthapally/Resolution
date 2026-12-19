"""ComfyUI nodes for ephemeral Resolution jobs. Only random IDs enter prompt history."""
import asyncio
import io
import secrets

import aiohttp
from aiohttp import web
import numpy as np
from PIL import Image, ImageOps
import torch
from server import PromptServer

jobs = {}
MODEL = "realesr-general-x4v3.pth"


class ReadPixels:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"key": ("STRING",)}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "read"
    CATEGORY = "Resolution"

    def read(self, key):
        with Image.open(io.BytesIO(jobs[key].pop("input"))) as src:
            rgba = ImageOps.exif_transpose(src).convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
            return (torch.from_numpy(np.array(rgb)).float().div_(255).unsqueeze(0),)


class ReturnPixels:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"key": ("STRING",), "image": ("IMAGE",)}}

    RETURN_TYPES = ()
    OUTPUT_NODE = True
    FUNCTION = "encode"
    CATEGORY = "Resolution"

    def encode(self, key, image):
        result = Image.fromarray((image[0].cpu().numpy() * 255).round().clip(0, 255).astype("uint8"))
        if jobs[key]["scale"] == 2:
            result = result.resize((result.width // 2, result.height // 2), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        result.save(buf, "PNG", compress_level=2)
        jobs[key]["output"] = buf.getvalue()
        return ()


NODE_CLASS_MAPPINGS = {"ResolutionRead": ReadPixels, "ResolutionReturn": ReturnPixels}


@PromptServer.instance.routes.post("/resolution/{scale}")
async def enhance(request):
    scale = request.match_info["scale"]
    if scale not in ("2", "4") or request.headers.get("X-Resolution") != "local":
        raise web.HTTPBadRequest()
    if not 0 < (request.content_length or 0) <= 25 * 1024**2:
        raise web.HTTPBadRequest()
    data = await request.read()
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as src:
            if src.width * src.height > 1048576 or max(src.size) > 4096:
                raise web.HTTPBadRequest(text="AI supports up to 1,048,576 input pixels and 4096 px per edge.")
    except (OSError, Image.DecompressionBombError):
        raise web.HTTPBadRequest(text="Invalid image")
    if jobs:
        raise web.HTTPConflict(text="ComfyUI is busy. Try again shortly.")
    key = secrets.token_hex(24)
    jobs[key] = {"input": data, "scale": int(scale)}
    prompt = {
        "1": {"class_type": "ResolutionRead", "inputs": {"key": key}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": MODEL}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"image": ["1", 0], "upscale_model": ["2", 0]}},
        "4": {"class_type": "ResolutionReturn", "inputs": {"key": key, "image": ["3", 0]}},
    }
    try:
        async with aiohttp.ClientSession("http://127.0.0.1:8188") as client:
            async with client.post("/prompt", json={"prompt": prompt}) as response:
                if response.status != 200:
                    raise web.HTTPBadGateway(text="ComfyUI rejected the workflow. Check the model installation.")
                pid = (await response.json())["prompt_id"]
            for _ in range(2400):
                await asyncio.sleep(.25)
                async with client.get("/history/" + pid) as response:
                    if pid in await response.json():
                        if "output" not in jobs[key]:
                            raise web.HTTPBadGateway(text="ComfyUI inference failed. Check the local console.")
                        return web.Response(body=jobs[key]["output"], content_type="image/png",
                                            headers={"Cache-Control": "no-store"})
            raise web.HTTPGatewayTimeout(text="ComfyUI exceeded ten minutes.")
    finally:
        jobs.pop(key, None)
