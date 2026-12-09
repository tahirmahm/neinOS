"""Query EGL and GLES strings through the guest render node used by the compositor."""
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_uint, c_void_p
from pathlib import Path
import os,json
node=next(Path('/dev/dri').glob('renderD*'))
fd=os.open(node,os.O_RDWR|os.O_CLOEXEC)
gbm=CDLL('libgbm.so.1'); egl=CDLL('libEGL.so.1'); gl=CDLL('libGLESv2.so.2')
def bind(lib,name,result,*args):
 fn=getattr(lib,name);fn.argtypes=args;fn.restype=result;return fn
device=bind(gbm,'gbm_create_device',c_void_p,c_int)(fd)
if not device:raise RuntimeError('gbm_create_device failed')
display=bind(egl,'eglGetPlatformDisplay',c_void_p,c_uint,c_void_p,c_void_p)(0x31d7,device,None)
major=c_int(); minor=c_int()
if not bind(egl,'eglInitialize',c_uint,c_void_p,POINTER(c_int),POINTER(c_int))(display,byref(major),byref(minor)):raise RuntimeError('eglInitialize failed')
bind(egl,'eglBindAPI',c_uint,c_uint)(0x30a0)
attrs=(c_int*3)(0x3098,2,0x3038)
context=bind(egl,'eglCreateContext',c_void_p,c_void_p,c_void_p,c_void_p,POINTER(c_int))(display,None,None,attrs)
if not context:raise RuntimeError('eglCreateContext failed')
if not bind(egl,'eglMakeCurrent',c_uint,c_void_p,c_void_p,c_void_p,c_void_p)(display,None,None,context):raise RuntimeError('eglMakeCurrent failed')
get=bind(gl,'glGetString',c_char_p,c_uint)
vals={name:get(idx).decode() for name,idx in [('vendor',0x1f00),('renderer',0x1f01),('gles_version',0x1f02)]}
eglstr=bind(egl,'eglQueryString',c_char_p,c_void_p,c_int)
vals.update(render_node=str(node),egl_vendor=eglstr(display,0x3053).decode(),egl_version=eglstr(display,0x3054).decode())
print(json.dumps(vals))
