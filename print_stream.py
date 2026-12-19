"""Bounded RGB PNG export. The full destination is never allocated."""
import io
import struct
import zlib
from decimal import Decimal, ROUND_HALF_UP
from PIL import Image, ImageCms, ImageOps

UNITS = {'in': '1', 'ft': '1', 'mm': '25.4', 'cm': '2.54', 'm': '0.0254'}


def dimensions(w, h, unit, ppi):
    p = Decimal(str(ppi))
    if not (1 <= p <= 2400):
        raise ValueError("PPI must be between 1 and 2400.")
    multiplier = p * (12 if unit == 'ft' else 1) / Decimal(UNITS[unit])
    size = tuple(int((Decimal(str(x)) * multiplier).to_integral_value(rounding=ROUND_HALF_UP)) for x in (w, h))
    if min(size) < 1 or max(size) > 54000 or size[0]*size[1] > 972000000:
        raise ValueError("Print limit: 54,000 px per edge and 972 MP.")
    return size


def decode(data):
    with Image.open(io.BytesIO(data), formats=['PNG','JPEG']) as src:
        if src.width * src.height > 24000000:
            raise ValueError("Source exceeds 24 MP.")
        img = ImageOps.exif_transpose(src)
        alpha = img.convert('RGBA').getchannel('A') if 'A' in img.getbands() or 'transparency' in img.info else None
        if img.info.get('icc_profile'):
            profile = ImageCms.ImageCmsProfile(io.BytesIO(img.info['icc_profile']))
            img = ImageCms.profileToProfile(img if img.mode in ('CMYK','RGB','L') else img.convert('RGB'),
                                            profile, ImageCms.createProfile('sRGB'), outputMode='RGB')
        else:
            img = img.convert('RGB')
        if alpha:
            img = Image.composite(img, Image.new('RGB',img.size,'white'), alpha)
        img.info.clear()
        return img


def chunk(out, name, data):
    out.write(struct.pack('>I', len(data)))
    out.write(name)
    out.write(data)
    out.write(struct.pack('>I', zlib.crc32(data, zlib.crc32(name))))


def write_print(img, out, size, ppi, fit, band=96):
    w, h = size
    iw, ih = img.size
    crop = fit == 'crop_fill'
    scale = (max if crop else min)(w/iw, h/ih)
    dw, dh = (w,h) if crop else (max(1,round(iw*scale)),max(1,round(ih*scale)))
    dx, dy = (w-dw)//2, (h-dh)//2
    sw, sh = (min(iw,w/scale),min(ih,h/scale)) if crop else (iw,ih)
    left, top = (iw-sw)/2, (ih-sh)/2
    out.write(b'\x89PNG\r\n\x1a\n')
    chunk(out,b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
    chunk(out,b'sRGB',b'\0')
    ppm = round(float(ppi)/.0254)
    chunk(out,b'pHYs',struct.pack('>IIB',ppm,ppm,1))
    z = zlib.compressobj(1)
    for y in range(0,h,band):
        end = min(h,y+band)
        a,b = max(y,dy), min(end,dy+dh)
        strip = Image.new('RGB',(w,end-y),'white')
        if a < b:
            import math
            halo = math.ceil(4*max(1,sh/dh))
            lo = max(0,math.floor(top+(a-dy)*sh/dh)-halo)
            hi = min(ih,math.ceil(top+(b-dy)*sh/dh)+halo)
            tile = img.crop((0,lo,iw,hi))
            box = (left, top+(a-dy)*sh/dh-lo, min(iw,left+sw), min(ih,top+(b-dy)*sh/dh)-lo)
            strip.paste(tile.resize((dw,b-a),Image.Resampling.LANCZOS,box=box),(dx,a-y))
        raw = memoryview(strip.tobytes())
        encoded = bytearray()
        for row in range(end-y):
            encoded.extend(z.compress(b'\0'+raw[row*3*w:(row+1)*3*w]))
        if encoded:
            chunk(out,b'IDAT',encoded)
    chunk(out,b'IDAT',z.flush())
    chunk(out,b'IEND',b'')

