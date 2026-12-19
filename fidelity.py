"""Use source color and restrict optional detail adjustments to subtle luminance changes."""
import io
import numpy as np
from PIL import Image
from inference import run
from print_stream import decode


def preserve(source, prediction):
    base = source.resize(prediction.size, Image.Resampling.LANCZOS)
    for y in range(0, base.height, 96):
        box = (0, y, base.width, min(y + 96, base.height))
        original = base.crop(box)
        delta = (np.asarray(prediction.crop(box).convert('L'), dtype=np.int16)
                 - np.asarray(original.convert('L'), dtype=np.int16))
        # No chroma transfer. Reject large disagreements instead of copying replacement features.
        change = np.rint(delta * .18 * np.maximum(0, 1 - np.abs(delta) / 64)).astype(np.int16)
        pixels = np.asarray(original, dtype=np.int16) + change[:, :, None]
        base.paste(Image.fromarray(pixels.clip(0, 255).astype(np.uint8)), box)
    return base


def enlarge(data, factor):
    source = decode(data)
    prediction, _ = run(source, 'light', .15)
    if factor == 2:
        prediction = prediction.resize((source.width*2, source.height*2), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    preserve(source, prediction).save(out, 'PNG')
    return out.getvalue()
