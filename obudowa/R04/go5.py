import render as R
grey=[.28,.28,.3,1];orange=[.95,.5,.12,1];al=[.82,.84,.88,1];green=[.2,.6,.3,1];yel=[.85,.65,.1,1];blk=[.15,.15,.15,1];brz=[.55,.35,.2,1]
rf=[('asm_body.stl',grey),('asm_tray.stl',orange),('asm_alA.stl',al),('asm_alB.stl',al),('asm_x_E22P.stl',green),('asm_x_coax868.stl',yel),
    ('asm_x_IPEXwtyk.stl',[.9,.8,.3,1]),('asm_x_srubaMasy.stl',brz),('asm_esp.stl',orange),('asm_x_ESPboard.stl',blk),('asm_x_SMAin.stl',[.6,.6,.65,1]),('asm_x_GLin.stl',[.6,.6,.65,1])]
R.render(rf,(-40,125,215),(-52,50,12),'v5_komora_RF.png',up=(0,0,1),fov=30)
esp=[('asm_body.stl',grey),('asm_esp.stl',orange),('asm_x_ESPboard.stl',blk),('asm_x_USBplug.stl',[.3,.3,.8,1]),('asm_alA.stl',al),('asm_x_SMAin.stl',[.6,.6,.65,1]),('asm_x_GLin.stl',[.6,.6,.65,1])]
R.render(esp,(40,125,215),(18,50,15),'v5_tacka_ESP.png',up=(0,0,1),fov=34)
