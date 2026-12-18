import trimesh,numpy as np,sys
for f in sys.argv[1:]:
    m=trimesh.load(f); n=m.face_normals; c=m.triangles_center; a=m.area_faces
    sel=(n[:,2]<-0.72)&(c[:,2]>0.3)
    # cluster
    pts=c[sel]; ar=a[sel]
    print(f,'powierzchnia nawisow >45st: %.0f mm2'%ar.sum())
    if len(pts):
        import collections
        key=np.round(pts/8).astype(int); d=collections.defaultdict(float); p=collections.defaultdict(list)
        for k,aa,pt in zip(map(tuple,key),ar,pts): d[k]+=aa; p[k].append(pt)
        for k,v in sorted(d.items(),key=lambda t:-t[1])[:12]:
            q=np.array(p[k]); print('   %.1f mm2 at'%v, np.round(q.mean(0),1), 'z',round(q[:,2].min(),1))
