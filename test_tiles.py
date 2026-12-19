"""Regression: compare stitched and single-pass results, DNI, and cleanup."""
from inference import *
import lab_api
from PIL import ImageChops
fixture=Image.open(Path(sys.prefix)/'Lib/site-packages/skimage/data/coffee.png').convert('RGB').resize((174,106))
a=tiled(fixture,'light',.3,side=512)
b=tiled(fixture,'light',.3,side=96)
err=np.abs(np.asarray(a,dtype=float)-np.asarray(b,dtype=float))
print('Tile MAE',err.mean(),'max',err.max(),flush=True)
assert err.mean()<.5
assert ImageChops.difference(a,tiled(fixture,'light',1)).getbbox()
assert ImageChops.difference(a,tiled(fixture,'light',0)).getbbox()
f=tempfile.TemporaryFile()
lab_api.files['expiry']=f
lab_api.expire('expiry')
assert f.closed and lab_api.take('expiry') is None
print('DNI and expiry passed',flush=True)
