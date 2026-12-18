import glob,render as R
grey=[.28,.28,.3,1];orange=[.95,.5,.12,1];al=[.82,.84,.88,1];green=[.2,.6,.3,1];blue=[.2,.35,.75,1];pur=[.55,.25,.65,1];cyan=[.15,.55,.75,1];yel=[.95,.85,.2,1]
inside=[('asm_body.stl',grey),('asm_tray.stl',orange),('asm_esp.stl',orange),('asm_ina.stl',orange),('asm_lad.stl',orange),
 ('asm_alA.stl',al),('asm_alB.stl',al),('asm_flex.stl',[.45,.45,.47,1]),('asm_cells.stl',blue),
 ('asm_x_E22P.stl',green),('asm_x_INAboard.stl',pur),('asm_x_LADboard.stl',cyan),('asm_x_ESPboard.stl',[.15,.15,.15,1]),('asm_x_Nin.stl',yel),('asm_x_coax868.stl',[.85,.65,.1,1])]
latches=[(f,orange) for f in glob.glob('asm_lever*.stl')]+[(f,[.95,.9,.3,1]) for f in glob.glob('asm_bail*.stl')]
R.render([('asm_body.stl',grey)]+latches,(0,25,420),(0,0,10),'v4_korpus_korytka.png',up=(0,-1,0),fov=38)
R.render(inside+latches,(0,25,420),(0,0,10),'v4_wnetrze.png',up=(0,-1,0),fov=38)
R.render(inside+[('asm_alC.stl',al)]+latches,(-60,260,300),(0,-10,10),'v4_skos.png',up=(0,-1,0),fov=40)
closed=[('asm_body.stl',grey),('asm_lid.stl',[.33,.33,.36,1])]+latches
R.render(closed,(220,-260,200),(0,0,20),'v4_zamknieta.png',up=(0,0,1))
R.render([('asm_body.stl',grey)]+latches,(90,170,25),(30,79,25),'v4_zamek.png',up=(0,0,1),fov=22)
