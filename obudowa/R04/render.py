import os,sys,numpy as np,trimesh
os.environ.setdefault('PYOPENGL_PLATFORM','egl')
import pyrender
from PIL import Image
def look(eye,target,up=(0,0,1)):
    eye,target,up=[np.array(v,float) for v in (eye,target,up)];f=target-eye;f/=np.linalg.norm(f)
    s=np.cross(f,up);s/=np.linalg.norm(s);u=np.cross(s,f)
    m=np.eye(4);m[:3,0]=s;m[:3,1]=u;m[:3,2]=-f;m[:3,3]=eye;return m
def render(parts,eye,target,fn,size=(1200,900),fov=35,up=(0,0,1)):
    sc=pyrender.Scene(bg_color=[245,245,245,255],ambient_light=[.35,.35,.35])
    for f,col in parts:
        m=trimesh.load(f)
        mat=pyrender.MetallicRoughnessMaterial(baseColorFactor=col,metallicFactor=0.1,roughnessFactor=.7)
        sc.add(pyrender.Mesh.from_trimesh(m,material=mat,smooth=False))
    cam=pyrender.PerspectiveCamera(yfov=np.radians(fov));cp=look(eye,target,up);sc.add(cam,pose=cp)
    sc.add(pyrender.DirectionalLight(intensity=3.5),pose=cp)
    sc.add(pyrender.DirectionalLight(intensity=2),pose=look((300,-200,400),(0,0,0)))
    r=pyrender.OffscreenRenderer(*size);c,_=r.render(sc);r.delete();Image.fromarray(c).save(fn)
