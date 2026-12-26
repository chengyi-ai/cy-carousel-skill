"""一次检查内复用成图的缩小像素：多项规则看的是同一张图，解码和缩放只做一次。"""
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np

@lru_cache(maxsize=64)
def _load(path,size,mtime_ns,file_size):
 with Image.open(path) as im:a=np.asarray(ImageOps.contain(im.convert('RGB'),size,Image.Resampling.LANCZOS))
 a.setflags(write=False);return a

def page_pixels(path,size):
 """成图等比缩到 size 内的 RGB 数组（uint8，只读）。文件大小或修改时间变了就重读。"""
 st=Path(path).stat();return _load(str(path),tuple(size),st.st_mtime_ns,st.st_size)

def clear():_load.cache_clear()
