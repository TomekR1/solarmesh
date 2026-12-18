import cadquery as cq, math, trimesh, numpy as np, importlib.util, sys, io, contextlib
spec=importlib.util.spec_from_file_location('S','Solar_R04.py')
# reuse functions without running whole script: exec only header part
src=open('Solar_R04.py').read(); cut=src.index('stations=[')
ns={'__file__':'Solar_R04.py'}; exec(src[:cut],ns)
lug=ns['lugs'](); lv=ns['lever'](); Au,Av,P=ns['Au'],ns['Av'],ns['P']
wall=cq.Workplane('XY').box(40,7,45,centered=(True,False,False)).translate((0,-7,0))
body=wall.union(lug)
def tm(s):
    cq.exporters.export(s,'/tmp/x.stl',tolerance=.03,angularTolerance=.1); return trimesh.load('/tmp/x.stl')
B=tm(body)
worst=[]
for phi in range(0,181,10):
    r=lv.rotate((0,Au,Av),(1,Au,Av),phi)
    pin=cq.Workplane('YZ',origin=(-14,0,0)).center(P[0],P[1]).circle(1.5).extrude(30).union(cq.Workplane('YZ',origin=(-17,0,0)).center(P[0],P[1]).circle(2.75).extrude(3)).rotate((0,Au,Av),(1,Au,Av),phi)
    v1=B.intersection(tm(r),engine='manifold').volume
    v2=B.intersection(tm(pin),engine='manifold').volume
    print(phi, round(v1,3), round(v2,3))
