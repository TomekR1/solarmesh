import render as R, trimesh
# koszyk R04 sam (wspolrzedne koszyka) + czujnik w oknie, widok z gory/boku
m=trimesh.load('druk/06_Flex_3x21700_R04_czujnik.stl'); m.export('/tmp/kosz_v.stl')
s=trimesh.creation.box([4.6,3.7,5.0]); s.apply_translation([35.4,12.38,12.7]); s.export('/tmp/ds_v.stl')
R.render([('/tmp/kosz_v.stl',[.55,.75,.95,1]),('/tmp/ds_v.stl',[.15,.15,.15,1])],(62,-38,60),(35,14,10),'v6_koszyk_czujnik.png',up=(0,0,1),fov=40)
